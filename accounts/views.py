"""Vues de gestion de l'authentification et des comptes utilisateurs.

Ce module reçoit les formulaires de demande d'inscription, de connexion et de changement
de mot de passe. Il encapsule la logique métier en appelant les services et les politiques
qui déterminent si un utilisateur est autorisé à accéder aux écrans et aux fonctions du système.
"""
import base64
import hashlib
import logging
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.urls import reverse
from django.core.cache import cache
from django.db import models, transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect
from .models import Utilisateur, Bureau, PermissionBureau
from .forms import (
    AccountRecoveryRequestForm,
    AccountRecoverySetPasswordForm,
    RegistrationForm,
    CustomLoginForm,
)
from .utils import generate_registration_pdf, process_signature_image
from .policies import UserAccessPolicy
from .services import AccountRegistrationService
from .tokens import account_email_token
from .client_ip import get_client_ip
from .captcha import verify_recaptcha
from core.models import enregistrer_audit
from core.policies import SecurityPolicy

logger = logging.getLogger(__name__)

RESEND_CONFIRMATION_IP_LIMIT = 30
RESEND_CONFIRMATION_EMAIL_LIMIT = 3
RESEND_CONFIRMATION_RATE_WINDOW = 3600
RESEND_CONFIRMATION_RESPONSE = (
    "Si une demande en attente correspond à cette adresse, "
    "un nouveau courriel de confirmation sera envoyé."
)


def register_view(request):
    """
    Vue de création de compte / inscription (/register/).

    Le demandeur saisi ses informations, signe électroniquement sa demande et l'envoie au
    super-admin pour validation. Cette étape permet de séparer la création d'un profil de
    son activation effective, ce qui protège le système contre les faux comptes.
    """
    if request.method == 'POST':
        # A hidden field catches the simplest automated submissions. Keep the
        # response indistinguishable from a successful request.
        if request.POST.get('website', '').strip():
            messages.success(request, "Votre demande a été soumise. Vous serez contacté après vérification.")
            return redirect('login')
        from django.core.cache import cache
        ip = get_client_ip(request)
        key = f'orepa:register:{ip}'
        attempts = cache.get(key, 0)
        if attempts >= 5:
            return render(request, 'accounts/register.html', {'form': RegistrationForm(), 'page_title': 'Inscription'}, status=429)
        cache.set(key, attempts + 1, timeout=3600)
        form = RegistrationForm(request.POST)
        if settings.RECAPTCHA_ENABLED and not verify_recaptcha(
            request.POST.get('g-recaptcha-response', ''), ip
        ):
            form.add_error(None, "Veuillez confirmer le reCAPTCHA avant de soumettre votre demande.")
        if form.is_valid():
            user = form.save(commit=False)

            code_raw = form.cleaned_data.get('code_acces')
            user.set_password(code_raw)
            user.code_acces_raw = ''

            user.is_active = False
            user.est_approuve = False
            user.statut_inscription = 'EN_ATTENTE'
            user.email_verifie = False

            sig_canvas_b64 = request.POST.get('signature_user_b64')
            sig_upload_file = request.FILES.get('signature_user_file')

            processed_sig_b64 = None

            if sig_upload_file:
                processed_buf = process_signature_image(sig_upload_file, bg_white=True)
                if processed_buf:
                    raw_b64 = base64.b64encode(processed_buf.getvalue()).decode('utf-8')
                    processed_sig_b64 = f"data:image/png;base64,{raw_b64}"
            elif sig_canvas_b64:
                processed_buf = process_signature_image(sig_canvas_b64, bg_white=True)
                if processed_buf:
                    raw_b64 = base64.b64encode(processed_buf.getvalue()).decode('utf-8')
                    processed_sig_b64 = f"data:image/png;base64,{raw_b64}"

            if (sig_upload_file or sig_canvas_b64) and not processed_sig_b64:
                messages.error(request, "La signature est invalide ou dépasse les limites autorisées. Utilisez une image de moins de 1 Mo et de 2 000 × 1 000 pixels maximum.")
                return render(request, 'accounts/register.html', {
                    'form': form,
                    'page_title': 'Inscription',
                })

            if processed_sig_b64:
                user.signature_user_b64 = processed_sig_b64

            try:
                with transaction.atomic():
                    user.save()
                    pdf_doc = generate_registration_pdf(user, include_code=False)
                    user.fiche_pdf.save(pdf_doc.name, pdf_doc, save=True)
            except Exception:
                if user.fiche_pdf and user.fiche_pdf.name:
                    user.fiche_pdf.storage.delete(user.fiche_pdf.name)
                messages.error(request, "La fiche de demande n'a pas pu être créée. Vérifiez vos informations et réessayez.")
                return render(request, 'accounts/register.html', {
                    'form': form,
                    'recaptcha_enabled': settings.RECAPTCHA_ENABLED,
                    'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY,
                    'page_title': 'Inscription',
                }, status=400)

            uid = urlsafe_base64_encode(force_bytes(user.pk))
            confirmation_url = request.build_absolute_uri(
                reverse('confirm_registration', args=[uid, account_email_token.make_token(user)])
            )
            email_sent = AccountRegistrationService.send_account_email(
                user,
                "Confirmez votre inscription à OREPA-Archives",
                f"Bonjour {user.get_full_name()},\n\n"
                "Votre demande d'inscription a été reçue. Confirmez votre adresse courriel "
                "en ouvrant ce lien, puis l'administration des archives pourra examiner "
                f"votre candidature :\n{confirmation_url}\n\n"
                "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.",
            )
            enregistrer_audit(request, 'INSCRIPTION_CREEE', f"Demande d'inscription créée pour {user.email}")
            if email_sent:
                messages.success(request, "Votre demande est enregistrée. Consultez votre courriel et confirmez votre adresse pour transmettre votre candidature à l'administration.")
            else:
                messages.error(request, "Votre demande est enregistrée, mais le courriel de confirmation n'a pas pu être envoyé. Contactez l'administration des archives.")
            return redirect('login')
        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire ci-dessous.")
    else:
        form = RegistrationForm()

    context = {
        'form': form,
        'recaptcha_enabled': settings.RECAPTCHA_ENABLED,
        'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY,
        'page_title': 'Inscription'
    }
    return render(request, 'accounts/register.html', context)


