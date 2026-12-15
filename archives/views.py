"""Vues métier de l'application d'archivage.

Ce module agit comme le point d'entrée principal du système documentaire. Il gère le
versement de documents, les recherches, les accès au fichier, la publication vers d'autres
bureaux et la gestion administrative des archives.

Les vues restent relativement simples : elles orchestrent le flux, appellent les services
et transmettent les résultats aux templates. La logique technique et la validation sont
déportées dans les politiques, services et validateurs du projet.
"""
import json
import base64
import os
from datetime import timedelta
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, HttpResponseForbidden
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin
from accounts.models import Utilisateur, Bureau, PermissionBureau
from accounts.decorators import admin_archives_required
from accounts.services import AccountRegistrationService
from accounts.utils import generate_registration_pdf, process_signature_image
from archives.policies import DocumentAccessPolicy
from archives.services import DocumentPublishingService, SignatureWorkflowService, resolve_comptabilite_flow
from core.models import enregistrer_audit
from .models import DocumentArchive, DocumentSignatureTask, Notification
from .forms import DocumentVersementForm, ArchiveFilterForm
from .pdf_utils import generate_multipage_pdf_from_images, generate_vector_pdf_from_model
from core.validators import validate_uploaded_file

MODELES_DOCUMENTS_BUREAU = {
    'NOTE_SERVICE': {
        'titre': "Note de Service Officielle",
        'contenu': "REPUBLIQUE D'HAITI\nDIRECTION NATIONALE DE L'EAU POTABLE ET DE L'ASSAINISSEMENT (DINEPA)\nOFFICE REGIONAL D'EAU POTABLE ET D'ASSAINISSEMENT - OUEST (OREPA-OUEST)\n\nNOTE DE SERVICE\n\nDate : \nObjet : \nDestinataires : \n\n1. CONTEXTE ET DIRECTIVES\n[Saisir le texte des directives ici...]\n\n2. DISPOSITIONS PRATIQUES\n[Saisir les dispositions pratiques ici...]\n\nPour exécution et diffusion.\n\nSignature & Sceau du Responsable"
    },
    'PROCES_VERBAL': {
        'titre': "Procès-Verbal de Réunion",
        'contenu': "PROCES-VERBAL DE REUNION\n\nDate et Heure : \nLieu : Bureau OREPA-Ouest\nPrésident de séance : \nSecrétaire de séance : \n\nPARTICIPANTS :\n- \n- \n\nORDRE DU JOUR :\n1. Examen des points en cours\n2. Décisions adoptées\n\nSUIVI ET RESOLUTIONS :\n[Résolutions adoptées lors de la séance...]"
    },
    'RAPPORT_ACTIVITE': {
        'titre': "Rapport d'Activité Interne",
        'contenu': "RAPPORT D'ACTIVITE HEBDOMADAIRE / MENSUEL\n\nBureau : \nAgent Rapporteur : \nPériode : \n\nI. RESUME EXECUTIF\n[Résumé des travaux réalisés...]\n\nII. PROJETS ET CHANTIERS EN COURS\n[Détails des avancées...]\n\nIII. DIFFICULTES ET RECOMMANDATIONS\n[Point sur les blocages et solutions requises...]"
    },
    'BORDEREAU_TRANSMISSION': {
        'titre': "Bordereau de Transmission Interne",
        'contenu': "BORDEREAU DE TRANSMISSION\n\nN° Bordereau : \nExpéditeur : \nDestinataire : \n\nDESIGNATION DES PIECES TRANSMISES :\n1. \n2. \n3. \n\nMotif de la transmission : Pour attribution / Pour information / Pour suite à donner."
    }
}


def _get_model_page_images(post_data):
    """Retourne les captures de chaque feuille d'un modèle envoyé par le navigateur."""
    pages_json = post_data.get('model_pages_b64_json')
    if pages_json:
        try:
            pages = json.loads(pages_json)
            if isinstance(pages, list):
                valid_pages = [page for page in pages if isinstance(page, str) and page.startswith('data:image/')]
                if valid_pages:
                    return valid_pages
        except (TypeError, ValueError):
            pass

    single_page = post_data.get('model_image_b64')
    return [single_page] if isinstance(single_page, str) and single_page.startswith('data:image/') else []


def _hide_document_from_ccs_members(user, post_data):
    """Apply the coordinator's per-document CCS visibility choice."""
    return bool(
        getattr(user, 'is_coordonnateur_supervision', False)
        and post_data.get('visibilite_meme_bureau') == 'NON'
    )


