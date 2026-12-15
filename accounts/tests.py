"""Tests des règles d'accès utilisateur et des autorisations métier.

Ces vérifications garantissent qu'un compte non approuvé, refusé ou inactif ne peut
pas entrer dans le système, tandis qu'un administrateur conserve bien ses droits.
"""
import os
from io import BytesIO, StringIO
from unittest.mock import patch

from PIL import Image

from django.core.management import call_command, CommandError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.core import mail
from django.urls import reverse
from django.core.cache import cache

from accounts.models import Bureau, Utilisateur
from accounts.policies import UserAccessPolicy


class SignatureProcessingTests(TestCase):
    def test_oversized_signature_dimensions_are_rejected_before_pixel_processing(self):
        from accounts.utils import process_signature_image

        image_buffer = BytesIO()
        Image.new('RGB', (4000, 3000), 'white').save(image_buffer, format='PNG')
        upload = SimpleUploadedFile('signature.png', image_buffer.getvalue(), content_type='image/png')

        self.assertIsNone(process_signature_image(upload))

    def test_small_signature_is_returned_as_png(self):
        from accounts.utils import process_signature_image

        image_buffer = BytesIO()
        Image.new('RGB', (80, 40), 'black').save(image_buffer, format='PNG')
        upload = SimpleUploadedFile('signature.png', image_buffer.getvalue(), content_type='image/png')

        result = process_signature_image(upload)

        self.assertIsNotNone(result)
        self.assertEqual(Image.open(result).format, 'PNG')


class SeedBureauxCommandTests(TestCase):
    def test_command_populates_registration_choices_and_is_idempotent(self):
        from accounts.forms import RegistrationForm

        self.assertEqual(Bureau.objects.count(), 0)

        call_command('seed_bureaux', stdout=StringIO())
        self.assertEqual(Bureau.objects.count(), 20)
        self.assertTrue(Bureau.objects.filter(code='DIR_REG').exists())

        form = RegistrationForm()
        bureau_choices = [value for value, _ in form.fields['bureau'].choices if value]
        self.assertEqual(len(bureau_choices), 20)

        call_command('seed_bureaux', stdout=StringIO())
        self.assertEqual(Bureau.objects.count(), 20)


class UserAccessPolicyTests(TestCase):
    def setUp(self):
        self.bureau = Bureau.objects.create(code='B1', nom='Bureau 1')

    def test_admin_user_can_access_admin_archive(self):
        admin = Utilisateur.objects.create_user(
            username='admin1',
            email='admin1@example.com',
            password='secret123',
            role='ADMIN_ARCHIVES',
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
            email_verifie=True,
        )
        self.assertTrue(UserAccessPolicy.can_access_admin_archive(admin))

    def test_pending_user_cannot_login(self):
        user = Utilisateur.objects.create_user(
            username='agent1',
            email='agent1@example.com',
            password='secret123',
            bureau=self.bureau,
            role='AGENT',
            est_approuve=False,
            is_active=False,
            statut_inscription='EN_ATTENTE',
        )
        self.assertFalse(UserAccessPolicy.can_login(user))

    def test_rejected_user_cannot_login(self):
        user = Utilisateur.objects.create_user(
            username='agent2',
            email='agent2@example.com',
            password='secret123',
            bureau=self.bureau,
            role='AGENT',
            est_approuve=False,
            is_active=False,
            statut_inscription='REFUSE',
        )
        self.assertFalse(UserAccessPolicy.can_login(user))


