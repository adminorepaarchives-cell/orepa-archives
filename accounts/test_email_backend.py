import json
from smtplib import SMTPException
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from django.core import mail
from django.core.mail import EmailMessage
from django.test import SimpleTestCase, override_settings

from accounts.models import Utilisateur
from accounts.services import AccountRegistrationService
from accounts.email_backend import BrevoEmailBackend


class AccountEmailSenderTests(SimpleTestCase):
    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        DEFAULT_FROM_EMAIL='OREPA-Archives <notifications@orepa-archives.cc.cd>',
    )
    def test_account_email_uses_the_configured_sender(self):
        user = Utilisateur(username='agent', email='agent@example.com')

        sent = AccountRegistrationService.send_account_email(
            user, 'Confirmation', 'Confirmez votre adresse.'
        )

        self.assertTrue(sent)
        self.assertEqual(
            mail.outbox[-1].from_email,
            'OREPA-Archives <notifications@orepa-archives.cc.cd>',
        )

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
        DEFAULT_FROM_EMAIL='OREPA-Archives <notifications@orepa-archives.cc.cd>',
    )
    @patch('accounts.services.send_mail', side_effect=SMTPException('SMTP rejected the message'))
    def test_account_email_failures_are_logged(self, _mock_send_mail):
        user = Utilisateur(username='agent', email='agent@example.com')

        with self.assertLogs('accounts.services', level='ERROR'):
            sent = AccountRegistrationService.send_account_email(
                user, 'Confirmation', 'Confirmez votre adresse.'
            )

        self.assertFalse(sent)


class BrevoEmailBackendTests(SimpleTestCase):
    @override_settings(
        EMAIL_API_URL='https://api.brevo.com/v3/smtp/email',
        EMAIL_API_KEY='test-api-key',
        EMAIL_TIMEOUT=10,
        DEFAULT_FROM_EMAIL='OREPA-Archives <no-reply@example.com>',
    )
    @patch('accounts.email_backend.urlopen')
    def test_sends_message_to_brevo_with_api_key_and_verified_sender(self, mock_urlopen):
        response = MagicMock()
        response.status = 201
        response.__enter__.return_value = response
        mock_urlopen.return_value = response
        message = EmailMessage(
            'Sujet de test',
            'Message de test',
            None,
            ['destinataire@example.com'],
        )

        sent = BrevoEmailBackend().send_messages([message])

        self.assertEqual(sent, 1)
        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.get_method(), 'POST')
        self.assertEqual(request.get_header('Api-key'), 'test-api-key')
        self.assertEqual(
            json.loads(request.data),
            {
                'sender': {'name': 'OREPA-Archives', 'email': 'no-reply@example.com'},
                'to': [{'email': 'destinataire@example.com'}],
                'subject': 'Sujet de test',
                'textContent': 'Message de test',
                'htmlContent': '<html><body><pre>Message de test</pre></body></html>',
            },
        )

    @override_settings(
        EMAIL_API_URL='https://api.brevo.com/v3/smtp/email',
        EMAIL_API_KEY='test-api-key',
        EMAIL_TIMEOUT=10,
        DEFAULT_FROM_EMAIL='no-reply@example.com',
    )
    @patch('accounts.email_backend.urlopen')
    def test_propagates_brevo_http_errors(self, mock_urlopen):
        mock_urlopen.side_effect = HTTPError(
            'https://api.brevo.com/v3/smtp/email', 401, 'Unauthorized', None, None
        )

        with self.assertLogs('accounts.email_backend', level='ERROR'):
            with self.assertRaises(HTTPError):
                BrevoEmailBackend().send_messages([
                    EmailMessage('Sujet', 'Message', None, ['destinataire@example.com'])
                ])