@login_required
def archives_list_view(request):
    """
    Vue principale 'Mes Archives' (/archives/).
    Supports : recherche stricte par caractères, filtres par date (calendrier), bureau et TRIAGE (Date, A-Z, Z-A).
    """
    user = request.user
    user_bureau = user.bureau

    if user.is_admin_archives:
        qs = DocumentArchive.objects.all().select_related('bureau_emetteur', 'auteur')
    elif user_bureau:
        perms_recues = list(PermissionBureau.objects.filter(bureau_beneficiaire=user_bureau).values_list('bureau_source_id', flat=True))

        if getattr(user, 'est_coordonnateur', False):
            own_bureau_q = Q(bureau_emetteur=user_bureau, est_prive_bureau=False)
        else:
            own_bureau_q = Q(
                bureau_emetteur=user_bureau,
                est_prive_bureau=False,
            ) & (Q(masquer_pour_meme_bureau=False) | Q(auteur=user))

        other_bureaux_q = (
            (Q(bureau_emetteur_id__in=perms_recues, est_prive_bureau=False) |
             Q(bureaux_autorises=user_bureau, est_prive_bureau=False))
            & ~Q(bureau_emetteur=user_bureau)
        )
        visibility_due_q = (
            Q(delai_visibilite='IMMEDIAT') |
            Q(delai_visibilite='24H', date_creation__lte=timezone.now() - timedelta(hours=24)) |
            Q(delai_visibilite='7JOURS', date_creation__lte=timezone.now() - timedelta(days=7))
        )
        other_bureaux_q &= visibility_due_q

        qs = DocumentArchive.objects.filter(
            own_bureau_q | other_bureaux_q
        ).distinct().select_related('bureau_emetteur', 'auteur')
    else:
        qs = DocumentArchive.objects.none()

    search_q = request.GET.get('q', '').strip()
    bureau_filter = request.GET.get('bureau')
    date_exacte = request.GET.get('date_exacte')
    tri_order = request.GET.get('tri', 'date_desc')

    # POINT 5 : Recherche stricte des caractères
    if search_q:
        qs = qs.filter(
            Q(titre__icontains=search_q) |
            Q(auteur__first_name__icontains=search_q) |
            Q(auteur__last_name__icontains=search_q)
        )

    if bureau_filter and bureau_filter.isdigit():
        qs = qs.filter(bureau_emetteur_id=int(bureau_filter))

    # POINT 14 : Recherche à partir du calendrier (exact date)
    if date_exacte:
        try:
            qs = qs.filter(date_creation__date=date_exacte)
        except Exception:
            pass

    # POINT 18 : Option de triage (Date, A-Z, Z-A)
    if tri_order == 'date_asc':
        qs = qs.order_by('date_creation')
    elif tri_order == 'alpha_asc':
        qs = qs.order_by('titre')
    elif tri_order == 'alpha_desc':
        qs = qs.order_by('-titre')
    else:
        qs = qs.order_by('-date_creation')

    paginator = Paginator(qs, 10)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    get_params = request.GET.copy()
    if 'page' in get_params:
        del get_params['page']
    query_string = get_params.urlencode()

    bureaux = Bureau.objects.all().order_by('id')

    context = {
        'page_title': 'Mes Archives',
        'page_obj': page_obj,
        'bureaux': bureaux,
        'search_q': search_q,
        'bureau_filter': bureau_filter,
        'date_exacte': date_exacte,
        'tri_order': tri_order,
        'query_string': query_string,
        'total_count': qs.count(),
    }
    return render(request, 'archives/archives.html', context)


@login_required
@xframe_options_sameorigin
def apercu_document_view(request, doc_id):
    """Sert un document autorisé en ligne pour l'afficher dans la modale d'aperçu."""
    doc = get_object_or_404(DocumentArchive, id=doc_id)
    if not DocumentAccessPolicy.can_view(request.user, doc):
        return HttpResponseForbidden("Accès refusé : vous ne pouvez pas consulter ce document.")

    preview_types = {
        '.pdf': 'application/pdf',
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.txt': 'text/plain; charset=utf-8',
    }
    extension = os.path.splitext(doc.fichier.name)[1].lower() if doc.fichier else ''
    content_type = preview_types.get(extension)
    if not content_type:
        return HttpResponse("Le format de ce document ne peut pas être prévisualisé.", status=415)
    if not doc.fichier.storage.exists(doc.fichier.name):
        raise Http404("Fichier introuvable")

    return FileResponse(
        doc.fichier.open('rb'),
        as_attachment=False,
        filename=os.path.basename(doc.fichier.name),
        content_type=content_type,
    )


@login_required
def telecharger_document_view(request, doc_id):
    doc = get_object_or_404(DocumentArchive, id=doc_id)
    user = request.user
    user_bureau = user.bureau

    autorise = DocumentAccessPolicy.can_view(user, doc)

    if not autorise:
        return HttpResponseForbidden("Accès refusé : Vous n'avez pas l'autorisation de télécharger ce document.")

    if doc.fichier and doc.fichier.storage.exists(doc.fichier.name):
        enregistrer_audit(request, 'TELECHARGEMENT', f"Téléchargement du document '{doc.titre}'")
        return FileResponse(
            doc.fichier.open('rb'),
            as_attachment=True,
            filename=os.path.basename(doc.fichier.name),
        )
    elif doc.contenu_texte:
        enregistrer_audit(request, 'TELECHARGEMENT', f"Téléchargement du document en ligne '{doc.titre}'")
        return FileResponse(
            ContentFile(doc.contenu_texte.encode('utf-8')),
            as_attachment=True,
            filename=f"{doc.titre[:30]}.txt",
        )
    else:
        messages.error(request, "Le contenu de ce document n'est pas disponible.")
        return redirect('archives_list')


@login_required
@require_POST
def supprimer_document_view(request, doc_id):
    doc = get_object_or_404(DocumentArchive, id=doc_id)
    user = request.user

    if not DocumentAccessPolicy.can_delete(user, doc):
        messages.error(request, "Vous n'avez pas l'autorisation de supprimer ce document.")
        return redirect('archives_list')

    titre_doc = doc.titre
    if doc.fichier:
        doc.fichier.delete(save=False)

    doc.delete()
    enregistrer_audit(request, 'SUPPRESSION_DOCUMENT', f"Suppression du document '{titre_doc}'")
    messages.success(request, f"Le document '{titre_doc}' a été définitivement supprimé.")
    return redirect('archives_list')


