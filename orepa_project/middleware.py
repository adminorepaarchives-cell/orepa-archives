from urllib.parse import urlsplit

from django.conf import settings


class ContentSecurityPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        analytics_origin = ''
        if getattr(settings, 'ANALYTICS_SCRIPT_URL', ''):
            parsed = urlsplit(settings.ANALYTICS_SCRIPT_URL)
            if parsed.scheme in {'https', 'http'} and parsed.netloc:
                analytics_origin = f'{parsed.scheme}://{parsed.netloc}'

        response.setdefault(
            'Content-Security-Policy',
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://www.google.com/recaptcha/ "
            "https://www.gstatic.com/recaptcha/ " + analytics_origin + "; "
            "style-src 'self' 'unsafe-inline'; "
            "font-src 'self' data:; "
            "img-src 'self' data: blob: https:; "
            "connect-src 'self' https://www.google.com/recaptcha/ "
            "https://www.gstatic.com/recaptcha/ " + analytics_origin + "; "
            'frame-src https://www.google.com/recaptcha/ '
            'https://recaptcha.google.com/recaptcha/; '
            "object-src 'none'; base-uri 'self'; form-action 'self'; "
            "frame-ancestors 'self'",
        )
        response.setdefault(
            'Permissions-Policy',
            'accelerometer=(), camera=(self), geolocation=(), gyroscope=(), '
            'magnetometer=(), microphone=(), payment=(), usb=()',
        )
        return response