from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Envoie un courriel automatique de test sans afficher les secrets configurés.'

    def add_arguments(self, parser):
        parser.add_argument('destination', nargs='?', default='')

    def handle(self, *args, **options):
        destination = (options['destination'] or settings.OREPA_ADMIN_EMAIL).strip()
        if not destination:
            raise CommandError('Fournissez une adresse de destination ou configurez OREPA_ADMIN_EMAIL.')

        self.stdout.write(f'Mode email: {settings.EMAIL_MODE}')
        self.stdout.write(f'Backend: {settings.EMAIL_BACKEND}')
        self.stdout.write(f'Expéditeur: {settings.DEFAULT_FROM_EMAIL}')
        self.stdout.write(f'Destination: {destination}')

        if settings.EMAIL_BACKEND.endswith('console.EmailBackend'):
            raise CommandError('Le backend console est actif; aucun courriel réel ne peut être envoyé. Configurez smtp ou api.')

        try:
            sent = send_mail(
                'Test automatique OREPA-Archives',
                'Ceci est un message automatique de test envoyé par OREPA-Archives.',
                settings.DEFAULT_FROM_EMAIL,
                [destination],
                fail_silently=False,
            )
        except Exception as exc:
            raise CommandError(f"L'envoi a échoué: {exc.__class__.__name__}: {exc}") from exc

        if sent != 1:
            raise CommandError("Le fournisseur n'a pas confirmé l'envoi du courriel.")
        self.stdout.write(self.style.SUCCESS('Courriel envoyé et accepté par le backend configuré.'))