@login_required
def verser_view(request):
    """
    Module de Versement Documentaire (/verser/).

    Les documents peuvent être saisis en trois modes : fichier local, numérisation camera,
    ou modèle de document. Le système publie ensuite le document vers les bureaux sélectionnés
    en conservant le bureau émetteur comme source d'origine.
    """
    user_bureau = request.user.bureau
    
    # Exclure le bureau de l'utilisateur de la sélection (Point 7)
    bureaux = DocumentPublishingService.allowed_target_bureaux(user_bureau)

    if request.method == 'POST':
        mode_verser = request.POST.get('mode_verser', 'LOCAL')
        titre = (request.POST.get('titre') or '').strip()
        delai_visibilite = request.POST.get('delai_visibilite', 'IMMEDIAT')
        selected_bureau_ids = request.POST.getlist('bureaux_autorises')

        if not titre or len(titre) > 255:
            messages.error(request, "Le titre est obligatoire et ne peut pas dépasser 255 caractères.")
            return redirect('verser')
        if delai_visibilite not in dict(DocumentArchive.DELAI_CHOICES):
            messages.error(request, "Le délai de visibilité sélectionné est invalide.")
            return redirect('verser')

        fichier = None
        contenu_texte = request.POST.get('contenu_texte', '')
        modele_slug = None

        if mode_verser == 'LOCAL':
            fichier = request.FILES.get('fichier')
        elif mode_verser == 'SCAN':
            scan_pages_b64_json = request.POST.get('scan_pages_b64_json')
            scan_b64 = request.POST.get('scan_b64')
            
            image_list = []
            if scan_pages_b64_json:
                try:
                    image_list = json.loads(scan_pages_b64_json)
                except Exception:
                    pass
            if not image_list and scan_b64:
                image_list = [scan_b64]

            if image_list:
                try:
                    fichier = generate_multipage_pdf_from_images(
                        image_list,
                        filename_prefix=f"Scan_{titre[:20]}",
                    )
                except ValidationError as exc:
                    messages.error(request, exc.messages[0])
                    return redirect('verser')
            else:
                fichier = request.FILES.get('fichier')
        elif mode_verser == 'MODELE':
            modele_slug = request.POST.get('modele_slug')
            model_pages = _get_model_page_images(request.POST)

            if model_pages:
                try:
                    fichier = generate_multipage_pdf_from_images(
                        model_pages,
                        filename_prefix=f"Doc_{titre[:20]}",
                        auto_orient=True,
                    )
                except ValidationError as exc:
                    messages.error(request, exc.messages[0])
                    return redirect('verser')
            elif contenu_texte:
                fichier = generate_vector_pdf_from_model(
                    titre,
                    contenu_texte,
                    author_name=request.user.get_full_name() or request.user.username,
                    bureau_name=user_bureau.nom if user_bureau else "OREPA-Ouest",
                )
            else:
                messages.error(request, "Le modèle ne contient aucun contenu à verser.")
                return redirect('verser')

        masquer_pour_meme_bureau = _hide_document_from_ccs_members(request.user, request.POST)

        if titre and (fichier or contenu_texte):
            if fichier:
                try:
                    validate_uploaded_file(fichier)
                except ValidationError as exc:
                    messages.error(request, exc.messages[0])
                    return redirect('verser')

            signature_bureau_id = request.POST.get('signature_bureau', '').strip()
            signature_agent_id = request.POST.get('signature_agent', '').strip()
            signature_bureau = (
                Bureau.objects.filter(pk=int(signature_bureau_id)).first()
                if signature_bureau_id.isdigit() else None
            )
            signature_agent = (
                Utilisateur.objects.filter(
                    pk=int(signature_agent_id), is_active=True, est_approuve=True
                ).first()
                if signature_agent_id.isdigit() else None
            )
            candidate_doc = DocumentArchive(
                titre=titre, fichier=fichier, bureau_emetteur=user_bureau,
            )
            compta_flow = resolve_comptabilite_flow(candidate_doc)

            if signature_bureau_id and not signature_bureau:
                messages.error(request, "Le bureau destinataire sélectionné est invalide.")
                return redirect('verser')
            if signature_agent_id and not signature_agent:
                messages.error(request, "L'agent destinataire sélectionné n'est pas actif ou approuvé.")
                return redirect('verser')
            if signature_bureau and not DocumentPublishingService.allowed_target_bureaux(user_bureau).filter(id=signature_bureau.id).exists():
                messages.error(request, "Ce bureau ne peut pas recevoir de demande de signature depuis votre bureau.")
                return redirect('verser')
            if signature_agent and (not signature_bureau or signature_agent.bureau_id != signature_bureau.id):
                messages.error(request, "L'agent sélectionné ne fait pas partie du bureau destinataire.")
                return redirect('verser')
            if (compta_flow or signature_bureau) and (
                not fichier or not getattr(fichier, 'name', '').lower().endswith('.pdf')
            ):
                messages.error(request, "Les circuits de signature exigent un document PDF. Convertissez le fichier avant de le verser.")
                return redirect('verser')

            doc = DocumentArchive.objects.create(
                titre=titre,
                fichier=fichier,
                contenu_texte=contenu_texte,
                modele_slug=modele_slug,
                auteur=request.user,
                bureau_emetteur=user_bureau,
                statut='ACTIF',
                delai_visibilite=delai_visibilite,
                est_prive_bureau=False,
                masquer_pour_meme_bureau=masquer_pour_meme_bureau
            )

            target_bureaux = DocumentPublishingService.resolve_target_bureaux(
                selected_ids=selected_bureau_ids,
                user_bureau=user_bureau,
                include_user_bureau=True,
            )

            if compta_flow:
                _circuit_code, workflow_steps, _final_bureaus = compta_flow
                target_bureaux = [user_bureau, workflow_steps[0]]
            elif signature_bureau:
                targets = [bureau for bureau in target_bureaux if not signature_agent or bureau.id != signature_bureau.id]
                if not signature_agent:
                    targets.append(signature_bureau)
                target_bureaux = list({bureau.id: bureau for bureau in [*targets, user_bureau] if bureau}.values())

            bureau_source_nom = user_bureau.nom if user_bureau else "l'Administration des Archives"
            DocumentPublishingService.publish_document(
                document=doc,
                target_bureaux=target_bureaux,
                source_bureau=user_bureau,
                message_prefix=f"Nouveau versement transmis par {bureau_source_nom}",
                delai_visibilite=delai_visibilite,
            )

            if compta_flow:
                SignatureWorkflowService.create_task(doc, compta_flow[1][0], request.user, ordre=1, automatic=True, circuit_code=compta_flow[0], notify=False)
            elif signature_bureau:
                already_notified = doc.bureaux_autorises.filter(id=signature_bureau.id).exists()
                SignatureWorkflowService.create_task(doc, signature_bureau, request.user, agent=signature_agent, notify=not already_notified)

            enregistrer_audit(request, 'VERSEMENT', f"Versement du document '{doc.titre}' (Mode: {mode_verser})")
            messages.success(request, f"Le document '{doc.titre}' a été versé avec succès avec son fichier PDF.")
            return redirect('archives_list')
        else:
            messages.error(request, "Veuillez fournir un titre et un fichier ou contenu valide pour effectuer le versement.")

    context = {
        'page_title': 'Verser un document',
        'bureaux': bureaux,
        'agents_destinataires': Utilisateur.objects.filter(is_active=True, est_approuve=True, bureau__in=bureaux).select_related('bureau').order_by('last_name', 'first_name'),
        'user_bureau': user_bureau,
        'is_ccs_coordinator': bool(getattr(request.user, 'is_coordonnateur_supervision', False)),
        'modeles': MODELES_DOCUMENTS_BUREAU,
    }
    return render(request, 'archives/verser.html', context)


