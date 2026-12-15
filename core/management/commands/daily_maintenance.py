from datetime import datetime, timedelta
from pathlib import Path
import shutil

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from archives.services import NotificationService


class Command(BaseCommand):
    help = 'Run the daily maintenance routine for deployment and basic system health.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='List the maintenance tasks without executing them.',
        )
        parser.add_argument('--backup-root', default=str(settings.BACKUP_ROOT))

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        backup_root = Path(options['backup_root'])
        tasks = [
            ('security_check', 'python manage.py security_check --strict'),
            ('migrate', 'python manage.py migrate'),
            ('check', 'python manage.py check'),
            ('collectstatic', 'python manage.py collectstatic --noinput'),
            ('clearsessions', 'python manage.py clearsessions'),
            ('backup', f'backup database and media to {backup_root}'),
        ]

        self.stdout.write(self.style.SUCCESS(f'Daily maintenance started [dry-run={dry_run}]'))

        for name, command in tasks:
            if dry_run:
                self.stdout.write(f'DRY-RUN: {name} -> {command}')
                continue

            self.stdout.write(f'Running: {name}')
            if name == 'security_check':
                call_command('security_check', strict=True)
            elif name == 'migrate':
                call_command('migrate', verbosity=0)
            elif name == 'check':
                call_command('check', verbosity=0)
            elif name == 'collectstatic':
                call_command('collectstatic', interactive=False, verbosity=0)
            elif name == 'clearsessions':
                call_command('clearsessions')
            elif name == 'backup':
                self._backup(backup_root)

        if not dry_run:
            NotificationService.notify_due_documents()

        self.stdout.write(self.style.SUCCESS('Daily maintenance completed successfully.'))

    def _backup(self, backup_root):
        if not settings.BACKUP_ENCRYPTION_KEY:
            raise RuntimeError('OREPA_BACKUP_ENCRYPTION_KEY est requis avant toute sauvegarde.')
        try:
            fernet = Fernet(settings.BACKUP_ENCRYPTION_KEY.encode('ascii'))
        except (ValueError, UnicodeEncodeError) as exc:
            raise RuntimeError('OREPA_BACKUP_ENCRYPTION_KEY doit être une clé Fernet valide.') from exc

        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        target = backup_root / stamp
        target.mkdir(parents=True, exist_ok=False)

        plaintext_dump = target / 'database.json'
        call_command('dumpdata', exclude=['sessions'], indent=2, output=str(plaintext_dump))
        encrypt_backup_file(plaintext_dump, target / 'database.json.enc', fernet)
        plaintext_dump.unlink()

        media_root = Path(settings.MEDIA_ROOT)
        if media_root.exists():
            for source_file in media_root.rglob('*'):
                if not source_file.is_file():
                    continue
                relative_path = source_file.relative_to(media_root)
                destination = target / 'media' / relative_path
                encrypt_backup_file(source_file, destination.with_suffix(destination.suffix + '.enc'), fernet)

        cutoff = datetime.now() - timedelta(days=7)
        for old in backup_root.iterdir():
            if old.is_dir() and datetime.fromtimestamp(old.stat().st_mtime) < cutoff:
                shutil.rmtree(old)


def encrypt_backup_file(source: Path, destination: Path, fernet: Fernet) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    encrypted = fernet.encrypt(source.read_bytes())
    destination.write_bytes(encrypted)


def decrypt_backup_file(source: Path, destination: Path, fernet: Fernet) -> None:
    try:
        decrypted = fernet.decrypt(source.read_bytes())
    except InvalidToken as exc:
        raise ValueError('Sauvegarde illisible ou clé incorrecte.') from exc
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(decrypted)