def login_view(request):
    """
    Vue de connexion (/login/).
    """
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = CustomLoginForm(request.POST)
        if form.is_valid():
            username_or_email = form.cleaned_data['username_or_email'].strip()
            password = form.cleaned_data['password']
            normalized_identity = username_or_email.lower()
            client_ip = get_client_ip(request)
            attempt_key = f'orepa:login:account:{normalized_identity}'
            ip_attempt_key = f'orepa:login:ip:{client_ip}'
            failed_attempts = cache.get(attempt_key, 0)
            ip_failed_attempts = cache.get(ip_attempt_key, 0)
            captcha_required = failed_attempts >= 3
            if failed_attempts >= 5 or ip_failed_attempts >= 50:
                messages.error(request, "Trop de tentatives. Réessayez dans 15 minutes.")
                return render(request, 'accounts/login.html', {
                    'form': form,
                    'captcha_required': captcha_required,
                    'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY,
                    'recaptcha_enabled': settings.RECAPTCHA_ENABLED,
                }, status=429)

            if captcha_required and not verify_recaptcha(
                request.POST.get('g-recaptcha-response', ''), client_ip
            ):
                cache.set(attempt_key, failed_attempts + 1, timeout=15 * 60)
                cache.set(ip_attempt_key, ip_failed_attempts + 1, timeout=15 * 60)
                messages.error(request, "Veuillez confirmer le reCAPTCHA pour continuer.")
                return render(request, 'accounts/login.html', {
                    'form': form,
                    'captcha_required': True,
                    'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY,
                    'recaptcha_enabled': settings.RECAPTCHA_ENABLED,
                })

            user = AccountRegistrationService.authenticate_user(username_or_email, password)

            if user is not None and UserAccessPolicy.can_login(user):
                cache.delete(attempt_key)
                AccountRegistrationService.prepare_login_session(request, user)
                request.session.set_expiry(60 * 60 * 24 * 14 if form.cleaned_data.get('remember_me') else 0)
                enregistrer_audit(request, 'CONNEXION', f"Connexion réussie de l'utilisateur {user.username}")
                messages.success(request, f"Bienvenue, {user.get_full_name() or user.username} !")

                next_url = SecurityPolicy.get_safe_redirect_url(request, default_url='dashboard')
                if user.est_compte_test:
                    return redirect('choisir_bureau_test')
                return redirect(next_url)

            cache.set(attempt_key, failed_attempts + 1, timeout=15 * 60)
            cache.set(ip_attempt_key, ip_failed_attempts + 1, timeout=15 * 60)
            messages.error(request, "Identifiant ou code d'accès incorrect, ou compte indisponible.")
            return render(request, 'accounts/login.html', {
                'form': form,
                'captcha_required': failed_attempts + 1 >= 3,
                'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY,
                'recaptcha_enabled': settings.RECAPTCHA_ENABLED,
            })
        else:
            messages.error(request, "Veuillez vérifier les informations saisies.")
    else:
        form = CustomLoginForm()

    return render(request, 'accounts/login.html', {
        'form': form,
        'recaptcha_enabled': settings.RECAPTCHA_ENABLED,
    })


