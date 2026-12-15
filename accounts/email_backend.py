import html
import json
import logging
from email.utils import parseaddr
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
from django.utils.html import strip_tags


logger = logging.getLogger(__name__)


class BrevoEmailBackend(BaseEmailBackend):
    """Backend HTTPS pour l'API transactionnelle Brevo."""

    @staticmethod
    def _format_address(address):
        name, email = parseaddr(address)
        if not email:
            raise ValueError('Une adresse de courriel valide est requise pour Brevo.')
        recipient = {'email': email}
        if name:
            recipient['name'] = name
        return recipient

    def send_messages(self, email_messages):
        sent_count = 0
        for message in email_messages:
            body = message.body
            if message.content_subtype == 'html':
                html_content = body
                text_content = strip_tags(body)
            else:
                text_content = body
                html_content = f'<html><body><pre>{html.escape(body)}</pre></body></html>'

            payload = {
                'sender': self._format_address(
                    message.from_email or settings.DEFAULT_FROM_EMAIL
                ),
                'to': [self._format_address(address) for address in message.to],
                'subject': message.subject,
                'textContent': text_content,
                'htmlContent': html_content,
            }
            if message.cc:
                payload['cc'] = [self._format_address(address) for address in message.cc]
            if message.bcc:
                payload['bcc'] = [self._format_address(address) for address in message.bcc]
            if message.reply_to:
                payload['replyTo'] = self._format_address(message.reply_to[0])

            encoded_payload = json.dumps(payload).encode('utf-8')
            request = Request(
                settings.EMAIL_API_URL,
                data=encoded_payload,
                headers={
                    'api-key': settings.EMAIL_API_KEY,
                    'Content-Type': 'application/json',
                },
                method='POST',
            )
            try:
                with urlopen(request, timeout=settings.EMAIL_TIMEOUT) as response:
                    if 200 <= response.status < 300:
                        sent_count += 1
                    else:
                        logger.error('Brevo a répondu HTTP %s.', response.status)
            except (HTTPError, URLError, OSError, TimeoutError):
                logger.exception('Échec de l’envoi du courriel transactionnel via Brevo.')
                if self.fail_silently:
                    continue
                raise
        return sent_count