@login_required
def mon_bureau_view(request):
    """
    Espace personnel Mon Bureau (/mon-bureau/).
    Gère les documents personnels non encore publiés de l'agent.
    """
    user = request.user
    user_bureau = user.bureau

    fichiers_prives = DocumentArchive.objects.filter(
        auteur=user,
        est_prive_bureau=True
    ).order_by('-date_modification')

    signature_tasks = DocumentSignatureTask.objects.filter(
        status='PENDING', bureau_destinataire=user_bureau,
    ).filter(Q(agent_destinataire__isnull=True) | Q(agent_destinataire=user)).select_related(
        'document', 'assigne_par', 'bureau_destinataire', 'agent_destinataire'
    ) if user_bureau else DocumentSignatureTask.objects.none()

    context = {
        'page_title': 'Mon Bureau - Espace de Travail Personnel',
        'user_bureau': user_bureau,
        'fichiers_prives': fichiers_prives,
        'signature_tasks': signature_tasks,
        'modeles': MODELES_DOCUMENTS_BUREAU,
    }
    return render(request, 'archives/mon_bureau.html', context)


@login_required
@require_POST
def partager_pour_signature_view(request, doc_id):
    document = get_object_or_404(DocumentArchive, id=doc_id)
    if not document.fichier or not document.fichier.name.lower().endswith('.pdf'):
        messages.error(request, "Seuls les documents PDF peuvent être envoyés pour signature.")
        return redirect('archives_list')
    if not DocumentAccessPolicy.can_view(request.user, document):
        return HttpResponseForbidden()
    if not DocumentAccessPolicy.can_delete(request.user, document):
        return HttpResponseForbidden("Seul le bureau d'origine ou l'auteur peut créer une demande de signature.")
    bureau_id = request.POST.get('bureau_destinataire')
    bureau = get_object_or_404(Bureau, id=bureau_id) if bureau_id else None
    if not bureau or bureau == request.user.bureau:
        messages.error(request, "Choisissez un bureau destinataire différent de votre bureau.")
        return redirect('archives_list')
    allowed_bureaus = DocumentPublishingService.allowed_target_bureaux(request.user.bureau)
    if not request.user.is_admin_archives and not allowed_bureaus.filter(id=bureau.id).exists():
        return HttpResponseForbidden()
    agent_id = request.POST.get('agent_destinataire')
    agent = None
    if agent_id:
        agent = get_object_or_404(Utilisateur, id=agent_id, bureau=bureau, is_active=True, est_approuve=True)
    SignatureWorkflowService.create_task(document, bureau, request.user, agent=agent,
                                         ordre=document.signature_tasks.count() + 1)
    if not agent and not document.bureaux_autorises.filter(id=bureau.id).exists():
        document.bureaux_autorises.add(bureau)
    messages.success(request, f"Demande de signature envoyée à {agent.get_full_name() if agent else bureau.nom}.")
    return redirect('archives_list')