@login_required
def choisir_bureau_test_view(request):
    if not request.user.est_compte_test:
        return redirect('dashboard')
    bureaux = Bureau.objects.all().order_by('nom')
    if request.method == 'POST':
        bureau = Bureau.objects.filter(pk=request.POST.get('bureau_id')).first()
        if bureau:
            request.user.bureau = bureau
            request.user.save(update_fields=['bureau'])
            return redirect('dashboard')
        messages.error(request, "Veuillez choisir un bureau valide.")
    return render(request, 'accounts/choisir_bureau_test.html', {
        'bureaux': bureaux,
        'bureau_actif': request.user.bureau,
        'page_title': 'Choisir le bureau de test',
    })


def confirm_registration_view(request, uidb64, token):
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = Utilisateur.objects.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, Utilisateur.DoesNotExist):
        user = None

    if not user or not account_email_token.check_token(user, token):
        return render(request, 'accounts/confirm_registration.html', {
            'valid_link': False,
            'page_title': 'Lien de confirmation invalide',
        })
    if user.email_verifie:
        messages.info(request, "Votre adresse courriel est déjà confirmée. Votre demande attend la validation de l'administration.")
        return redirect('login')
    if request.method == 'POST':
        user.email_verifie = True
        user.save(update_fields=['email_verifie'])
        enregistrer_audit(request, 'EMAIL_INSCRIPTION_CONFIRME', f"Adresse courriel confirmée pour {user.email}")
        admin_notified = AccountRegistrationService.notify_archive_admins(
            "Nouvelle candidature à examiner - OREPA-Archives",
            f"{user.get_full_name() or user.username} ({user.email}) a confirmé son adresse courriel. "
            f"La candidature est disponible dans l'administration : {request.build_absolute_uri(reverse('admin_inscriptions'))}",
        )
        messages.success(request, "Adresse confirmée. Votre candidature a été transmise à l'administration des archives pour validation.")
        if not admin_notified:
            messages.warning(request, "La candidature est visible dans l'administration, mais l'avis par courriel n'a pas pu être envoyé.")
        return redirect('login')
    return render(request, 'accounts/confirm_registration.html', {
        'valid_link': True,
        'page_title': 'Confirmer votre inscription',
    })


def resend_registration_confirmation_view(request):
    form = AccountRecoveryRequestForm(request.POST or None, request=request)
    if request.method == 'POST':
        ip_address = get_client_ip(request) or 'unknown'
        ip_key = f'orepa:resend-registration:ip:{ip_address}'
        ip_attempts = cache.get(ip_key, 0)
        if ip_attempts >= RESEND_CONFIRMATION_IP_LIMIT:
            messages.info(request, RESEND_CONFIRMATION_RESPONSE)
            return redirect('resend_registration_confirmation')
        cache.set(ip_key, ip_attempts + 1, timeout=RESEND_CONFIRMATION_RATE_WINDOW)

        if form.is_valid():
            email = form.cleaned_data['email']
            email_hash = hashlib.sha256(email.encode('utf-8')).hexdigest()
            email_key = f'orepa:resend-registration:email:{email_hash}'
            email_attempts = cache.get(email_key, 0)
            if email_attempts >= RESEND_CONFIRMATION_EMAIL_LIMIT:
                messages.info(request, RESEND_CONFIRMATION_RESPONSE)
                return redirect('resend_registration_confirmation')
            cache.set(email_key, email_attempts + 1, timeout=RESEND_CONFIRMATION_RATE_WINDOW)

            user = Utilisateur.objects.filter(
                email__iexact=email,
                email_verifie=False,
                is_active=False,
                est_approuve=False,
                statut_inscription='EN_ATTENTE',
            ).first()
            if user:
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                confirmation_url = request.build_absolute_uri(
                    reverse('confirm_registration', args=[uid, account_email_token.make_token(user)])
                )
                email_sent = AccountRegistrationService.send_account_email(
                    user,
                    "Confirmez votre inscription à OREPA-Archives",
                    f"Bonjour {user.get_full_name()},\n\n"
                    "Votre demande d'inscription est en attente de confirmation. Ouvrez ce lien "
                    f"pour confirmer votre adresse courriel :\n{confirmation_url}\n\n"
                    "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.",
                )
                if not email_sent:
                    logger.warning(
                        'Le courriel de confirmation n’a pas été renvoyé pour le compte id=%s.',
                        user.pk,
                    )

            messages.info(request, RESEND_CONFIRMATION_RESPONSE)
            return redirect('resend_registration_confirmation')

    return render(request, 'accounts/resend_confirmation.html', {
        'form': form,
        'recaptcha_enabled': settings.RECAPTCHA_ENABLED,
        'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY,
        'page_title': 'Renvoyer le courriel de confirmation',
    })


