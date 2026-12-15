"""Modèle de traçabilité et d'audit du système.

Le journal d'audit sert à conserver une trace des opérations sensibles : connexion,
publication, approbation, refus, suppression et actions administratives.
C'est la preuve historique qui permet de comprendre ce qui s'est passé dans le système.
"""
import json
import logging

from django.db import models
from django.conf import settings
from accounts.client_ip import get_client_ip

class JournalAudit(models.Model):
    """
    Modèle d'audit et de traçabilité des actions dans le système OREPA-Archives.
    Enregistre les connexions, versements, téléchargements, approbations et modifications.
    """
    ACTION_CHOICES = (
        ('CONNEXION', 'Connexion Utilisateur'),
        ('DECONNEXION', 'Déconnexion'),
        ('VERSEMENT', 'Versement de Document'),
        ('TELECHARGEMENT', 'Téléchargement de Document'),
        ('APPROBATION_INSCRIPTION', 'Approbation Inscription'),
        ('REFUS_INSCRIPTION', 'Refus / Désactivation Inscription'),
        ('SUPPRESSION_UTILISATEUR', 'Suppression de Compte'),
        ('MODIFICATION_SECURITE', 'Modification du Code d\'Accès'),
        ('DIFFUSION_GLOBALE', 'Diffusion Globale Admin'),
        ('PERMISSON_MATRICE', 'Modification Matrice d\'Accès'),
        ('SUPPRESSION_DOCUMENT', 'Suppression de Document'),
    )

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='actions_audit',
        verbose_name="Utilisateur à l'origine"
    )
    action = models.CharField(max_length=50, choices=ACTION_CHOICES, verbose_name="Type d'action")
    details = models.TextField(verbose_name="Détails / Description de l'action")
    adresse_ip = models.CharField(max_length=45, blank=True, default='', verbose_name="Adresse IP")
    date_action = models.DateTimeField(auto_now_add=True, verbose_name="Horodatage")

    class Meta:
        verbose_name = "Entrée du Journal d'Audit"
        verbose_name_plural = "Journal d'Audit"
        ordering = ['-date_action']

    def __str__(self):
        user_str = self.utilisateur.get_full_name() if self.utilisateur else "Système"
        return f"[{self.date_action.strftime('%d/%m/%Y %H:%M')}] {user_str} - {self.get_action_display()}"


def enregistrer_audit(request, action, details):
    """
    Fonction utilitaire pour consigner une action dans le journal d'audit.
    """
    ip = get_client_ip(request) if request else ''
    user = request.user if (request and request.user.is_authenticated) else None
    
    JournalAudit.objects.create(
        utilisateur=user,
        action=action,
        details=details,
        adresse_ip=ip
    )
    logging.getLogger('orepa.audit').info(json.dumps({
        'action': action,
        'details': details,
        'user_id': getattr(user, 'pk', None),
        'username': getattr(user, 'username', None),
        'ip': ip,
        'user_agent': request.META.get('HTTP_USER_AGENT', '') if request else '',
    }, ensure_ascii=False, separators=(',', ':')))