@login_required
def signer_document_view(request, task_id):
    task = get_object_or_404(DocumentSignatureTask.objects.select_related('document', 'bureau_destinataire', 'agent_destinataire'), id=task_id)
    user = request.user
    if task.status != 'PENDING' or user.bureau_id != task.bureau_destinataire_id or (task.agent_destinataire_id and task.agent_destinataire_id != user.id):
        return HttpResponseForbidden()
    if request.method == 'POST':
        signature = request.POST.get('signature_png', '')
        try:
            placements = json.loads(request.POST.get('placements', '[]'))
            if not signature.startswith('data:image/png;base64,') or not isinstance(placements, list) or not placements:
                raise ValueError("Dessinez votre signature et placez au moins un bloc sur le document.")
            finished = SignatureWorkflowService.complete(task, user, signature, placements)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            messages.error(request, str(exc))
            return redirect('signer_document', task_id=task.id)
        enregistrer_audit(request, 'SIGNATURE_DOCUMENT', f"Signature de '{task.document.titre}' (tâche {task.id})")
        messages.success(request, "Document signé et retourné. Le circuit passe au prochain bureau." if not finished else "Document signé et versé dans le bureau destinataire.")
        return redirect('mon_bureau')
    return render(request, 'archives/signer_document.html', {'task': task})


@login_required
def signature_page_preview_view(request, task_id, page_number):
    task = get_object_or_404(DocumentSignatureTask.objects.select_related('document', 'bureau_destinataire', 'agent_destinataire'), id=task_id)
    user = request.user
    if task.status != 'PENDING' or user.bureau_id != task.bureau_destinataire_id or (task.agent_destinataire_id and task.agent_destinataire_id != user.id):
        return HttpResponseForbidden()
    if page_number < 1 or not task.document.fichier:
        raise Http404
    try:
        import pymupdf
        with task.document.fichier.open('rb') as pdf_file:
            pdf = pymupdf.open(stream=pdf_file.read(), filetype='pdf')
            if page_number > pdf.page_count:
                raise Http404
            page = pdf.load_page(page_number - 1)
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1.25, 1.25), alpha=False)
            png_bytes = pixmap.tobytes('png')
            pdf.close()
            response = HttpResponse(png_bytes, content_type='image/png')
            response['Cache-Control'] = 'private, no-store'
            return response
    except Http404:
        raise
    except Exception as exc:
        raise Http404('Aperçu de page indisponible.') from exc


