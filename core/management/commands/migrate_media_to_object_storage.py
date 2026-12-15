from pathlib import Path, PurePosixPath

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.core.files.storage import default_storage

from accounts.models import Utilisateur
from archives.models import DocumentArchive


class Command(BaseCommand):
    help = 'Copie les fichiers médias locaux vers le stockage objet sans supprimer les originaux.'

    def add_arguments(self, parser):
        parser.add_argument('--source-root', type=Path, default=settings.MEDIA_ROOT)
        parser.add_argument('--apply', action='store_true', help='Effectuer les copies; sinon afficher un dry-run.')

    def handle(self, *args, **options):
        if not settings.AWS_STORAGE_BUCKET_NAME:
            raise CommandError('Configurez AWS_STORAGE_BUCKET_NAME avant le transfert.')

        source_root = options['source_root'].resolve()
        apply_changes = options['apply']
        migrated = 0
        already_present = 0
        missing = []

        for model, field_name in ((DocumentArchive, 'fichier'), (Utilisateur, 'fiche_pdf')):
            filenames = model.objects.exclude(**{field_name: ''}).values_list(field_name, flat=True)
            for name in filenames.iterator():
                if not name:
                    continue
                if default_storage.exists(name):
                    already_present += 1
                    continue

                relative_path = PurePosixPath(name.replace('\\', '/'))
                source_path = (source_root / Path(*relative_path.parts)).resolve()
                if not source_path.is_relative_to(source_root) or not source_path.is_file():
                    missing.append(name)
                    continue

                if apply_changes:
                    with source_path.open('rb') as source_file:
                        stored_name = default_storage.save(name, File(source_file))
                    if stored_name != name or not default_storage.exists(name):
                        raise CommandError(f'La vérification du fichier copié a échoué : {name}')
                migrated += 1

        action = 'Copiés' if apply_changes else 'À copier'
        self.stdout.write(f'{action}: {migrated}; déjà présents: {already_present}; introuvables: {len(missing)}.')
        if missing:
            self.stdout.write(self.style.ERROR('Fichiers introuvables: ' + ', '.join(missing[:20])))
            raise CommandError('Résoudre les fichiers manquants avant de basculer le stockage.')
        if not apply_changes:
            self.stdout.write('Aucun fichier local n’a été modifié. Relancer avec --apply après vérification.')