class CoordonnateurRegistrationTests(TestCase):
    def setUp(self):
        self.bureau_supervision = Bureau.objects.create(code='CELL_SUPERV', nom='Cellule de Supervision')
        self.autre_bureau = Bureau.objects.create(code='DIR_GEN', nom='Direction Générale')

    def test_coordonnateur_registration_allowed_for_cell_superv(self):
        from accounts.forms import RegistrationForm
        form_data = {
            'last_name': 'Jean',
            'first_name': 'Pierre',
            'email': 'coord@example.com',
            'fonction': 'Coordonnateur',
            'bureau': self.bureau_supervision.id,
            'date_affectation': '2023-01-15',
            'code_acces': 'Pass1234!',
            'est_coordonnateur': True,
        }
        form = RegistrationForm(data=form_data)
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertTrue(user.est_coordonnateur)
        self.assertTrue(user.is_coordonnateur_supervision)

    def test_coordonnateur_registration_rejected_for_other_bureau(self):
        from accounts.forms import RegistrationForm
        form_data = {
            'last_name': 'Paul',
            'first_name': 'Jacques',
            'email': 'autre@example.com',
            'fonction': 'Chef',
            'bureau': self.autre_bureau.id,
            'date_affectation': '2023-01-15',
            'code_acces': 'Pass1234!',
            'est_coordonnateur': True,
        }
        form = RegistrationForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('est_coordonnateur', form.errors)

    def test_cannot_have_two_coordonnateurs_for_cell_superv(self):
        # Créer un premier coordonnateur
        Utilisateur.objects.create_user(
            username='coord1@example.com',
            email='coord1@example.com',
            password='secret123',
            bureau=self.bureau_supervision,
            est_coordonnateur=True,
            statut_inscription='APPROUVE',
            est_approuve=True,
            is_active=True,
        )

        from accounts.forms import RegistrationForm
        form_data = {
            'last_name': 'Deuxieme',
            'first_name': 'Coordonnateur',
            'email': 'coord2@example.com',
            'fonction': 'Coordonnateur adjoint',
            'bureau': self.bureau_supervision.id,
            'date_affectation': '2023-01-15',
            'code_acces': 'Pass1234!',
            'est_coordonnateur': True,
        }
        form = RegistrationForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('est_coordonnateur', form.errors)
        self.assertIn("Il ne peut pas y avoir 2 coordonnateurs", str(form.errors['est_coordonnateur']))

    def test_admin_can_delete_user_and_user_cannot_login(self):
        from accounts.services import AccountRegistrationService
        user = Utilisateur.objects.create_user(
            username='agent_del@example.com',
            email='agent_del@example.com',
            password='secret123',
            bureau=self.autre_bureau,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
            email_verifie=True,
        )
        self.assertTrue(Utilisateur.objects.filter(id=user.id).exists())
        AccountRegistrationService.delete_account(user)
        self.assertFalse(Utilisateur.objects.filter(email='agent_del@example.com').exists())
        # Tenter de s'authentifier
        auth_res = AccountRegistrationService.authenticate_user('agent_del@example.com', 'secret123')
        self.assertIsNone(auth_res)


