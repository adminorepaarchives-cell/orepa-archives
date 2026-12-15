from __future__ import annotations

import base64
import io
import re
import unicodedata
from typing import Iterable

from django.core.files.base import ContentFile
from django.utils import timezone
from accounts.models import Bureau
from archives.models import DocumentArchive, DocumentSignatureTask, Notification


TARGET_BUREAU_CODES = {
    'URD': ('DIR_REG',),
    'COORD_RURAL': ('DIR_REG',),
    'GEST_SVC': ('DIR_REG',),
    'URBAYITI': ('DIR_REG',),
    'SVC_INFO': (),
    'CELL_COMM': (),
    'DIR_ADM_FIN': ('SVC_COMPTA', 'DIR_REG', 'ASSIST_ADM', 'SEC_OREPA_OUEST'),
    'PAS_MARCHE': ('DIR_REG',),
    'COORD_PAP3': ('DIR_REG', 'SEC_PAP3'),
    'STEB_MAC': ('DIR_REG',),
    'CELL_SUPERV': ('DIR_REG',),
    'SEC_PAP3': ('COORD_PAP3', 'DIR_TECH', 'DIR_REG'),
    'COORD_PROG': ('DIR_REG',),
    'SVC_COMPTA': ('DIR_ADM_FIN', 'ASSIST_ADM'),
    'ACEPA': ('DIR_REG',),
    'CELL_ENV_SOC': ('DIR_REG',),
    'SEC_OREPA_OUEST': ('DIR_ADM_FIN',),
    'ASSIST_ADM': ('DIR_REG', 'DIR_ADM_FIN', 'SVC_COMPTA'),
}

COMPTABILITE_FLOWS = (
    ('COMPTA_FINANCES', ('sortie de fonds', 'demande de mail', 'paiement'), ('DIR_ADM_FIN', 'DIR_REG'), ('SVC_COMPTA', 'DIR_ADM_FIN', 'DIR_REG')),
    ('COMPTA_ASSIST_ADM', ('tableau de comparaison', 'tableau comparatif', 'facture'), ('ASSIST_ADM',), ('SVC_COMPTA', 'ASSIST_ADM')),
    ('COMPTA_PAP3', ('pap 3', 'pap3'), ('SEC_PAP3',), ('SVC_COMPTA', 'SEC_PAP3')),
)


def _normalized_document_name(value: str) -> str:
    value = unicodedata.normalize('NFKD', value or '')
    value = ''.join(char for char in value if not unicodedata.combining(char))
    return re.sub(r'\s+', ' ', value.casefold()).strip()


def resolve_comptabilite_flow(document: DocumentArchive):
    """Retourne le circuit configuré si le versement vient de la Comptabilité."""
    if not document.bureau_emetteur or document.bureau_emetteur.code != 'SVC_COMPTA':
        return None
    original_name = getattr(document.fichier, 'name', '') if document.fichier else ''
    haystack = _normalized_document_name(f"{document.titre} {original_name}")
    for circuit_code, keywords, steps, final_codes in COMPTABILITE_FLOWS:
        if any(_normalized_document_name(keyword) in haystack for keyword in keywords):
            bureaus = {bureau.code: bureau for bureau in Bureau.objects.filter(code__in=set(steps + final_codes))}
            if any(code not in bureaus for code in steps + final_codes):
                return None
            return circuit_code, tuple(bureaus[code] for code in steps), tuple(bureaus[code] for code in final_codes)
    return None


def get_comptabilite_flow(circuit_code: str):
    for code, _keywords, steps, final_codes in COMPTABILITE_FLOWS:
        if code == circuit_code:
            bureau_map = {bureau.code: bureau for bureau in Bureau.objects.filter(code__in=set(steps + final_codes))}
            if any(item not in bureau_map for item in steps + final_codes):
                return None
            return tuple(bureau_map[item] for item in steps), tuple(bureau_map[item] for item in final_codes)
    return None


