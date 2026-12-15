from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Utilisateur


class Command(BaseCommand):
    help = 'Crée ou configure le compte de test isolé des bureaux.'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='test.bureaux')
        parser.add_argument('--password', default='TestBureaux123!')
        parser.add_argument('--email', default='test.bureaux@example.invalid')

    @transaction.atomic
    def handle(self, *args, **options):
        user = Utilisateur.objects.filter(username=options['username']).first()
        if user is not None and not user.est_compte_test:
            raise CommandError(
                f"Le nom {options['username']} appartient déjà à un compte réel. "
                "Choisissez un autre identifiant de test."
            )

        user, created = Utilisateur.objects.get_or_create(
            username=options['username'],
            defaults={'email': options['email']},
        )
        user.email = options['email']
        user.set_password(options['password'])
        user.is_active = True
        user.est_approuve = True
        user.statut_inscription = 'APPROUVE'
        user.email_verifie = True
        user.role = 'AGENT'
        user.est_compte_test = True
        user.save()
        action = 'créé' if created else 'réinitialisé'
        self.stdout.write(self.style.SUCCESS(
            f"Compte de test {action}: {user.username} / {options['password']}"
        ))
