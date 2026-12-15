"""Modèle métier des documents archivés et des notifications.

C'est la pièce centrale du système documentaire :
- un document a un auteur et un bureau d'émission,
- il peut être visible ou privé selon les permissions,
- il peut générer des notifications pour les bureaux destinataires.
"""
from io import BytesIO

from PIL import Image
from django.core.files.base import ContentFile
from django.db import models
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from accounts.models import Bureau
from core.validators import sanitize_html_content, sanitize_model_html_content, validate_uploaded_file


def _strip_image_metadata(uploaded_file):
    filename = uploaded_file.name
    image = Image.open(uploaded_file)
    width, height = image.size
    if width <= 0 or height <= 0 or width * height > 20_000_000:
        raise ValueError('Les dimensions de cette image dépassent la limite autorisée.')
    image.load()
    output = BytesIO()
    if image.format == 'JPEG':
        image.convert('RGB').save(output, format='JPEG', quality=92, optimize=True)
    elif image.format == 'PNG':
        image.save(output, format='PNG', optimize=True)
    else:
        return uploaded_file
    output.seek(0)
    return ContentFile(output.getvalue(), name=filename)


class DocumentArchive(models.Model):
    STATUT_CHOICES = (
        ('ACTIF', 'Actif'),
        ('EN_ATTENTE', 'En attente'),
        ('ARCHIVE', 'Archivé'),
    )

    DELAI_CHOICES = (
        ('IMMEDIAT', 'Immédiat'),
        ('24H', '24 Heures'),
        ('7JOURS', '7 Jours'),
    )

    titre = models.CharField(max_length=255, verbose_name="Titre du document")
    fichier = models.FileField(
        upload_to='archives_documents/',
        null=True,
        blank=True,
        validators=[validate_uploaded_file],
        verbose_name="Fichier attaché"
    )
    taille_octets = models.PositiveBigIntegerField(default=0, editable=False)
    contenu_texte = models.TextField(blank=True, default='', verbose_name="Contenu Texte (Édition en ligne)")
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documents_crees',
        verbose_name="Auteur / Émetteur"
    )
    auteur_nom = models.CharField(max_length=255, blank=True, default='')
    bureau_emetteur = models.ForeignKey(
        Bureau,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documents_emis',
        verbose_name="Bureau d'origine (Null pour l'Administration Générale Super-Admin)"
    )
    bureaux_autorises = models.ManyToManyField(
        Bureau,
        blank=True,
        related_name='documents_autorises',
        verbose_name="Bureaux cibles autorisés"
    )
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    date_modification = models.DateTimeField(auto_now=True, verbose_name="Dernière modification")
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='ACTIF', verbose_name="Statut")
    delai_visibilite = models.CharField(max_length=20, choices=DELAI_CHOICES, default='IMMEDIAT', verbose_name="Délai de visibilité")
    est_prive_bureau = models.BooleanField(default=False, verbose_name="Document privé")
    masquer_pour_meme_bureau = models.BooleanField(default=False, verbose_name="Masquer pour les membres du même bureau")
    modele_slug = models.CharField(max_length=150, null=True, blank=True, verbose_name="Slug du modèle officiel utilisé")

    class Meta:
        verbose_name = "Document d'Archive"
        verbose_name_plural = "Documents d'Archives"
        ordering = ['-date_creation']

    def __str__(self):
        bureau_code = self.bureau_emetteur.code if self.bureau_emetteur else "ADMIN_GLOBALE"
        return f"{self.titre} ({bureau_code})"

    def save(self, *args, **kwargs):
        if self.fichier and not getattr(self.fichier, '_committed', True):
            extension = self.fichier.name.rsplit('.', 1)[-1].lower()
            if extension in {'jpg', 'jpeg', 'png'}:
                self.fichier = _strip_image_metadata(self.fichier)
        if self.auteur:
            self.auteur_nom = self.auteur.get_full_name() or self.auteur.username
        if self.contenu_texte:
            if self.modele_slug and self.modele_slug != 'PLAIN':
                self.contenu_texte = sanitize_model_html_content(self.contenu_texte)
            else:
                self.contenu_texte = sanitize_html_content(self.contenu_texte)
        try:
            self.taille_octets = self.fichier.size if self.fichier else len((self.contenu_texte or '').encode('utf-8'))
        except (OSError, ValueError):
            self.taille_octets = len((self.contenu_texte or '').encode('utf-8'))
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'taille_octets', 'auteur_nom'}
        super().save(*args, **kwargs)

    def can_be_accessed_by(self, user):
        from archives.policies import DocumentAccessPolicy

        return DocumentAccessPolicy.can_view(user, self)

    def visibility_is_due(self):
        if self.delai_visibilite == 'IMMEDIAT' or not self.date_creation:
            return True
        delays = {
            '24H': timedelta(hours=24),
            '7JOURS': timedelta(days=7),
        }
        return timezone.now() >= self.date_creation + delays.get(self.delai_visibilite, timedelta(0))

    @property
    def taille_formatee(self):
        """
        Calcule et retourne la taille du fichier ou du contenu texte sous forme lisible (Ko, Mo).
        """
        size = self.taille_octets

        if size >= 1024 * 1024:
            return f"{size / (1024 * 1024):.2f} Mo"
        elif size >= 1024:
            return f"{size / 1024:.1f} Ko"
        return f"{size} octets"


class Notification(models.Model):
    destinataire_bureau = models.ForeignKey(
        Bureau,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name="Bureau destinataire"
    )
    document = models.ForeignKey(
        DocumentArchive,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='notifications',
        verbose_name="Document associé"
    )
    message = models.TextField(verbose_name="Message de notification")
    date_envoi = models.DateTimeField(auto_now_add=True, verbose_name="Date d'envoi")
    lu = models.BooleanField(default=False, verbose_name="Marquée comme lue")

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        ordering = ['-date_envoi']
        indexes = [
            models.Index(
                fields=['destinataire_bureau'],
                condition=models.Q(lu=False),
                name='notif_unread_bureau_idx',
            ),
        ]

    def __str__(self):
        return f"Notification -> {self.destinataire_bureau.nom} ({self.date_envoi.strftime('%d/%m/%Y %H:%M')})"


class DocumentSignatureTask(models.Model):
    """Signature ou validation d'un document par un bureau ou un agent."""
    STATUS_CHOICES = (
        ('PENDING', 'À traiter'),
        ('COMPLETED', 'Signé et retourné'),
    )
    document = models.ForeignKey(DocumentArchive, on_delete=models.CASCADE, related_name='signature_tasks')
    bureau_destinataire = models.ForeignKey(Bureau, on_delete=models.CASCADE, related_name='signature_tasks')
    agent_destinataire = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='signature_tasks')
    assigne_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='signature_tasks_creees',
    )
    ordre = models.PositiveSmallIntegerField(default=1)
    dans_circuit_automatique = models.BooleanField(default=False)
    circuit_code = models.CharField(max_length=32, blank=True, default='')
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='PENDING')
    signature_png = models.TextField(blank=True, default='')
    placements = models.JSONField(default=list, blank=True, help_text='Page et coordonnées normalisées des blocs de signature.')
    date_creation = models.DateTimeField(auto_now_add=True)
    date_completion = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['ordre', 'date_creation']

    def __str__(self):
        return f"Signature {self.document_id} → {self.bureau_destinataire.code} ({self.status})"
