"""Tests de sécurité et de validation de base pour le projet.

Ces tests vérifient que les paramètres locaux de sécurité sont cohérents, que les
fichiers uploadés sont contrôlés et que les contenus HTML sont nettoyés avant stockage.
"""
from io import StringIO
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import CommandError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from accounts.models import Bureau, Utilisateur
from archives.models import DocumentArchive, Notification
from core.validators import sanitize_html_content, validate_uploaded_file
from core.views import format_storage_human, get_document_storage_usage, get_disk_storage_usage, get_available_storage_for_media
from django.urls import reverse
from PIL import Image


class StorageMetricsTests(TestCase):
    def test_format_storage_human_formats_bytes_readably(self):
        self.assertEqual(format_storage_human(1024), '1.0 Ko')
        self.assertEqual(format_storage_human(2 * 1024 * 1024), '2.0 Mo')

    def test_document_storage_usage_reports_real_application_usage(self):
        bureau = Bureau.objects.create(code='SIZE', nom='Bureau taille')
        user = Utilisateur.objects.create_user(username='size_user', bureau=bureau)
        document = DocumentArchive.objects.create(
            titre='Taille mise en cache', auteur=user, bureau_emetteur=bureau,
            contenu_texte='abc',
        )
        usage = get_document_storage_usage()
        self.assertIn('total', usage)
        self.assertIn('used', usage)
        self.assertEqual(usage['total'], usage['used'])
        self.assertEqual(document.taille_octets, 3)

    def test_disk_storage_usage_reports_real_free_disk_capacity(self):
        usage = get_disk_storage_usage()
        self.assertIn('total', usage)
        self.assertIn('used', usage)
        self.assertIn('free', usage)
        self.assertGreater(usage['total'], usage['used'])
        self.assertGreaterEqual(get_available_storage_for_media(), 0)


class SecuritySettingsTests(SimpleTestCase):
    def test_local_development_security_settings(self):
        self.assertFalse(settings.DEBUG)  # Django test runner sets DEBUG=False
        self.assertGreaterEqual(len(settings.SECRET_KEY), 50)
        self.assertFalse(settings.SECURE_SSL_REDIRECT)
        self.assertFalse(settings.SESSION_COOKIE_SECURE)
        self.assertFalse(settings.CSRF_COOKIE_SECURE)
        self.assertEqual(settings.X_FRAME_OPTIONS, 'DENY')
        self.assertEqual(settings.SESSION_COOKIE_AGE, 4 * 60 * 60)
        self.assertTrue(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE)


class InterfaceThemeTests(TestCase):
    def setUp(self):
        self.bureau = Bureau.objects.create(code='UI', nom='Bureau Interface')
        self.user = Utilisateur.objects.create_user(
            username='ui_user', email='ui@example.com', password='StrongPass123!',
            bureau=self.bureau, est_approuve=True, is_active=True,
            statut_inscription='APPROUVE', email_verifie=True,
        )
        self.client.force_login(self.user)

    def test_signature_card_has_dark_mode_classes(self):
        response = self.client.get(reverse('verser'))
        self.assertContains(response, 'dark:border-slate-600')
        self.assertContains(response, 'dark:bg-slate-900')

    def test_pending_signature_card_uses_black_text_in_dark_mode(self):
        response = self.client.get(reverse('mon_bureau'))
        self.assertContains(response, 'dark:bg-sky-100')
        self.assertContains(response, 'text-slate-900')

    def test_cookie_card_is_fixed_at_bottom_above_footer(self):
        response = self.client.get(reverse('dashboard'))
        self.assertContains(response, 'cookieSettingsFixed')
        self.assertContains(response, 'bottom-16')
        self.assertContains(response, 'z-[200]')

    def test_font_buttons_are_synchronized_by_javascript(self):
        response = self.client.get(reverse('bureau_admin'))
        self.assertContains(response, 'updateFontSizeButtons')
        self.assertContains(response, 'btnFontSmall')

    def test_interface_uses_water_blue_and_has_no_tailwind_runtime_config(self):
        verser_response = self.client.get(reverse('verser'))

        self.assertEqual(verser_response.status_code, 200)
        self.assertContains(verser_response, '#38bdf8')
        self.assertNotContains(verser_response, 'tailwind.config')
        self.assertNotContains(verser_response, 'cdn.tailwindcss.com')


class PublicShellTests(TestCase):
    def test_legal_pages_do_not_render_internal_navigation(self):
        response = self.client.get(reverse('privacy'), HTTP_HOST='localhost')

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="orepaSidebar"')
        self.assertNotContains(response, 'href="/archives/"')


