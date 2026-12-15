import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Bureau


class Command(BaseCommand):
    help = "Ajoute les bureaux officiels manquants depuis le fixture du projet."

    @transaction.atomic
    def handle(self, *args, **options):
        fixture_path = settings.BASE_DIR / "accounts" / "fixtures" / "bureaux.json"

        try:
            records = json.loads(fixture_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f"Impossible de lire le fixture des bureaux : {error}") from error

        created_count = 0
        for record in records:
            if record.get("model") != "accounts.bureau":
                continue

            fields = record.get("fields", {})
            code = fields.get("code")
            name = fields.get("nom")
            if not code or not name:
                raise CommandError("Chaque bureau du fixture doit avoir un code et un nom.")

            _, created = Bureau.objects.get_or_create(
                code=code,
                defaults={"nom": name},
            )
            created_count += int(created)

        self.stdout.write(
            self.style.SUCCESS(
                f"{created_count} bureau(x) ajouté(s); "
                f"{len(records) - created_count} enregistrement(s) déjà présent(s)."
            )
        )