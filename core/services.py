"""Services de base et utilitaires partagés du projet.

Ces services ne sont pas liés à un document précis. Ils servent à rendre la logique
transversale testable et réutilisable dans plusieurs modules du système.
"""
from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from core.models import JournalAudit, enregistrer_audit


class AuditService:
    """Service centralisé pour la traçabilité des actions."""

    @staticmethod
    def log_action(request: HttpRequest | None, action: str, details: str) -> JournalAudit:
        return enregistrer_audit(request, action, details)


class CommonService:
    """Service utilitaire partagé pour les tâches transverses."""

    @staticmethod
    def normalize_text(value: Any, default: str = '') -> str:
        if value is None:
            return default
        return str(value).strip()
