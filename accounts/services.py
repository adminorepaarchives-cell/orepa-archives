from __future__ import annotations

import logging
from typing import Any, Dict
from smtplib import SMTPException

from django.contrib.auth import authenticate
from django.contrib.auth import login as auth_login
from django.contrib.auth.models import AnonymousUser
from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse

from accounts.models import Utilisateur
from core.services import AuditService


logger = logging.getLogger(__name__)


class AccountRegistrationService:
    """Service de gestion de l'inscription et de l'activation du compte.

    Ce service regroupe les actions de compte qui sont liées au cycle de vie de
    l'utilisateur : connexion, validation, rejet, suppression et ouverture de session.
    Le but est de garder cette logique hors des vues, pour faciliter la maintenance
    et la testabilité.

    En pratique, cela rend les vues plus simples : elles n'ont plus à décider du
    statut du compte ou des règles métier complexes, elles demandent simplement au service
    de les exécuter.
    """

    @staticmethod
    def authenticate_user(username_or_email: str, password: str):
        # On autorise l'authentification par identifiant ou par email. Cela rend le
        # login plus pratique pour les utilisateurs sans connaître leur username.
        user_obj = Utilisateur.objects.filter(
            username=username_or_email
        ).first()

        if user_obj is None:
            user_obj = Utilisateur.objects.filter(email=username_or_email).first()

        if not user_obj:
            return None

        # Django authentifie correctement le mot de passe, puis on garde la logique
        # métier ailleurs pour décider si l'utilisateur a le droit de se connecter.
        return authenticate(username=user_obj.username, password=password)

    @staticmethod
    def approve_account(user: Utilisateur, admin_user: Any, request: Any = None) -> Utilisateur:
        # Une approbation active le compte et le rend visible dans le système.
        user.est_approuve = True
        user.is_active = True
        user.statut_inscription = 'APPROUVE'
        user.save()

        # La traçabilité est essentielle ici : on garde une preuve de l'action.
        AuditService.log_action(
            request,
            'APPROBATION_INSCRIPTION',
            f"Approbation du compte de {user.get_full_name() or user.username} par {admin_user.username}",
        )
        return user

    @staticmethod
    def reject_account(user: Utilisateur, request: Any = None) -> Utilisateur:
        # Un rejet ne supprime pas l'utilisateur, mais il le bloque complètement.
        user.est_approuve = False
        user.is_active = False
        user.statut_inscription = 'REFUSE'
        user.save()
        AuditService.log_action(
            request,
            'REFUS_INSCRIPTION',
            f"Refus du compte de {user.get_full_name() or user.username}",
        )
        return user

    @staticmethod
    def suspend_account(user: Utilisateur, request: Any = None) -> Utilisateur:
        if user.is_superuser or user.role == 'ADMIN_ARCHIVES':
            raise ValueError('Un administrateur des archives ne peut pas être suspendu ici.')
        user.est_approuve = False
        user.is_active = False
        user.statut_inscription = 'SUSPENDU'
        user.save(update_fields=['est_approuve', 'is_active', 'statut_inscription'])
        AuditService.log_action(
            request,
            'SUSPENSION_COMPTE',
            f"Suspension du compte de {user.get_full_name() or user.username}",
        )
        return user

    @staticmethod
    def reactivate_account(user: Utilisateur, request: Any = None) -> Utilisateur:
        if user.statut_inscription != 'SUSPENDU':
            raise ValueError('Seul un compte suspendu peut être réactivé.')
        user.est_approuve = True
        user.is_active = True
        user.statut_inscription = 'APPROUVE'
        user.save(update_fields=['est_approuve', 'is_active', 'statut_inscription'])
        AuditService.log_action(
            request,
            'REACTIVATION_COMPTE',
            f"Réactivation du compte de {user.get_full_name() or user.username}",
        )
        return user

    @staticmethod
    def send_status_notification(user: Utilisateur, status: str, request: Any = None) -> bool:
        email_messages = {
            'APPROUVE': (
                'Votre inscription OREPA-Archives a été acceptée',
                "Votre demande d'inscription a été acceptée. Votre compte est maintenant actif.",
            ),
            'REFUSE': (
                'Mise à jour de votre demande OREPA-Archives',
                "Votre demande d'inscription à OREPA-Archives n'a pas été acceptée.",
            ),
            'SUSPENDU': (
                'Votre compte OREPA-Archives est suspendu',
                "Votre compte OREPA-Archives a été suspendu. Vous ne pouvez plus vous connecter. Contactez l'administration des archives pour obtenir des précisions.",
            ),
        }
        if not user.email or status not in email_messages:
            return False

        subject, body = email_messages[status]
        if request is not None:
            body += f"\n\nConnexion : {request.build_absolute_uri(reverse('login'))}"
        try:
            sent = send_mail(
                subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False
            )
            return bool(sent) and settings.EMAIL_BACKEND != 'django.core.mail.backends.console.EmailBackend'
        except (SMTPException, OSError):
            logger.exception('Échec de l’envoi de la notification de statut du compte.')
            return False

    @staticmethod
    def send_account_email(user: Utilisateur, subject: str, body: str) -> bool:
        if not user.email:
            return False
        try:
            sent = send_mail(
                subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False
            )
            return bool(sent) and settings.EMAIL_BACKEND != 'django.core.mail.backends.console.EmailBackend'
        except (SMTPException, OSError):
            logger.exception('Échec de l’envoi d’un courriel au titulaire du compte.')
            return False

    @staticmethod
    def notify_archive_admins(subject: str, body: str) -> bool:
        recipients = set(filter(None, [getattr(settings, 'OREPA_ADMIN_EMAIL', '')]))
        recipients.update(
            Utilisateur.objects.filter(role='ADMIN_ARCHIVES', is_active=True)
            .exclude(email='').values_list('email', flat=True)
        )
        if not recipients:
            return False
        try:
            sent = send_mail(
                subject, body, settings.DEFAULT_FROM_EMAIL, sorted(recipients), fail_silently=False
            )
            return bool(sent) and settings.EMAIL_BACKEND != 'django.core.mail.backends.console.EmailBackend'
        except (SMTPException, OSError):
            logger.exception('Échec de l’envoi d’une notification aux administrateurs.')
            return False

    @staticmethod
    def delete_account(user: Utilisateur, request: Any = None) -> None:
        # La suppression physique est une action administrative sensible : elle doit
        # être enregistrée dans le journal d'audit avant la destruction.
        AuditService.log_action(
            request,
            'SUPPRESSION_UTILISATEUR',
            f"Suppression définitive du compte {user.get_full_name() or user.username}",
        )
        if getattr(user, 'est_compte_test', False):
            from core.models import JournalAudit

            for document in user.documents_crees.all():
                if document.fichier:
                    document.fichier.delete(save=False)
                document.delete()
            JournalAudit.objects.filter(utilisateur=user).delete()
        user.delete()

    @staticmethod
    def prepare_login_session(request, user) -> None:
        # On évite toute tentative de connexion avec un objet utilisateur vide.
        if isinstance(user, AnonymousUser):
            return
        auth_login(request, user)