class DashboardDocumentVisibilityTests(TestCase):
    def setUp(self):
        self.bureau = Bureau.objects.create(code='DASH', nom='Bureau Dashboard')
        self.user = Utilisateur.objects.create_user(
            username='dashboard_user',
            email='dashboard@example.com',
            password='StrongPass123!',
            bureau=self.bureau,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        self.client.force_login(self.user)

    def test_dashboard_excludes_private_and_hidden_same_bureau_documents(self):
        DocumentArchive.objects.create(
            titre='Archive accessible',
            auteur=self.user,
            bureau_emetteur=self.bureau,
        )
        DocumentArchive.objects.create(
            titre='Brouillon privé',
            auteur=self.user,
            bureau_emetteur=self.bureau,
            est_prive_bureau=True,
        )
        colleague = Utilisateur.objects.create_user(
            username='dashboard_colleague',
            email='colleague@example.com',
            password='StrongPass123!',
            bureau=self.bureau,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        DocumentArchive.objects.create(
            titre='Archive confidentielle',
            auteur=colleague,
            bureau_emetteur=self.bureau,
            masquer_pour_meme_bureau=True,
        )

        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_documents'], 1)
        self.assertEqual(
            [document.titre for document in response.context['documents_recents']],
            ['Archive accessible'],
        )

    def test_dashboard_hides_documents_before_visibility_deadline(self):
        source_bureau = Bureau.objects.create(code='SRC', nom='Bureau source')
        document = DocumentArchive.objects.create(
            titre='Archive pas encore visible',
            auteur=self.user,
            bureau_emetteur=source_bureau,
            delai_visibilite='7JOURS',
        )
        document.bureaux_autorises.add(self.bureau)

        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Archive pas encore visible')


class NotificationScopeTests(TestCase):
    def setUp(self):
        self.bureau_a = Bureau.objects.create(code='NOTIF_A', nom='Bureau A')
        self.bureau_b = Bureau.objects.create(code='NOTIF_B', nom='Bureau B')
        self.user_a = Utilisateur.objects.create_user(
            username='notification_user_a',
            email='notification-a@example.com',
            password='StrongPass123!',
            bureau=self.bureau_a,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        self.foreign_notification = Notification.objects.create(
            destinataire_bureau=self.bureau_b,
            message='Notification confidentielle du bureau B',
        )

    def test_user_cannot_modify_another_bureaus_notification(self):
        self.client.force_login(self.user_a)

        response = self.client.post(reverse('notifications'), {
            'action': 'supprimer',
            'notification_id': self.foreign_notification.id,
        })

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Notification.objects.filter(id=self.foreign_notification.id).exists())

    def test_unassigned_user_cannot_read_or_delete_all_notifications(self):
        unassigned_user = Utilisateur.objects.create_user(
            username='unassigned_user',
            email='unassigned@example.com',
            password='StrongPass123!',
            bureau=None,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        self.client.force_login(unassigned_user)

        response = self.client.get(reverse('notifications'))
        self.assertEqual(response.context['notifications_list'].count(), 0)
        self.assertEqual(response.context['recent_notifications'], [])
        self.assertEqual(response.context['unread_notifications_count'], 0)

        response = self.client.post(reverse('notifications'), {'action': 'supprimer_toutes'})

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Notification.objects.filter(id=self.foreign_notification.id).exists())


class MaintenanceCommandTests(SimpleTestCase):
    def test_security_check_reports_any_issues(self):
        out = StringIO()
        call_command('security_check', stdout=out)
        output = out.getvalue().lower()
        self.assertIn('security', output)
        self.assertTrue('ok' in output or 'warning' in output or 'error' in output)

    def test_daily_maintenance_accepts_dry_run(self):
        out = StringIO()
        call_command('daily_maintenance', dry_run=True, stdout=out)
        output = out.getvalue().lower()
        self.assertIn('dry-run', output)
        self.assertIn('migrate', output)
        self.assertIn('backup', output)

    def test_security_check_strict_mode_fails_when_local_hardening_is_disabled(self):
        with self.assertRaises(CommandError):
            call_command('security_check', strict=True)


class UploadAndPermissionTests(TestCase):
    def setUp(self):
        self.bureau_a = Bureau.objects.create(code='A', nom='Bureau A')
        self.bureau_b = Bureau.objects.create(code='B', nom='Bureau B')
        self.user = Utilisateur.objects.create_user(
            username='agentA',
            email='agentA@example.com',
            password='StrongPass123!',
            bureau=self.bureau_a,
            est_approuve=True,
            is_active=True,
        )
        self.other_user = Utilisateur.objects.create_user(
            username='agentB',
            email='agentB@example.com',
            password='StrongPass123!',
            bureau=self.bureau_b,
            est_approuve=True,
            is_active=True,
        )
        self.doc = DocumentArchive.objects.create(
            titre='Document de test',
            auteur=self.user,
            bureau_emetteur=self.bureau_a,
            est_prive_bureau=False,
        )

    def test_upload_validator_rejects_dangerous_extension(self):
        with self.assertRaises(ValidationError):
            validate_uploaded_file(SimpleUploadedFile('payload.exe', b'MZ', content_type='application/x-msdownload'))

    def test_upload_validator_rejects_mismatched_content_type_for_pdf(self):
        with self.assertRaises(ValidationError):
            validate_uploaded_file(SimpleUploadedFile('invoice.pdf', b'NOT_A_PDF fake content', content_type='text/plain'))

    def test_upload_validator_accepts_valid_pdf_signature(self):
        valid_pdf = SimpleUploadedFile('invoice.pdf', b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF', content_type='application/pdf')
        validate_uploaded_file(valid_pdf)

    def test_upload_validator_rejects_images_over_twenty_megapixels(self):
        image_buffer = BytesIO()
        Image.new('RGB', (5000, 5000), 'white').save(image_buffer, format='PNG')
        upload = SimpleUploadedFile('oversized.png', image_buffer.getvalue(), content_type='image/png')

        with self.assertRaises(ValidationError):
            validate_uploaded_file(upload)

    def test_document_access_policy_allows_same_bureau_member(self):
        self.assertTrue(self.doc.can_be_accessed_by(self.user))

    def test_document_access_policy_denies_unrelated_user(self):
        self.assertFalse(self.doc.can_be_accessed_by(self.other_user))

    def test_html_sanitizer_removes_scripts_and_event_attributes(self):
        raw_html = (
            '<p onclick="alert(1)">Bonjour</p><script>alert(1)</script>'
            '<img src="javascript:alert(1)" onerror="alert(1)">'
            '<a href="java\nscript:alert(1)">Lien dangereux</a>'
            '<a href="data:text/html,alert(1)">Lien data</a>'
            '<a href="https://example.com">Lien sûr</a>'
        )
        cleaned = sanitize_html_content(raw_html)

        self.assertNotIn('<script', cleaned.lower())
        self.assertNotIn('onclick=', cleaned.lower())
        self.assertNotIn('onerror=', cleaned.lower())
        self.assertNotIn('javascript:', cleaned.lower())
        self.assertNotIn('data:text/html', cleaned.lower())
        self.assertIn('href="https://example.com"', cleaned.lower())

    def test_document_save_sanitizes_html_content(self):
        raw_html = '<p onclick="alert(1)">Salut</p><script>alert(1)</script>'
        doc = DocumentArchive.objects.create(
            titre='Doc XSS',
            auteur=self.user,
            bureau_emetteur=self.bureau_a,
            contenu_texte=raw_html,
            est_prive_bureau=False,
        )

        self.assertNotIn('<script', doc.contenu_texte.lower())
        self.assertNotIn('onclick=', doc.contenu_texte.lower())

    def test_scans_reject_more_than_thirty_pages(self):
        from archives.pdf_utils import generate_multipage_pdf_from_images

        with self.assertRaises(ValidationError):
            generate_multipage_pdf_from_images(['data:image/png;base64,AA=='] * 31)

    def test_stored_jpeg_does_not_keep_exif_metadata(self):
        from PIL import Image as PILImage
        from PIL.ExifTags import Base as ExifBase

        image_buffer = BytesIO()
        image = PILImage.new('RGB', (16, 16), 'white')
        exif = image.getexif()
        exif[ExifBase.Make] = 'OREPA test camera'
        image.save(image_buffer, format='JPEG', exif=exif)
        upload = SimpleUploadedFile('photo.jpg', image_buffer.getvalue(), content_type='image/jpeg')

        document = DocumentArchive.objects.create(
            titre='Image sans EXIF',
            auteur=self.user,
            bureau_emetteur=self.bureau_a,
            fichier=upload,
        )
        with document.fichier.open('rb') as stored_image:
            stored = PILImage.open(stored_image)
            self.assertFalse(stored.getexif())
