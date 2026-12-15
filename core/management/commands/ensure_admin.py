import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from accounts.models import Utilisateur


class Command(BaseCommand):
    help = 'Create the initial OREPA superuser from deployment environment variables.'

    def handle(self, *args, **options):
        username = os.environ.get('OREPA_ADMIN_USERNAME', 'admin.orepa').strip()
        if not username:
            raise CommandError('OREPA_ADMIN_USERNAME must not be empty.')

        existing_user = Utilisateur.objects.filter(username=username).first()
        if existing_user:
            if not (existing_user.is_superuser and existing_user.is_staff and existing_user.is_active):
                raise CommandError(
                    f'The account "{username}" already exists but is not an active superuser. '
                    'Review it manually; no changes were made.'
                )
            self.stdout.write(self.style.SUCCESS(f'Superuser "{username}" already exists; unchanged.'))
            return

        email = os.environ.get('OREPA_ADMIN_EMAIL', '').strip()
        password = os.environ.get('OREPA_ADMIN_PASSWORD', '')
        if not email or not password:
            raise CommandError(
                'Set OREPA_ADMIN_EMAIL and OREPA_ADMIN_PASSWORD in the deployment environment '
                'to create the initial superuser.'
            )

        candidate = Utilisateur(username=username, email=email)
        try:
            validate_password(password, candidate)
        except ValidationError as error:
            reasons = '; '.join(error.messages)
            raise CommandError(
                'OREPA_ADMIN_PASSWORD does not meet the configured password requirements: '
                f'{reasons}'
            ) from error

        Utilisateur.objects.create_superuser(
            username=username,
            email=email,
            password=password,
            role='ADMIN_ARCHIVES',
            est_approuve=True,
            statut_inscription='APPROUVE',
        )
        self.stdout.write(self.style.SUCCESS(f'Initial superuser "{username}" created.'))