"""Tests du comportement documentaire et de publication des archives.

Ils valident le contrôle d'accès aux documents privés et le flux de publication vers
les bureaux destinataires, avec création de notifications associées.
"""
import base64
import io
import json
import re
import tempfile

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import Bureau, Utilisateur
from archives.models import DocumentArchive, Notification
from archives.policies import DocumentAccessPolicy
from archives.pdf_utils import generate_multipage_pdf_from_images, generate_vector_pdf_from_model
from archives.services import DocumentPublishingService


class DocumentAccessPolicyTests(TestCase):
    def setUp(self):
        self.source_bureau = Bureau.objects.create(code='B1', nom='Bureau 1')
        self.target_bureau = Bureau.objects.create(code='B2', nom='Bureau 2')
        self.user = Utilisateur.objects.create_user(
            username='agent_b2',
            email='agent.b2@example.com',
            password='secret123',
            bureau=self.target_bureau,
            role='AGENT',
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
            email_verifie=True,
        )

    def test_private_document_is_not_accessible_to_foreign_bureau(self):
        document = DocumentArchive.objects.create(
            titre='Document privé',
            auteur=self.user,
            bureau_emetteur=self.source_bureau,
            est_prive_bureau=True,
        )

        self.assertFalse(DocumentAccessPolicy.can_view(self.user, document))
        self.assertFalse(document.can_be_accessed_by(self.user))

    def test_private_draft_is_not_accessible_to_another_user_in_the_same_bureau(self):
        document = DocumentArchive.objects.create(
            titre='Brouillon privé',
            auteur=self.user,
            bureau_emetteur=self.target_bureau,
            est_prive_bureau=True,
        )
        colleague = Utilisateur.objects.create_user(
            username='colleague_b2',
            email='colleague.b2@example.com',
            password='secret123',
            bureau=self.target_bureau,
            role='AGENT',
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )

        self.assertTrue(DocumentAccessPolicy.can_view(self.user, document))
        self.assertFalse(DocumentAccessPolicy.can_view(colleague, document))
        self.assertFalse(DocumentAccessPolicy.can_delete(colleague, document))
        self.assertFalse(document.can_be_accessed_by(colleague))

    def test_only_document_author_can_delete_published_document(self):
        document = DocumentArchive.objects.create(
            titre='Archive appartenant à un agent',
            auteur=self.user,
            bureau_emetteur=self.target_bureau,
        )
        colleague = Utilisateur.objects.create_user(
            username='colleague_delete', email='delete@example.com', password='secret123',
            bureau=self.target_bureau, role='AGENT', est_approuve=True,
            is_active=True, statut_inscription='APPROUVE',
        )
        admin = Utilisateur.objects.create_user(
            username='archive_admin_delete', email='admin-delete@example.com',
            password='secret123', role='ADMIN_ARCHIVES', is_active=True,
            est_approuve=True, statut_inscription='APPROUVE',
        )

        self.assertTrue(DocumentAccessPolicy.can_delete(self.user, document))
        self.assertFalse(DocumentAccessPolicy.can_delete(colleague, document))
        self.assertFalse(DocumentAccessPolicy.can_delete(admin, document))

    def test_deleting_author_preserves_archive_and_author_name(self):
        from accounts.services import AccountRegistrationService

        document = DocumentArchive.objects.create(
            titre='Archive conservée',
            auteur=self.user,
            bureau_emetteur=self.target_bureau,
        )
        author_name = self.user.get_full_name() or self.user.username

        AccountRegistrationService.delete_account(self.user)

        document.refresh_from_db()
        self.assertIsNone(document.auteur)
        self.assertEqual(document.auteur_nom, author_name)


