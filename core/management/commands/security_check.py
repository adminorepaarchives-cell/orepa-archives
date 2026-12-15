import os

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Run a focused security smoke test and verify the project is ready for daily maintenance.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--strict',
            action='store_true',
            help='Échoue avec un code non nul si un avertissement ou une erreur est détecté.',
        )

    def handle(self, *args, **options):
        issues = []

        if settings.DEBUG:
            issues.append('WARNING: DEBUG=True is suitable for local testing but must be disabled in production.')

        if not settings.SECRET_KEY or len(settings.SECRET_KEY) < 50:
            issues.append('ERROR: SECRET_KEY is too short or missing.')

        if not settings.ALLOWED_HOSTS:
            issues.append('ERROR: ALLOWED_HOSTS is empty.')

        if '*' in settings.ALLOWED_HOSTS:
            issues.append('ERROR: ALLOWED_HOSTS contains a wildcard host, which is unsafe.')

        if settings.SECURE_SSL_REDIRECT is False:
            issues.append('WARNING: SECURE_SSL_REDIRECT is disabled. Enable HTTPS in production.')

        if settings.SESSION_COOKIE_SECURE is False:
            issues.append('WARNING: SESSION_COOKIE_SECURE is disabled. Use secure cookies in production.')

        if settings.CSRF_COOKIE_SECURE is False:
            issues.append('WARNING: CSRF_COOKIE_SECURE is disabled. Use secure CSRF cookies in production.')

        if settings.X_FRAME_OPTIONS != 'DENY':
            issues.append('WARNING: X_FRAME_OPTIONS is not DENY.')

        if not os.environ.get('DJANGO_SECRET_KEY'):
            self.stdout.write(self.style.WARNING('No DJANGO_SECRET_KEY is set in the environment. Local fallback is active only for development.'))

        try:
            call_command('check', verbosity=0)
            self.stdout.write(self.style.SUCCESS('Django system checks: OK'))
        except Exception as exc:  # pragma: no cover - defensive fallback
            issues.append(f'ERROR: Django system check failed: {exc}')

        if issues:
            self.stdout.write(self.style.WARNING('SECURITY CHECK: issues found'))
            for item in issues:
                self.stdout.write(f'- {item}')
            if options.get('strict'):
                raise CommandError('SECURITY CHECK failed in strict mode.')
            return

        self.stdout.write(self.style.SUCCESS('SECURITY CHECK: OK - no blocking issue detected.'))
