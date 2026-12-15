from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from io import StringIO

from accounts.models import Bureau, Utilisateur
from accounts.services import AccountRegistrationService
from archives.models import DocumentArchive
from core.models import JournalAudit


class CompteTestTests(TestCase):
    def setUp(self):
        self.bureau_a = Bureau.objects.create(code='TEST_A', nom='Bureau test A')
        self.bureau_b = Bureau.objects.create(code='TEST_B', nom='Bureau test B')

    def test_command_creates_isolated_account(self):
        call_command(
            'creer_compte_test',
            username='test.unique',
            password='MotDePasseTest123!',
            stdout=StringIO(),
        )
        user = Utilisateur.objects.get(username='test.unique')
        self.assertTrue(user.est_compte_test)
        self.assertTrue(user.check_password('MotDePasseTest123!'))
        self.assertTrue(user.is_active)

    def test_test_account_can_choose_a_bureau_after_login(self):
        user = Utilisateur.objects.create_user(
            username='test.login',
            password='MotDePasseTest123!',
            est_compte_test=True,
            est_approuve=True,
            is_active=True,
            statut_inscription='APPROUVE',
            email_verifie=True,
        )
        response = self.client.post(reverse('login'), {
            'username_or_email': user.username,
            'password': 'MotDePasseTest123!',
        })
        self.assertRedirects(response, reverse('choisir_bureau_test'))

        response = self.client.post(reverse('choisir_bureau_test'), {
            'bureau_id': self.bureau_b.pk,
        })
        self.assertRedirects(response, reverse('dashboard'))
        user.refresh_from_db()
        self.assertEqual(user.bureau_id, self.bureau_b.pk)

    def test_deleting_test_account_removes_its_documents_and_audit_rows(self):
        user = Utilisateur.objects.create_user(
            username='test.cleanup',
            password='MotDePasseTest123!',
            bureau=self.bureau_a,
            est_compte_test=True,
        )
        document = DocumentArchive.objects.create(
            titre='Document temporaire de test',
            contenu_texte='À supprimer',
            auteur=user,
            bureau_emetteur=self.bureau_a,
        )
        JournalAudit.objects.create(
            utilisateur=user,
            action='VERSEMENT',
            details='Action temporaire de test',
        )
        user_id = user.pk

        AccountRegistrationService.delete_account(user)

        self.assertFalse(Utilisateur.objects.filter(pk=user_id).exists())
        self.assertFalse(DocumentArchive.objects.filter(pk=document.pk).exists())
        self.assertFalse(JournalAudit.objects.filter(utilisateur_id=user_id).exists())
