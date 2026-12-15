from pathlib import Path

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from .daily_maintenance import decrypt_backup_file


class Command(BaseCommand):
    help = 'Déchiffre une sauvegarde dans un répertoire distinct sans modifier l’original.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path)
        parser.add_argument('--output', type=Path, required=True)

    def handle(self, *args, **options):
        source = options['source']
        output = options['output']
        if not source.is_dir():
            raise CommandError('Le chemin source doit être un répertoire de sauvegarde.')
        if not settings.BACKUP_ENCRYPTION_KEY:
            raise CommandError('OREPA_BACKUP_ENCRYPTION_KEY est requis pour déchiffrer la sauvegarde.')
        try:
            fernet = Fernet(settings.BACKUP_ENCRYPTION_KEY.encode('ascii'))
        except (ValueError, UnicodeEncodeError) as exc:
            raise CommandError('OREPA_BACKUP_ENCRYPTION_KEY doit être une clé Fernet valide.') from exc

        encrypted_files = list(source.rglob('*.enc'))
        if not encrypted_files:
            raise CommandError('Aucun fichier .enc trouvé dans le répertoire source.')
        for encrypted_path in encrypted_files:
            relative_path = encrypted_path.relative_to(source)
            destination = output / relative_path.with_suffix('')
            destination.parent.mkdir(parents=True, exist_ok=True)
            try:
                decrypt_backup_file(encrypted_path, destination, fernet)
            except ValueError as exc:
                raise CommandError(f'Impossible de déchiffrer {relative_path}: {exc}') from exc
        self.stdout.write(self.style.SUCCESS(f'{len(encrypted_files)} fichiers déchiffrés dans {output}.'))