class DocumentPreviewViewTests(TestCase):
    def setUp(self):
        self.media_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)

        self.bureau = Bureau.objects.create(code='PREV', nom='Bureau aperçu')
        self.user = Utilisateur.objects.create_user(
            username='preview_user',
            email='preview@example.com',
            password='secret123',
            bureau=self.bureau,
            role='AGENT',
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        self.document = DocumentArchive.objects.create(
            titre='Rapport PDF',
            auteur=self.user,
            bureau_emetteur=self.bureau,
            fichier=SimpleUploadedFile('rapport.pdf', b'%PDF-1.4 test'),
        )

    def test_pdf_preview_is_inline_and_allows_same_origin_frame(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('apercu_document', args=[self.document.id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('inline', response['Content-Disposition'])
        self.assertEqual(response['X-Frame-Options'], 'SAMEORIGIN')
        response.close()

    def test_pdf_preview_rejects_users_without_document_access(self):
        other_bureau = Bureau.objects.create(code='AUTRE', nom='Autre bureau')
        other_user = Utilisateur.objects.create_user(
            username='other_preview_user',
            email='other-preview@example.com',
            password='secret123',
            bureau=other_bureau,
            role='AGENT',
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        self.client.force_login(other_user)

        response = self.client.get(reverse('apercu_document', args=[self.document.id]))

        self.assertEqual(response.status_code, 403)

    def test_registration_pdf_preview_is_inline_and_restricted_to_admin(self):
        agent = Utilisateur.objects.create_user(
            username='registration_pdf_agent',
            email='registration-pdf@example.com',
            password='secret123',
            bureau=self.bureau,
        )
        agent.fiche_pdf.save(
            'fiche-inscription.pdf',
            SimpleUploadedFile('fiche-inscription.pdf', b'%PDF-1.4 registration'),
            save=True,
        )
        admin = Utilisateur.objects.create_user(
            username='registration_pdf_admin',
            email='registration-pdf-admin@example.com',
            password='secret123',
            role='ADMIN_ARCHIVES',
            is_staff=True,
            is_superuser=True,
        )
        preview_url = reverse('apercu_fiche_inscription', args=[agent.id])

        self.client.force_login(admin)
        direct_media_response = self.client.get(agent.fiche_pdf.url)
        self.assertEqual(direct_media_response.status_code, 404)

        response = self.client.get(preview_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('inline', response['Content-Disposition'])
        self.assertIn(b'%PDF-1.4', b''.join(response.streaming_content))
        response.close()

        self.client.force_login(self.user)
        response = self.client.get(preview_url)
        self.assertEqual(response.status_code, 302)

    def test_admin_registration_page_links_to_protected_pdf_preview(self):
        agent = Utilisateur.objects.create_user(
            username='registration_link_agent',
            email='registration-link@example.com',
            password='secret123',
            bureau=self.bureau,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
            email_verifie=True,
        )
        agent.fiche_pdf.save(
            'fiche-inscription.pdf',
            SimpleUploadedFile('fiche-inscription.pdf', b'%PDF-1.4 registration'),
            save=True,
        )
        admin = Utilisateur.objects.create_user(
            username='registration_link_admin',
            email='registration-link-admin@example.com',
            password='secret123',
            role='ADMIN_ARCHIVES',
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(admin)

        response = self.client.get(reverse('admin_inscriptions'))

        self.assertContains(
            response,
            reverse('apercu_fiche_inscription', args=[agent.id]),
        )
        self.assertNotContains(response, agent.fiche_pdf.url)

        response = self.client.get(reverse('admin_dashboard'))
        self.assertContains(
            response,
            reverse('apercu_fiche_inscription', args=[agent.id]),
        )
        self.assertNotContains(response, agent.fiche_pdf.url)


    def test_official_document_deletion_requires_post(self):
        self.client.force_login(self.user)
        delete_url = reverse('supprimer_document', args=[self.document.id])

        response = self.client.get(delete_url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(DocumentArchive.objects.filter(id=self.document.id).exists())

    def test_invalid_scan_is_reported_without_creating_a_blank_archive(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse('verser'), {
            'mode_verser': 'SCAN',
            'titre': 'Numérisation invalide',
            'scan_pages_b64_json': json.dumps(['data:image/png;base64,invalid']),
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        rendered_messages = [str(message) for message in response.context['messages']]
        self.assertTrue(
            any("n'est pas une image valide" in message for message in rendered_messages),
            rendered_messages,
        )
        self.assertFalse(DocumentArchive.objects.filter(titre='Numérisation invalide').exists())

    def test_invalid_signature_bureau_does_not_create_archive(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse('verser'), {
            'mode_verser': 'LOCAL',
            'titre': 'Versement avec destinataire invalide',
            'delai_visibilite': 'IMMEDIAT',
            'signature_bureau': 'abc',
            'fichier': SimpleUploadedFile('local.pdf', b'%PDF-1.4 test'),
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(DocumentArchive.objects.filter(titre='Versement avec destinataire invalide').exists())

    def test_pdf_generation_rejects_an_empty_or_invalid_image_list(self):
        with self.assertRaises(ValidationError):
            generate_multipage_pdf_from_images([])
        with self.assertRaises(ValidationError):
            generate_multipage_pdf_from_images(['data:image/png;base64,invalid'])

    def test_local_upload_succeeds_without_a_template_slug(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse('verser'), {
            'mode_verser': 'LOCAL',
            'titre': 'Versement local sans modèle',
            'delai_visibilite': 'IMMEDIAT',
            'fichier': SimpleUploadedFile('local.pdf', b'%PDF-1.4 test'),
        })

        self.assertRedirects(response, reverse('archives_list'))
        document = DocumentArchive.objects.get(titre='Versement local sans modèle')
        self.assertIsNone(document.modele_slug)

    def test_model_upload_preserves_each_captured_sheet_and_orientation(self):
        self.client.force_login(self.user)
        captured_pages = []
        for size in ((100, 200), (200, 100)):
            image_buffer = io.BytesIO()
            Image.new('RGB', size, 'white').save(image_buffer, format='PNG')
            encoded_image = base64.b64encode(image_buffer.getvalue()).decode('ascii')
            captured_pages.append(f'data:image/png;base64,{encoded_image}')

        response = self.client.post(reverse('verser'), {
            'mode_verser': 'MODELE',
            'modele_slug': 'modele-test',
            'titre': 'Document modèle multipage',
            'delai_visibilite': 'IMMEDIAT',
            'model_pages_b64_json': json.dumps(captured_pages),
            'contenu_texte': '<p>Contenu de test</p>',
        })

        self.assertRedirects(response, reverse('archives_list'))
        document = DocumentArchive.objects.get(titre='Document modèle multipage')
        with document.fichier.open('rb') as generated_pdf:
            page_boxes = re.findall(rb'/MediaBox\s*\[([^\]]+)\]', generated_pdf.read())

        self.assertEqual(len(page_boxes), 2)
        page_dimensions = [[float(value) for value in box.split()[-2:]] for box in page_boxes]
        self.assertLess(page_dimensions[0][0], page_dimensions[0][1])
        self.assertGreater(page_dimensions[1][0], page_dimensions[1][1])
        self.assertAlmostEqual(page_dimensions[0][0], 37.5)
        self.assertAlmostEqual(page_dimensions[0][1], 75.0)
        self.assertAlmostEqual(page_dimensions[1][0], 75.0)
        self.assertAlmostEqual(page_dimensions[1][1], 37.5)

    def test_generated_vector_pdf_uses_document_format_when_declared(self):
        content_html = '''
            <div id="doc" style="width:297mm; min-height:210mm; padding:15mm; background:#fff;">
                <p>Modèle paysage</p>
            </div>
        '''

        pdf_file = generate_vector_pdf_from_model('Document paysage', content_html, 'Agent test', 'Bureau test')

        with pdf_file.open('rb') as generated_pdf:
            page_boxes = re.findall(rb'/MediaBox\s*\[([^\]]+)\]', generated_pdf.read())

        self.assertTrue(page_boxes)
        page_dimensions = [[float(value) for value in box.split()[-2:]] for box in page_boxes]
        self.assertGreater(page_dimensions[0][0], page_dimensions[0][1])

    def test_generated_vector_pdf_escapes_angle_brackets_in_dynamic_values(self):
        pdf_file = generate_vector_pdf_from_model(
            'Budget <2026', '<p>Projet <b>réel</b></p>', 'Jean <b', 'Bureau <A',
        )

        self.assertTrue(pdf_file.read().startswith(b'%PDF'))

    def test_bureau_model_draft_keeps_its_rendered_pages_for_publication(self):
        self.client.force_login(self.user)
        captured_pages = []
        for size in ((100, 200), (200, 100)):
            image_buffer = io.BytesIO()
            Image.new('RGB', size, 'white').save(image_buffer, format='PNG')
            encoded_image = base64.b64encode(image_buffer.getvalue()).decode('ascii')
            captured_pages.append(f'data:image/png;base64,{encoded_image}')

        response = self.client.post(reverse('creer_document_bureau'), {
            'action_type': 'BROUILLON',
            'modele_slug': 'modele-test',
            'titre': 'Brouillon modèle fidèle',
            'contenu_texte': '<div>Feuille modifiée</div>',
            'model_pages_b64_json': json.dumps(captured_pages),
        })

        self.assertRedirects(response, reverse('mon_bureau'))
        document = DocumentArchive.objects.get(titre='Brouillon modèle fidèle')
        self.assertTrue(document.fichier)
        self.assertTrue(document.est_prive_bureau)

        response = self.client.post(reverse('publier_vers_archivage', args=[document.id]))

        self.assertEqual(response.status_code, 302)
        document.refresh_from_db()
        self.assertFalse(document.est_prive_bureau)
        with document.fichier.open('rb') as generated_pdf:
            page_boxes = re.findall(rb'/MediaBox\s*\[([^\]]+)\]', generated_pdf.read())
        self.assertEqual(len(page_boxes), 2)

    def test_draft_deletion_is_post_only_and_restricted_to_its_owner(self):
        draft = DocumentArchive.objects.create(
            titre='Brouillon à supprimer',
            auteur=self.user,
            bureau_emetteur=self.bureau,
            est_prive_bureau=True,
        )
        self.client.force_login(self.user)
        delete_url = reverse('supprimer_brouillon', args=[draft.id])
        list_response = self.client.get(reverse('mon_bureau'))
        self.assertContains(list_response, f'action="{delete_url}"')

        get_response = self.client.get(delete_url)
        self.assertEqual(get_response.status_code, 405)

        other_bureau = Bureau.objects.create(code='DEL', nom='Autre bureau')
        other_user = Utilisateur.objects.create_user(
            username='other_draft_owner',
            email='other-draft@example.com',
            password='secret123',
            bureau=other_bureau,
            role='AGENT',
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        self.client.force_login(other_user)
        denied_response = self.client.post(delete_url)
        self.assertEqual(denied_response.status_code, 404)
        self.assertTrue(DocumentArchive.objects.filter(id=draft.id).exists())

        self.client.force_login(self.user)
        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse('mon_bureau'))
        self.assertFalse(DocumentArchive.objects.filter(id=draft.id).exists())

    def test_model_publication_requires_selected_bureaux_and_delay(self):
        self.client.force_login(self.user)
        target_bureau = Bureau.objects.create(code='B3', nom='Bureau Cible')
        other_bureau = Bureau.objects.create(code='B4', nom='Autre bureau')

        captured_pages = []
        for size in ((100, 200), (200, 100)):
            image_buffer = io.BytesIO()
            Image.new('RGB', size, 'white').save(image_buffer, format='PNG')
            encoded_image = base64.b64encode(image_buffer.getvalue()).decode('ascii')
            captured_pages.append(f'data:image/png;base64,{encoded_image}')

        response = self.client.post(reverse('creer_document_bureau'), {
            'action_type': 'PUBLIER',
            'modele_slug': 'modele-test',
            'titre': 'Publication ciblée avec délai',
            'contenu_texte': '<div>Contenu à publier</div>',
            'delai_visibilite': '24H',
            'bureaux_autorises': [str(target_bureau.id), str(other_bureau.id)],
            'model_pages_b64_json': json.dumps(captured_pages),
        })

        self.assertRedirects(response, reverse('archives_list'))
        document = DocumentArchive.objects.get(titre='Publication ciblée avec délai')
        self.assertEqual(document.delai_visibilite, '24H')
        self.assertEqual(set(document.bureaux_autorises.values_list('id', flat=True)), {target_bureau.id, other_bureau.id, self.bureau.id})

    def test_model_draft_preserves_editable_fields_and_safe_formatting(self):
        signature_data = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB'
        snapshot = (
            '<div id="doc"><input type="text" value="modifie" checked="checked">'
            '<textarea>edition</textarea><select><option selected="selected">Choix</option></select>'
            '<p class="edited" contenteditable="true" style="color: #112233; font-weight: 700">Texte</p>'
            '<font face="Arial" color="#445566" size="4">Formatage</font>'
            f'<canvas class="sign-canvas" hidden data-draft-canvas="{signature_data}"></canvas>'
            f'<img class="sign-img" hidden src="{signature_data}">'
            '<img src="/static/images/logo.png" onerror="alert(1)">'
            '<script>alert(1)</script></div>'
        )
        document = DocumentArchive.objects.create(
            titre='Brouillon modèle avec champs',
            contenu_texte=snapshot,
            modele_slug='modele-test',
            auteur=self.user,
            bureau_emetteur=self.bureau,
            est_prive_bureau=True,
        )
        document.refresh_from_db()

        self.assertIn('<input type="text" value="modifie" checked="checked">', document.contenu_texte)
        self.assertIn('<textarea>edition</textarea>', document.contenu_texte)
        self.assertIn('<option selected="selected">Choix</option>', document.contenu_texte)
        self.assertIn('style="color: #112233; font-weight: 700"', document.contenu_texte)
        self.assertIn('<font face="Arial" color="#445566" size="4">Formatage</font>', document.contenu_texte)
        self.assertIn(f'data-draft-canvas="{signature_data}"', document.contenu_texte)
        self.assertIn(f'src="{signature_data}"', document.contenu_texte)
        self.assertIn('hidden=""', document.contenu_texte)
        self.assertNotIn('onerror', document.contenu_texte)
        self.assertNotIn('<script', document.contenu_texte)

    def test_old_model_draft_is_redirected_to_visual_recapture_before_publish(self):
        document = DocumentArchive.objects.create(
            titre='Ancien brouillon modèle',
            contenu_texte='<div>Ancien contenu</div>',
            modele_slug='modele-test',
            auteur=self.user,
            bureau_emetteur=self.bureau,
            est_prive_bureau=True,
        )
        self.client.force_login(self.user)

        publish_url = reverse('publier_vers_archivage', args=[document.id])
        self.assertEqual(self.client.get(publish_url).status_code, 405)
        response = self.client.post(publish_url)

        self.assertRedirects(
            response,
            f"{reverse('editer_document_bureau', args=[document.id])}?publier=1",
        )


class ModelEditorPageTests(TestCase):
    def setUp(self):
        self.bureau = Bureau.objects.create(code='ASSIST_ADM', nom='Assistance administrative')
        self.user = Utilisateur.objects.create_user(
            username='model_editor_agent',
            email='model-editor@example.com',
            password='secret123',
            bureau=self.bureau,
            role='AGENT',
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )
        self.client.force_login(self.user)

    def test_model_catalog_is_available_on_both_workspaces_and_editor(self):
        page_names = ('verser', 'mon_bureau', 'creer_document_bureau')

        for page_name in page_names:
            with self.subTest(page=page_name):
                response = self.client.get(reverse(page_name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'id="orepa-model-manifest"')
                self.assertContains(
                    response,
                    '"slug": "assist_adm_certificat_de_reception_de_biens"',
                )
                self.assertEqual(response.content.count(b'id="orepa-model-manifest"'), 1)

    def test_document_editor_scripts_are_rendered_once(self):
        response = self.client.get(reverse('creer_document_bureau'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.count(b'let editorManifest = [];'), 1)

    def test_model_editor_toolbars_are_not_hidden_by_the_app_shell(self):
        response = self.client.get(reverse('verser'))

        self.assertContains(response, 'id="btnAddRowAbove"')
        self.assertContains(response, 'id="textColor"')
        self.assertNotContains(response, '#orepa-all-models-container .toolbar')


class DocumentPublishingServiceTests(TestCase):
    def setUp(self):
        self.source_bureau = Bureau.objects.create(code='B1', nom='Bureau 1')
        self.target_bureau = Bureau.objects.create(code='B2', nom='Bureau 2')
        self.user = Utilisateur.objects.create_user(
            username='agent_b1',
            email='agent.b1@example.com',
            password='secret123',
            bureau=self.source_bureau,
            role='AGENT',
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
        )

    def test_publish_document_to_bureaux_sets_visibility_and_creates_notifications(self):
        document = DocumentArchive.objects.create(
            titre='Document public',
            auteur=self.user,
            bureau_emetteur=self.source_bureau,
            est_prive_bureau=True,
        )

        DocumentPublishingService.publish_to_bureaux(
            document,
            [self.source_bureau, self.target_bureau],
            source_bureau=self.source_bureau,
            message_prefix='Nouvelle publication',
        )

        document.refresh_from_db()
        self.assertFalse(document.est_prive_bureau)
        self.assertEqual(document.bureaux_autorises.count(), 2)
        self.assertTrue(
            Notification.objects.filter(
                destinataire_bureau=self.target_bureau,
                document=document,
            ).exists()
        )