class AccountSecurityViewTests(TestCase):
    def setUp(self):
        cache.clear()
        self.bureau = Bureau.objects.create(code='SEC', nom='Bureau Sécurité')
        self.user = Utilisateur.objects.create_user(
            username='security_user',
            email='security@example.com',
            password='OriginalPass123!',
            bureau=self.bureau,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
            email_verifie=True,
        )
        self.client.force_login(self.user)

    def test_logout_requires_post(self):
        response = self.client.get(reverse('logout'))
        self.assertEqual(response.status_code, 405)

        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_is_throttled_after_repeated_failures(self):
        self.client.logout()
        for _ in range(5):
            response = self.client.post(reverse('login'), {
                'username_or_email': self.user.username,
                'password': 'wrong-password',
            })
            self.assertEqual(response.status_code, 200)

        response = self.client.post(reverse('login'), {
            'username_or_email': self.user.username,
            'password': 'wrong-password',
        })
        self.assertEqual(response.status_code, 429)

    @override_settings(RECAPTCHA_ENABLED=False, RECAPTCHA_SITE_KEY='', RECAPTCHA_SECRET_KEY='')
    def test_login_shows_local_human_challenge_after_three_failed_passwords(self):
        self.client.logout()
        for _ in range(3):
            self.client.post(reverse('login'), {
                'username_or_email': self.user.username,
                'password': 'wrong-password',
            })

        response = self.client.post(reverse('login'), {
            'username_or_email': self.user.username,
            'password': 'wrong-password',
        })
        self.assertContains(response, 'Je ne suis pas un robot')

        response = self.client.post(reverse('login'), {
            'username_or_email': self.user.username,
            'password': 'OriginalPass123!',
            'g-recaptcha-response': 'local-human-confirmation',
        })
        self.assertRedirects(response, reverse('dashboard'))

    @override_settings(RECAPTCHA_ENABLED=True, RECAPTCHA_SITE_KEY='test-site-key')
    @patch('accounts.views.verify_recaptcha', side_effect=[False, True])
    def test_login_requires_recaptcha_after_three_failed_passwords(self, _verify_recaptcha):
        self.client.logout()
        for _ in range(3):
            self.client.post(reverse('login'), {
                'username_or_email': self.user.username,
                'password': 'wrong-password',
            })

        response = self.client.post(reverse('login'), {
            'username_or_email': self.user.username,
            'password': 'OriginalPass123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'test-site-key')

        response = self.client.post(reverse('login'), {
            'username_or_email': self.user.username,
            'password': 'OriginalPass123!',
            'g-recaptcha-response': 'valid-test-response',
        })
        self.assertRedirects(response, reverse('dashboard'))

    def test_password_change_requires_current_and_validated_passwords(self):
        response = self.client.post(reverse('bureau_admin'), {
            'action': 'change_password',
            'old_password': 'wrong-password',
            'new_password1': 'short',
            'new_password2': 'short',
        })

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('OriginalPass123!'))
        self.assertContains(response, 'ancien mot de passe')

        response = self.client.post(reverse('bureau_admin'), {
            'action': 'change_password',
            'old_password': 'OriginalPass123!',
            'new_password1': 'NewStrong#Phrase2026',
            'new_password2': 'NewStrong#Phrase2026',
        })

        self.assertRedirects(response, reverse('login'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewStrong#Phrase2026'))

    def test_unassigned_user_does_not_see_all_bureau_members(self):
        unassigned_user = Utilisateur.objects.create_user(
            username='unassigned_security_user',
            email='unassigned-security@example.com',
            password='OriginalPass123!',
            bureau=None,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        self.client.force_login(unassigned_user)

        response = self.client.get(reverse('bureau_admin'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['membres'].count(), 0)


class RegistrationPasswordGuidanceTests(TestCase):
    def test_password_requirements_use_the_requested_system_style(self):
        response = self.client.get(reverse('register'))

        self.assertContains(response, 'Votre mot de passe doit contenir au minimum 8 caractères.')
        self.assertContains(response, 'Votre mot de passe ne peut pas être entièrement numérique.')
        self.assertContains(
            response,
            'font-sans text-[10px] italic leading-relaxed text-red-600',
        )

    @override_settings(RECAPTCHA_ENABLED=True, RECAPTCHA_SITE_KEY='registration-site-key')
    @patch('accounts.views.verify_recaptcha', return_value=False)
    def test_registration_requires_server_verified_recaptcha(self, _verify_recaptcha):
        bureau = Bureau.objects.create(code='CAPTCHA', nom='Bureau CAPTCHA')
        response = self.client.post(reverse('register'), {
            'last_name': 'Test',
            'first_name': 'Agent',
            'email': 'captcha-agent@example.com',
            'fonction': 'Agent',
            'bureau': bureau.pk,
            'date_affectation': '2020-01-01',
            'code_acces': 'StrongPassPhrase#2026',
            'signature_user_b64': '',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'registration-site-key')
        self.assertFalse(Utilisateur.objects.filter(email='captcha-agent@example.com').exists())


class AccountEmailWorkflowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.bureau = Bureau.objects.create(code='MAIL', nom='Bureau courrier')

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', OREPA_ADMIN_EMAIL='archives@example.com')
    def test_registration_requires_email_confirmation_before_admin_visibility(self):
        user = Utilisateur.objects.create_user(
            username='pending@example.com', email='pending@example.com',
            password='PassPhrase123!Secure', bureau=self.bureau, is_active=False,
            est_approuve=False, statut_inscription='EN_ATTENTE', email_verifie=False,
        )
        admin = Utilisateur.objects.create_user(
            username='archive_admin', email='admin@example.com', password='AdminPass123!',
            role='ADMIN_ARCHIVES', is_active=True, est_approuve=True,
            statut_inscription='APPROUVE', email_verifie=True,
        )
        from accounts.tokens import account_email_token
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        url = reverse('confirm_registration', args=[uid, account_email_token.make_token(user)])
        self.client.force_login(admin)
        admin_list = self.client.get(reverse('admin_inscriptions'))
        self.assertNotContains(admin_list, 'pending@example.com')
        response = self.client.get(url)
        self.assertContains(response, 'Confirmer votre adresse courriel')
        user.refresh_from_db()
        self.assertFalse(user.email_verifie)
        self.assertFalse(UserAccessPolicy.can_login(user))

        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('login'))
        user.refresh_from_db()
        self.assertTrue(user.email_verifie)
        self.assertFalse(user.est_approuve)
        self.assertFalse(user.is_active)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/archives-admin/inscriptions/', mail.outbox[0].body)
        admin_list = self.client.get(reverse('admin_inscriptions'))
        self.assertContains(admin_list, 'pending@example.com')

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    @patch('accounts.forms.verify_recaptcha', return_value=True)
    def test_recovery_link_changes_password_and_notifies_admin(self, _verify_recaptcha):
        user = Utilisateur.objects.create_user(
            username='recovery_user', email='recovery@example.com',
            password='OriginalPass123!', bureau=self.bureau, est_approuve=True,
            is_active=True, statut_inscription='APPROUVE', email_verifie=True,
        )
        with override_settings(OREPA_ADMIN_EMAIL='archives@example.com'):
            response = self.client.post(reverse('account_recovery_request'), {
                'email': user.email,
                'g-recaptcha-response': 'valid-test-token',
            })
            self.assertRedirects(response, reverse('account_recovery_request'))
            self.assertEqual(len(mail.outbox), 1)
            self.assertIn('/account/recovery/', mail.outbox[0].body)

            from accounts.tokens import account_email_token
            from django.utils.encoding import force_bytes
            from django.utils.http import urlsafe_base64_encode

            uid = urlsafe_base64_encode(force_bytes(user.pk))
            reset_url = reverse('account_recovery_confirm', args=[uid, account_email_token.make_token(user)])
            response = self.client.post(reset_url, {
                'new_password1': 'NewLongPassPhrase#2026',
                'new_password2': 'NewLongPassPhrase#2026',
            })

        self.assertRedirects(response, reverse('login'))
        user.refresh_from_db()
        self.assertTrue(user.check_password('NewLongPassPhrase#2026'))
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[1].to, ['archives@example.com'])

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        DEFAULT_FROM_EMAIL='OREPA-Archives <notifications@orepa-archives.cc.cd>',
        RECAPTCHA_ENABLED=False,
    )
    def test_pending_user_can_resend_confirmation_without_account_enumeration(self):
        user = Utilisateur.objects.create_user(
            username='resend@example.com',
            email='resend@example.com',
            password='PassPhrase123!Secure',
            bureau=self.bureau,
            is_active=False,
            est_approuve=False,
            statut_inscription='EN_ATTENTE',
            email_verifie=False,
        )

        response = self.client.post(
            reverse('resend_registration_confirmation'),
            {'email': user.email},
            follow=True,
        )

        self.assertContains(response, 'Si une demande en attente correspond à cette adresse')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].from_email,
            'OREPA-Archives <notifications@orepa-archives.cc.cd>',
        )
        self.assertEqual(mail.outbox[0].to, [user.email])
        self.assertIn('/register/confirm/', mail.outbox[0].body)

        response = self.client.post(
            reverse('resend_registration_confirmation'),
            {'email': 'unknown@example.com'},
            follow=True,
        )

        self.assertContains(response, 'Si une demande en attente correspond à cette adresse')
        self.assertEqual(len(mail.outbox), 1)

        verified_user = Utilisateur.objects.create_user(
            username='verified-resend@example.com',
            email='verified-resend@example.com',
            password='PassPhrase123!Secure',
            bureau=self.bureau,
            is_active=True,
            est_approuve=True,
            statut_inscription='APPROUVE',
            email_verifie=True,
        )
        response = self.client.post(
            reverse('resend_registration_confirmation'),
            {'email': verified_user.email},
            follow=True,
        )

        self.assertContains(response, 'Si une demande en attente correspond à cette adresse')
        self.assertEqual(len(mail.outbox), 1)
    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        RECAPTCHA_ENABLED=False,
    )
    def test_confirmation_resend_is_limited_per_email(self):
        user = Utilisateur.objects.create_user(
            username='limited-resend@example.com',
            email='limited-resend@example.com',
            password='PassPhrase123!Secure',
            bureau=self.bureau,
            is_active=False,
            est_approuve=False,
            statut_inscription='EN_ATTENTE',
            email_verifie=False,
        )

        for _ in range(4):
            self.client.post(
                reverse('resend_registration_confirmation'),
                {'email': user.email},
            )

        self.assertEqual(len(mail.outbox), 3)

    def test_remember_me_extends_session(self):
        user = Utilisateur.objects.create_user(
            username='remember_user', email='remember@example.com',
            password='RememberPass123!', is_active=True, est_approuve=True,
            statut_inscription='APPROUVE', email_verifie=True,
        )
        response = self.client.post(reverse('login'), {
            'username_or_email': user.username,
            'password': 'RememberPass123!',
            'remember_me': 'on',
        })
        self.assertRedirects(response, reverse('dashboard'))
        self.assertEqual(self.client.session.get_expiry_age(), 60 * 60 * 24 * 14)