@login_required
def editer_document_bureau_view(request, doc_id=None):
    """
    Éditeur de document personnel dans Mon Bureau (/mon-bureau/nouveau/ ou /mon-bureau/editer/<doc_id>/).
    Supports 2 actions : 'BROUILLON' (sauvegarde privée rééditable) et 'PUBLIER' (génération PDF et transfert aux archives).
    """
    user = request.user
    user_bureau = user.bureau

    doc = None
    if doc_id:
        doc = get_object_or_404(DocumentArchive, id=doc_id, auteur=user, est_prive_bureau=True)

    modele_key = request.GET.get('modele')
    initial_titre = ""
    initial_contenu = ""

    if not doc and modele_key in MODELES_DOCUMENTS_BUREAU:
        initial_titre = MODELES_DOCUMENTS_BUREAU[modele_key]['titre']
        initial_contenu = MODELES_DOCUMENTS_BUREAU[modele_key]['contenu']

    if request.method == 'POST':
        action_type = request.POST.get('action_type', 'BROUILLON')
        titre = request.POST.get('titre')
        contenu_texte = request.POST.get('contenu_texte', '')
        model_snapshot_html = request.POST.get('model_snapshot_html', '')
        if model_snapshot_html:
            contenu_texte = model_snapshot_html
        modele_slug = request.POST.get('modele_slug')
        delai_visibilite = request.POST.get('delai_visibilite', 'IMMEDIAT')
        selected_bureau_ids = request.POST.getlist('bureaux_autorises')
        model_pages = _get_model_page_images(request.POST)
        nouveau_fichier = request.FILES.get('fichier')

        masquer_pour_meme_bureau = _hide_document_from_ccs_members(request.user, request.POST)

        if not titre or len(titre) > 255:
            messages.error(request, "Le titre est obligatoire et ne peut pas dépasser 255 caractères.")
        elif delai_visibilite not in dict(DocumentArchive.DELAI_CHOICES):
            messages.error(request, "Le délai de visibilité sélectionné est invalide.")
        else:
            is_draft = (action_type == 'BROUILLON')
            is_official_model = bool(modele_slug and modele_slug != 'PLAIN')

            if is_official_model:
                if not model_pages and not (is_draft and contenu_texte):
                    messages.error(request, "Les feuilles du modèle n'ont pas été capturées. Réouvrez le modèle et réessayez.")
                    return redirect('editer_document_bureau', doc_id=doc.id) if doc else redirect('creer_document_bureau')
                if model_pages:
                    try:
                        nouveau_fichier = generate_multipage_pdf_from_images(
                            model_pages,
                            filename_prefix=f"Doc_{titre[:20]}",
                            auto_orient=True,
                        )
                    except ValidationError as exc:
                        messages.error(request, exc.messages[0])
                        return redirect('editer_document_bureau', doc_id=doc.id) if doc else redirect('creer_document_bureau')
                elif not is_draft:
                    nouveau_fichier = generate_vector_pdf_from_model(
                        titre,
                        contenu_texte,
                        author_name=request.user.get_full_name() or request.user.username,
                        bureau_name=user_bureau.nom if user_bureau else "OREPA-Ouest",
                    )
            elif not is_draft and not nouveau_fichier and contenu_texte:
                author_name = request.user.get_full_name() or request.user.username
                bureau_name = user_bureau.nom if user_bureau else "OREPA-Ouest"
                nouveau_fichier = generate_vector_pdf_from_model(titre, contenu_texte, author_name=author_name, bureau_name=bureau_name)

            if nouveau_fichier:
                try:
                    validate_uploaded_file(nouveau_fichier)
                except ValidationError as exc:
                    messages.error(request, exc.messages[0])
                    return redirect('editer_document_bureau', doc_id=doc.id) if doc else redirect('creer_document_bureau')

            if doc:
                doc.titre = titre
                # Ne jamais remplacer les modifications enregistrées par un
                # POST vide provenant d'un ancien navigateur/client.
                if contenu_texte or not doc.contenu_texte:
                    doc.contenu_texte = contenu_texte
                doc.delai_visibilite = delai_visibilite
                if modele_slug:
                    doc.modele_slug = modele_slug
                doc.est_prive_bureau = is_draft
                doc.masquer_pour_meme_bureau = masquer_pour_meme_bureau
                if nouveau_fichier:
                    doc.fichier = nouveau_fichier
                doc.save()
            else:
                doc = DocumentArchive.objects.create(
                    titre=titre,
                    contenu_texte=contenu_texte,
                    modele_slug=modele_slug,
                    fichier=nouveau_fichier,
                    auteur=user,
                    bureau_emetteur=user_bureau,
                    statut='ACTIF',
                    delai_visibilite=delai_visibilite,
                    est_prive_bureau=is_draft,
                    masquer_pour_meme_bureau=masquer_pour_meme_bureau
                )

            selected_targets = DocumentPublishingService.resolve_target_bureaux(
                selected_ids=selected_bureau_ids,
                user_bureau=user_bureau,
                include_user_bureau=True,
            )
            if is_draft:
                doc.bureaux_autorises.set(selected_targets)
                enregistrer_audit(request, 'VERSEMENT', f"Édition du brouillon personnel '{doc.titre}'")
                messages.success(request, f"Le brouillon '{doc.titre}' a été enregistré dans votre bureau.")
                return redirect('mon_bureau')

            target_bureaux = DocumentPublishingService.resolve_target_bureaux(
                selected_ids=selected_bureau_ids,
                user_bureau=user_bureau,
                include_user_bureau=True,
            )
            bureau_source_nom = user_bureau.nom if user_bureau else "l'Administration des Archives"
            DocumentPublishingService.publish_document(
                document=doc,
                target_bureaux=target_bureaux,
                source_bureau=user_bureau,
                message_prefix=f"Publication officielle transmise par {bureau_source_nom}",
                delai_visibilite=delai_visibilite,
            )

            enregistrer_audit(request, 'VERSEMENT', f"Publication officielle du document '{doc.titre}' vers l'archivage")
            messages.success(request, f"Le document '{doc.titre}' a été publié officiellement dans l'archivage avec son fichier PDF.")
            return redirect('archives_list')

    bureaux = DocumentPublishingService.allowed_target_bureaux(user_bureau)

    context = {
        'page_title': f"Édition - {doc.titre}" if doc else "Nouveau Document de Travail",
        'doc': doc,
        'initial_titre': initial_titre,
        'initial_contenu': initial_contenu,
        'modeles': MODELES_DOCUMENTS_BUREAU,
        'bureaux': bureaux,
        'selected_bureau_ids': set(doc.bureaux_autorises.values_list('id', flat=True)) if doc else set(),
        'user_bureau': user_bureau,
        'is_ccs_coordinator': bool(getattr(user, 'is_coordonnateur_supervision', False)),
    }
    return render(request, 'archives/editer_document_bureau.html', context)


@login_required
@require_POST
def supprimer_brouillon_view(request, doc_id):
    """Supprime uniquement un brouillon privé appartenant à l'utilisateur connecté."""
    doc = get_object_or_404(
        DocumentArchive,
        id=doc_id,
        auteur=request.user,
        est_prive_bureau=True,
    )
    titre_doc = doc.titre
    if doc.fichier:
        doc.fichier.delete(save=False)
    doc.delete()

    enregistrer_audit(request, 'SUPPRESSION_DOCUMENT', f"Suppression du brouillon personnel '{titre_doc}'")
    messages.success(request, f"Le brouillon '{titre_doc}' a été supprimé.")
    return redirect('mon_bureau')


@login_required
@require_POST
def publier_vers_archivage_view(request, doc_id):
    user = request.user
    user_bureau = user.bureau

    doc = get_object_or_404(DocumentArchive, id=doc_id, auteur=user, est_prive_bureau=True)

    if getattr(user, 'is_coordonnateur_supervision', False):
        doc.masquer_pour_meme_bureau = _hide_document_from_ccs_members(user, request.POST)
        doc.save()

    # Un modèle doit repasser par le navigateur pour être capturé fidèlement avant publication.
    if not doc.fichier and doc.contenu_texte:
        if doc.modele_slug and doc.modele_slug != 'PLAIN':
            messages.info(request, "Le modèle doit être recapturé avant sa publication pour conserver sa mise en page.")
            editor_url = reverse('editer_document_bureau', args=[doc.id])
            return redirect(f'{editor_url}?publier=1')
        author_name = request.user.get_full_name() or request.user.username
        bureau_name = user_bureau.nom if user_bureau else "OREPA-Ouest"
        pdf_file = generate_vector_pdf_from_model(doc.titre, doc.contenu_texte, author_name=author_name, bureau_name=bureau_name)
        doc.fichier = pdf_file
        doc.save(update_fields=['fichier'])

    selected_bureau_ids = list(doc.bureaux_autorises.values_list('id', flat=True))
    bureaux = DocumentPublishingService.resolve_target_bureaux(
        selected_ids=selected_bureau_ids,
        user_bureau=user_bureau,
        include_user_bureau=True,
    )
    bureau_source_nom = user_bureau.nom if user_bureau else "l'Administration des Archives"
    DocumentPublishingService.publish_document(
        document=doc,
        target_bureaux=bureaux,
        source_bureau=user_bureau,
        message_prefix=f"Publication officielle transmise par {bureau_source_nom}",
        delai_visibilite=doc.delai_visibilite,
    )

    enregistrer_audit(request, 'VERSEMENT', f"Publication officielle du document '{doc.titre}' vers l'archivage")
    messages.success(request, f"Le document '{doc.titre}' a été transféré avec succès vers l'archivage public avec son fichier PDF.")
    return redirect('mon_bureau')