def account_recovery_request_view(request):
    form = AccountRecoveryRequestForm(request.POST or None, request=request)
    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email']
        user = Utilisateur.objects.filter(
            email__iexact=email,
            email_verifie=True,
            is_active=True,
            est_approuve=True,
            statut_inscription='APPROUVE',
        ).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            reset_url = request.build_absolute_uri(
                reverse('account_recovery_confirm', args=[uid, account_email_token.make_token(user)])
            )
            AccountRegistrationService.send_account_email(
                user,
                "Récupération de votre compte OREPA-Archives",
                "Une demande de récupération a été faite pour votre compte. Choisissez un nouveau "
                f"mot de passe à l'aide de ce lien temporaire :\n{reset_url}\n\n"
                "Le lien ne peut être utilisé qu'une fois. Si vous n'avez pas demandé cette récupération, ignorez ce message.",
            )
        messages.success(request, "Si cette adresse correspond à un compte actif, un lien de récupération vient d'être envoyé.")
        return redirect('account_recovery_request')
    return render(request, 'accounts/recovery_request.html', {
        'form': form,
        'recaptcha_site_key': settings.RECAPTCHA_SITE_KEY,
        'recaptcha_enabled': settings.RECAPTCHA_ENABLED,
        'page_title': 'Récupérer mon compte',
    })


def account_recovery_confirm_view(request, uidb64, token):
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = Utilisateur.objects.get(
            pk=user_id,
            email_verifie=True,
            is_active=True,
            est_approuve=True,
            statut_inscription='APPROUVE',
        )
    except (TypeError, ValueError, OverflowError, Utilisateur.DoesNotExist):
        user = None

    if not user or not account_email_token.check_token(user, token):
        return render(request, 'accounts/recovery_confirm.html', {
            'valid_link': False,
            'page_title': 'Lien de récupération invalide',
        })
    form = AccountRecoverySetPasswordForm(user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        enregistrer_audit(request, 'MODIFICATION_SECURITE', f"Mot de passe réinitialisé pour {user.username}")
        admin_notified = AccountRegistrationService.notify_archive_admins(
            "Mot de passe modifié - OREPA-Archives",
            f"Le mot de passe du compte {user.username} ({user.email}) vient d'être réinitialisé.",
        )
        messages.success(request, "Votre mot de passe a été modifié. Vous pouvez maintenant vous connecter.")
        if not admin_notified:
            messages.warning(request, "L'administration des archives n'a pas pu être notifiée par courriel.")
        return redirect('login')
    return render(request, 'accounts/recovery_confirm.html', {
        'form': form,
        'valid_link': True,
        'page_title': 'Choisir un nouveau mot de passe',
    })


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        enregistrer_audit(request, 'DECONNEXION', f"Déconnexion de {request.user.username}")
    logout(request)
    messages.info(request, "Vous avez été déconnecté avec succès.")
    return redirect('login')


@login_required
def bureau_admin_view(request):
    """
    Administration Locale du Bureau (/bureau/admin/).
    Affiche STRICTEMENT et UNIQUEMENT les membres qui appartiennent directement ou ont un accès attribué au bureau actif.
    """
    user_bureau = request.user.bureau
    password_form = PasswordChangeForm(request.user)

    if request.user.is_admin_archives and not user_bureau:
        membres = Utilisateur.objects.filter(
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE'
        ).distinct()
    elif user_bureau:
        membres = Utilisateur.objects.filter(
            bureau=user_bureau,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE'
        ).distinct()
    else:
        membres = Utilisateur.objects.none()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'change_password':
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                enregistrer_audit(request, 'MODIFICATION_SECURITE', f"Changement de code d'accès pour {request.user.username}")
                admin_notified = AccountRegistrationService.notify_archive_admins(
                    "Mot de passe modifié - OREPA-Archives",
                    f"Le mot de passe du compte {user.username} ({user.email}) vient d'être modifié depuis son espace sécurisé.",
                )
                messages.success(request, "Votre code d'accès a été mis à jour avec succès. Veuillez vous reconnecter.")
                if not admin_notified:
                    messages.warning(request, "L'administration des archives n'a pas pu être notifiée par courriel.")
                return redirect('login')
            messages.error(request, "Veuillez corriger les erreurs du formulaire de changement de mot de passe.")

    for field in password_form.fields.values():
        field.widget.attrs.update({
            'class': 'w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-royal-600 focus:bg-white dark:focus:bg-slate-800 dark:text-white',
        })
    password_form.fields['old_password'].widget.attrs['autocomplete'] = 'current-password'
    password_form.fields['new_password1'].widget.attrs['autocomplete'] = 'new-password'
    password_form.fields['new_password2'].widget.attrs['autocomplete'] = 'new-password'

    context = {
        'page_title': 'Administration du Bureau',
        'user_bureau': user_bureau,
        'membres': membres,
        'password_form': password_form,
    }
    return render(request, 'accounts/bureau_admin.html', context)