class EnsureAdminCommandTests(TestCase):
    def test_creates_admin_superuser_once_without_resetting_password(self):
        environment = {
            'OREPA_ADMIN_USERNAME': 'admin.orepa',
            'OREPA_ADMIN_EMAIL': 'admin@orepa.example',
            'OREPA_ADMIN_PASSWORD': 'Jumbo-Cobalt-58!Orchid',
        }
        with patch.dict(os.environ, environment, clear=False):
            call_command('ensure_admin')

        admin = Utilisateur.objects.get(username='admin.orepa')
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_active)
        self.assertEqual(admin.role, 'ADMIN_ARCHIVES')
        self.assertTrue(admin.check_password(environment['OREPA_ADMIN_PASSWORD']))

        with patch.dict(
            os.environ,
            {
                'OREPA_ADMIN_USERNAME': 'admin.orepa',
                'OREPA_ADMIN_EMAIL': '',
                'OREPA_ADMIN_PASSWORD': '',
            },
            clear=False,
        ):
            call_command('ensure_admin')

        admin.refresh_from_db()
        self.assertTrue(admin.check_password(environment['OREPA_ADMIN_PASSWORD']))

    def test_bootstrapped_admin_can_log_in_through_the_application(self):
        environment = {
            'OREPA_ADMIN_USERNAME': 'admin.orepa',
            'OREPA_ADMIN_EMAIL': 'admin@orepa.example',
            'OREPA_ADMIN_PASSWORD': 'Jumbo-Cobalt-58!Orchid',
        }
        with patch.dict(os.environ, environment, clear=False):
            call_command('ensure_admin')

        response = self.client.post(
            reverse('login'),
            {
                'username_or_email': environment['OREPA_ADMIN_USERNAME'],
                'password': environment['OREPA_ADMIN_PASSWORD'],
            },
        )

        self.assertRedirects(response, reverse('dashboard'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_does_not_promote_an_existing_regular_account(self):
        Utilisateur.objects.create_user(
            username='admin.orepa',
            email='existing@orepa.example',
            password='Original-Password-58!Orchid',
        )

        with patch.dict(os.environ, {'OREPA_ADMIN_USERNAME': 'admin.orepa'}, clear=False):
            with self.assertRaisesMessage(CommandError, 'is not an active superuser'):
                call_command('ensure_admin')