@admin_archives_required
def admin_dashboard_view(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        user_id = request.POST.get('user_id')
        if action == 'supprimer' and user_id:
            target_user = get_object_or_404(Utilisateur, id=user_id)
            if target_user.is_superuser:
                messages.error(request, "Impossible de supprimer le compte du Super-Administrateur.")
            else:
                nom_complet = target_user.get_full_name() or target_user.username
                AccountRegistrationService.delete_account(target_user, request)
                messages.error(request, f"Le compte de {nom_complet} a été définitivement supprimé. Cet utilisateur devra se réinscrire pour accéder à nouveau au système.")
            return redirect('admin_dashboard')

    total_attente = Utilisateur.objects.filter(
        est_approuve=False, is_superuser=False, email_verifie=True
    ).exclude(statut_inscription__in=['REFUSE', 'SUSPENDU']).count()
    total_utilisateurs = Utilisateur.objects.filter(est_approuve=True, is_active=True).count()
    total_documents = DocumentArchive.objects.count()
    total_permissions = PermissionBureau.objects.count()

    agents_actifs_list = Utilisateur.objects.filter(est_approuve=True, is_active=True).select_related('bureau').order_by('-date_joined')

    context = {
        'page_title': 'Super-Administration des Archives',
        'total_attente': total_attente,
        'total_utilisateurs': total_utilisateurs,
        'total_documents': total_documents,
        'total_permissions': total_permissions,
        'agents_actifs_list': agents_actifs_list,
    }
    return render(request, 'archives/admin_dashboard.html', context)


@admin_archives_required
def apercu_fiche_inscription_view(_request, user_id):
    """Affiche la fiche PDF d'inscription uniquement dans l'espace administrateur."""
    agent = get_object_or_404(Utilisateur, id=user_id)
    if not agent.fiche_pdf or not agent.fiche_pdf.name:
        raise Http404("Fiche d'inscription introuvable")
    if not agent.fiche_pdf.storage.exists(agent.fiche_pdf.name):
        raise Http404("Fiche d'inscription introuvable")

    return FileResponse(
        agent.fiche_pdf.open('rb'),
        as_attachment=False,
        filename=os.path.basename(agent.fiche_pdf.name),
        content_type='application/pdf',
    )


@admin_archives_required
def admin_inscriptions_view(request):
    inscriptions = Utilisateur.objects.filter(
        is_superuser=False, email_verifie=True
    ).order_by('-date_joined')

    if request.method == 'POST':
        action = request.POST.get('action')
        user_id = request.POST.get('user_id')
        admin_signature_b64 = request.POST.get('admin_signature_b64')
        sig_file = request.FILES.get('admin_signature_file')

        processed_admin_sig_b64 = None
        if sig_file:
            processed_buf = process_signature_image(sig_file, bg_white=True)
            if processed_buf:
                raw_b64 = base64.b64encode(processed_buf.getvalue()).decode('utf-8')
                processed_admin_sig_b64 = f"data:image/png;base64,{raw_b64}"
        elif admin_signature_b64:
            processed_buf = process_signature_image(admin_signature_b64, bg_white=True)
            if processed_buf:
                raw_b64 = base64.b64encode(processed_buf.getvalue()).decode('utf-8')
                processed_admin_sig_b64 = f"data:image/png;base64,{raw_b64}"
            else:
                processed_admin_sig_b64 = admin_signature_b64

        if user_id and action in ['approuver', 'refuser', 'suspendre', 'reactiver', 'supprimer']:
            target_user = get_object_or_404(Utilisateur, id=user_id)
            nom_complet = target_user.get_full_name() or target_user.username
            bureau_nom = target_user.bureau.nom if target_user.bureau else "Administration Générale"

            if action == 'approuver':
                try:
                    target_user = AccountRegistrationService.approve_account(target_user, request.user, request)
                except ValueError as exc:
                    messages.error(request, str(exc))
                    return redirect('admin_inscriptions')

                pdf_signed_admin = generate_registration_pdf(target_user, include_code=False, admin_user=request.user, admin_signature_b64=processed_admin_sig_b64)
                target_user.fiche_pdf.save(pdf_signed_admin.name, pdf_signed_admin, save=True)
                email_sent = AccountRegistrationService.send_status_notification(target_user, 'APPROUVE', request)

                messages.success(
                    request,
                    f"La demande de {nom_complet} ({bureau_nom}) a été approuvée et signée officiellement ! Le compte est actif."
                )

                if not email_sent:
                    messages.warning(request, "Le compte est activé, mais le courriel d'acceptation n'a pas pu être envoyé.")

            elif action == 'refuser':
                AccountRegistrationService.reject_account(target_user, request)
                if not AccountRegistrationService.send_status_notification(target_user, 'REFUSE', request):
                    messages.error(request, "Le refus est enregistré, mais son courriel n'a pas pu être envoyé.")
                messages.warning(request, f"La demande d'inscription de {nom_complet} a été refusée.")

            elif action == 'suspendre':
                try:
                    AccountRegistrationService.suspend_account(target_user, request)
                except ValueError as exc:
                    messages.error(request, str(exc))
                    return redirect('admin_inscriptions')
                messages.warning(request, f"Le compte de {nom_complet} est suspendu.")
                if not AccountRegistrationService.send_status_notification(target_user, 'SUSPENDU', request):
                    messages.error(request, "Le compte est suspendu, mais son courriel de notification n'a pas pu être envoyé.")

            elif action == 'reactiver':
                try:
                    AccountRegistrationService.reactivate_account(target_user, request)
                except ValueError as exc:
                    messages.error(request, str(exc))
                    return redirect('admin_inscriptions')
                messages.success(request, f"Le compte de {nom_complet} est réactivé.")

            elif action == 'supprimer':
                AccountRegistrationService.delete_account(target_user, request)
                messages.error(request, f"Le compte de {nom_complet} a été définitivement supprimé.")

            return redirect('admin_inscriptions')

    context = {
        'page_title': 'Gestion Générale des Inscriptions',
        'inscriptions': inscriptions,
    }
    return render(request, 'archives/admin_inscriptions.html', context)


@admin_archives_required
def admin_diffusion_view(request):
    bureaux = Bureau.objects.all().order_by('id')
    documents_diffuses = DocumentArchive.objects.all().order_by('-date_creation')[:15]

    if request.method == 'POST':
        titre = request.POST.get('titre')
        fichier = request.FILES.get('fichier')
        mode = request.POST.get('diffusion_mode', 'ALL')
        selected_bureau_ids = request.POST.getlist('bureaux_selectionnes')

        if titre and fichier:
            try:
                validate_uploaded_file(fichier)
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
                return redirect('admin_diffusion')

            doc = DocumentArchive.objects.create(
                titre=titre,
                fichier=fichier,
                auteur=request.user,
                bureau_emetteur=request.user.bureau,
                statut='ACTIF',
                delai_visibilite='IMMEDIAT',
                est_prive_bureau=False
            )

            if mode == 'ALL':
                target_bureaux = list(bureaux)
            else:
                target_bureaux = list(Bureau.objects.filter(id__in=selected_bureau_ids))

            DocumentPublishingService.publish_document(
                document=doc,
                target_bureaux=target_bureaux,
                source_bureau=request.user.bureau,
                message_prefix="Nouveau document/modèle diffusé par l'Administration des Archives",
            )

            enregistrer_audit(request, 'DIFFUSION_GLOBALE', f"Diffusion du document '{titre}' à {len(target_bureaux)} bureau(x)")
            messages.success(request, f"Le document/modèle '{titre}' a été diffusé avec succès.")
            return redirect('admin_diffusion')
        else:
            messages.error(request, "Veuillez fournir un titre et joindre un fichier à diffuser.")

    context = {
        'page_title': 'Diffusion Globale de Documents',
        'bureaux': bureaux,
        'documents_diffuses': documents_diffuses,
    }
    return render(request, 'archives/admin_diffusion.html', context)


@admin_archives_required
def admin_matrice_acces_view(request):
    bureaux = Bureau.objects.all().order_by('id')
    permissions = PermissionBureau.objects.select_related('bureau_source', 'bureau_beneficiaire').all()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'ajouter':
            source_id = request.POST.get('bureau_source_id')
            beneficiaire_id = request.POST.get('bureau_beneficiaire_id')

            if source_id and beneficiaire_id:
                if source_id == beneficiaire_id:
                    messages.error(request, "Un bureau a déjà accès à ses propres archives par défaut.")
                else:
                    b_source = get_object_or_404(Bureau, id=source_id)
                    b_beneficiaire = get_object_or_404(Bureau, id=beneficiaire_id)
                    
                    perm, created = PermissionBureau.objects.get_or_create(
                        bureau_source=b_source,
                        bureau_beneficiaire=b_beneficiaire
                    )
                    if created:
                        enregistrer_audit(request, 'PERMISSON_MATRICE', f"Autorisation accordée : {b_beneficiaire.code} -> {b_source.code}")
                        messages.success(request, f"Autorisation accordée : Le bureau '{b_beneficiaire.nom}' peut maintenant accéder aux archives du bureau '{b_source.nom}'.")
                    else:
                        messages.info(request, "Cette autorisation existe déjà dans le système.")
            return redirect('admin_matrice_acces')

        elif action == 'revoquer':
            perm_id = request.POST.get('permission_id')
            if perm_id:
                perm = get_object_or_404(PermissionBureau, id=perm_id)
                perm_info = f"{perm.bureau_beneficiaire.nom} -> {perm.bureau_source.nom}"
                perm.delete()
                enregistrer_audit(request, 'PERMISSON_MATRICE', f"Autorisation révoquée : {perm_info}")
                messages.warning(request, f"L'autorisation pour '{perm_info}' a été révoquée.")
            return redirect('admin_matrice_acces')

    context = {
        'page_title': 'Matrice des Autorisations Inter-Bureaux',
        'bureaux': bureaux,
        'permissions': permissions,
    }
    return render(request, 'archives/admin_matrice_acces.html', context)