class SignatureWorkflowService:
    """Transitions sécurisées des demandes de signature, et écriture du PDF signé."""

    @staticmethod
    def create_task(document, bureau, assigne_par, agent=None, ordre=1, automatic=False, circuit_code='', notify=True):
        task = DocumentSignatureTask.objects.create(
            document=document, bureau_destinataire=bureau, agent_destinataire=agent,
            assigne_par=assigne_par, ordre=ordre,
            dans_circuit_automatique=automatic,
            circuit_code=circuit_code,
        )
        if notify:
            Notification.objects.create(
                destinataire_bureau=bureau, document=document,
                message=f"Signature demandée pour « {document.titre} ».",
            )
        return task

    @staticmethod
    def signed_pdf(document, signature_data, placements):
        """Applique une signature PNG sur les pages et coordonnées normalisées fournies."""
        try:
            from pypdf import PdfReader, PdfWriter
            from reportlab.pdfgen import canvas
            from reportlab.lib.utils import ImageReader
            if not document.fichier:
                raise ValueError('Le document ne contient pas de PDF.')
            raw = signature_data.split(',', 1)[-1]
            image_bytes = base64.b64decode(raw, validate=True)
            source = PdfReader(document.fichier.open('rb'))
            if not source.pages:
                raise ValueError('Le document PDF est vide.')
            by_page = {}
            for placement in placements:
                page = int(placement.get('page', 0))
                x = max(0.0, min(1.0, float(placement.get('x', 0))))
                y = max(0.0, min(1.0, float(placement.get('y', 0))))
                width_ratio = max(0.05, min(0.8, float(placement.get('width', 0.25))))
                if page < 0 or page >= len(source.pages):
                    raise ValueError('Un bloc de signature cible une page inexistante.')
                by_page.setdefault(page, []).append((x, y, width_ratio))
            writer = PdfWriter()
            for index, page in enumerate(source.pages):
                if page.rotation:
                    page.transfer_rotation_to_content()
                width = float(page.mediabox.width)
                height = float(page.mediabox.height)
                overlay_bytes = io.BytesIO()
                layer = canvas.Canvas(overlay_bytes, pagesize=(width, height))
                for x, y, width_ratio in by_page.get(index, []):
                    draw_width = width * width_ratio
                    layer.drawImage(ImageReader(io.BytesIO(image_bytes)), x * width, (1-y) * height - draw_width * 0.38,
                                    width=draw_width, height=draw_width * 0.38, mask='auto', preserveAspectRatio=True)
                layer.save()
                overlay_bytes.seek(0)
                page.merge_page(PdfReader(overlay_bytes).pages[0])
                writer.add_page(page)
            output = io.BytesIO()
            writer.write(output)
            return ContentFile(output.getvalue(), name=f"{document.titre[:80]}-signe.pdf")
        except Exception as exc:
            raise ValueError(f"Placement ou signature invalide : {exc}") from exc

    @staticmethod
    def complete(task, signer, signature_data, placements):
        if len(placements) > 30:
            raise ValueError('Un document ne peut pas recevoir plus de 30 blocs de signature par étape.')
        try:
            signature_bytes = base64.b64decode(signature_data.split(',', 1)[-1], validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError('La signature PNG est invalide.') from exc
        if len(signature_bytes) > 2_000_000 or not signature_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('La signature doit être une image PNG valide de moins de 2 Mo.')
        document = task.document
        old_file_name = document.fichier.name if document.fichier else ''
        document.fichier = SignatureWorkflowService.signed_pdf(document, signature_data, placements)
        document.save(update_fields=['fichier', 'date_modification'])
        if old_file_name and old_file_name != document.fichier.name:
            document.fichier.storage.delete(old_file_name)
        task.signature_png = signature_data
        task.placements = placements
        task.status = 'COMPLETED'
        task.date_completion = timezone.now()
        task.save(update_fields=['signature_png', 'placements', 'status', 'date_completion'])
        authorized = list(document.bureaux_autorises.all())
        if task.bureau_destinataire not in authorized:
            authorized.append(task.bureau_destinataire)
        document.bureaux_autorises.set(authorized)

        flow = get_comptabilite_flow(task.circuit_code) if task.dans_circuit_automatique else None
        if flow:
            steps, final_bureaus = flow
            completed_count = document.signature_tasks.filter(status='COMPLETED', dans_circuit_automatique=True).count()
            if completed_count < len(steps):
                SignatureWorkflowService.create_task(document, steps[completed_count], signer, ordre=completed_count + 1, automatic=True, circuit_code=task.circuit_code)
                return False
            document.bureaux_autorises.set(final_bureaus)
        return True


class NotificationService:
    """Service centralisé pour les notifications de publication.

    Toutes les alertes envoyées aux différents bureaux passent par ce service pour
    garantir une même logique de création, de libellé et de destination.
    """

    @staticmethod
    def notify_bureaux(document: DocumentArchive, bureau_list: Iterable[Bureau], message_prefix: str, source_bureau=None) -> None:
        if not document.visibility_is_due():
            return
        # Une notification n'est pas envoyée à l'origine si le bureau source est déjà
        # inclus dans la liste de diffusion. Le document est normalement visible dans
        # son bureau d'émission sans nécessiter de notification interne.
        for bureau in bureau_list:
            if source_bureau and bureau == source_bureau:
                continue
            Notification.objects.create(
                destinataire_bureau=bureau,
                document=document,
                message=f"{message_prefix} : '{document.titre}'.",
            )

    @staticmethod
    def notify_due_documents() -> None:
        """Publie les notifications dont le délai de visibilité vient d'expirer."""
        for document in DocumentArchive.objects.filter(est_prive_bureau=False).prefetch_related('bureaux_autorises'):
            if not document.visibility_is_due():
                continue
            for bureau in document.bureaux_autorises.all():
                if document.bureau_emetteur_id and bureau.id == document.bureau_emetteur_id:
                    continue
                Notification.objects.get_or_create(
                    document=document,
                    destinataire_bureau=bureau,
                    defaults={'message': f"Document désormais visible : '{document.titre}'."},
                )


class DocumentPublishingService:
    """Service métier pour la publication, la diffusion et les notifications.

    Cette classe représente le cœur de la publication d'un document : elle valide le
    périmètre de diffusion, met à jour la visiblité du document et notifie les
    bureaux concernés. Cela évite d'éparpiller cette logique dans plusieurs vues.
    """

    @staticmethod
    def allowed_target_bureaux(user_bureau=None):
        bureaux = Bureau.objects.all().order_by('id')
        if not user_bureau:
            return bureaux
        bureaux = bureaux.exclude(id=user_bureau.id)
        if user_bureau.code == 'DIR_REG':
            return bureaux
        if user_bureau.code not in TARGET_BUREAU_CODES:
            return bureaux
        return bureaux.filter(code__in=TARGET_BUREAU_CODES.get(user_bureau.code, ()))

    @staticmethod
    def resolve_target_bureaux(selected_ids=None, user_bureau=None, include_user_bureau=True):
        # Sélection des bureaux cibles à partir des IDs envoyés par le formulaire.
        # Le bureau de l'utilisateur est ajouté automatiquement afin qu'il ne perde pas
        # l'accès à son propre document une fois publié.
        selected_ids = selected_ids or []
        allowed_ids = set(DocumentPublishingService.allowed_target_bureaux(user_bureau).values_list('id', flat=True))
        selected_allowed_ids = allowed_ids.intersection({int(value) for value in selected_ids if str(value).isdigit()})
        target_bureaux = list(Bureau.objects.filter(id__in=selected_allowed_ids))
        if include_user_bureau and user_bureau and user_bureau not in target_bureaux:
            target_bureaux.append(user_bureau)
        return target_bureaux

    @staticmethod
    def publish_to_bureaux(
        document: DocumentArchive,
        bureau_list: Iterable[Bureau],
        source_bureau=None,
        message_prefix='Nouvelle publication',
        delai_visibilite=None,
    ) -> DocumentArchive:
        target_bureaux = list(bureau_list)
        if source_bureau and source_bureau not in target_bureaux:
            target_bureaux.append(source_bureau)

        if delai_visibilite:
            document.delai_visibilite = delai_visibilite

        # Un document publié n'est plus un brouillon : il devient visible dans son
        # périmètre autorisé et le reste du système le traite comme un document actif.
        document.est_prive_bureau = False
        document.bureaux_autorises.set(target_bureaux)
        document.save(update_fields=['est_prive_bureau', 'delai_visibilite'])

        NotificationService.notify_bureaux(
            document=document,
            bureau_list=target_bureaux,
            message_prefix=message_prefix,
            source_bureau=source_bureau,
        )

        return document

    @staticmethod
    def publish_document(document: DocumentArchive, target_bureaux, source_bureau=None, message_prefix='Nouvelle publication', delai_visibilite=None) -> DocumentArchive:
        return DocumentPublishingService.publish_to_bureaux(
            document=document,
            bureau_list=target_bureaux,
            source_bureau=source_bureau,
            message_prefix=message_prefix,
            delai_visibilite=delai_visibilite,
        )
