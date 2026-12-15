import json
import logging
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings


logger = logging.getLogger(__name__)


def verify_recaptcha(token, remote_ip=None):
    if not settings.RECAPTCHA_ENABLED:
        return True
    if not token or not settings.RECAPTCHA_SECRET_KEY:
        return False

    verification_data = {
        'secret': settings.RECAPTCHA_SECRET_KEY,
        'response': token,
    }
    if remote_ip:
        verification_data['remoteip'] = remote_ip
    payload = urlencode(verification_data).encode('ascii')
    request = Request(
        'https://www.google.com/recaptcha/api/siteverify',
        data=payload,
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        method='POST',
    )
    try:
        with urlopen(request, timeout=5) as response:
            result = json.loads(response.read().decode('utf-8'))
    except (OSError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError):
        logger.exception('Échec de la vérification reCAPTCHA auprès de Google.')
        return False

    if result.get('success') is not True:
        return False
    allowed_hosts = settings.RECAPTCHA_ALLOWED_HOSTS
    response_hostname = str(result.get('hostname', '')).lower()
    return not allowed_hosts or response_hostname in allowed_hosts
