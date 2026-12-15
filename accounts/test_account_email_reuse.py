from django.test import TestCase

from accounts.forms import RegistrationForm
from accounts.models import Utilisateur


class DeletedAccountEmailReuseTests(TestCase):
    def test_registration_accepts_email_after_account_is_deleted(self):
        email = 'reusable@example.com'
        user = Utilisateur.objects.create_user(
            username=email,
            email=email,
            password='TemporaryPassPhrase#2026',
        )

        from accounts.services import AccountRegistrationService

        AccountRegistrationService.delete_account(user)

        form = RegistrationForm(data={'email': email})
        form.full_clean()

        self.assertNotIn('email', form.errors)
