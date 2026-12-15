from __future__ import annotations

from typing import Any
from django.db.models import Q

from accounts.models import PermissionBureau


class DocumentAccessPolicy:
    """Politique d'accès aux documents d'archive."""

    @staticmethod
    def can_view(user: Any, document: Any) -> bool:
        if not user or not getattr(user, 'is_authenticated', False):
            return False

        if getattr(user, 'is_admin_archives', False):
            return True

        # Une tâche explicite de signature donne accès au document uniquement au
        # bureau destinataire et, si elle est nominative, à l'agent désigné.
        if not getattr(document, 'est_prive_bureau', False) and document.signature_tasks.filter(
            status='PENDING',
            bureau_destinataire_id=getattr(user, 'bureau_id', None),
        ).filter(Q(agent_destinataire__isnull=True) | Q(agent_destinataire=user)).exists():
            return True

        if getattr(document, 'est_prive_bureau', False):
            return bool(
                document.auteur_id == user.id
                and document.bureau_emetteur_id == getattr(user, 'bureau_id', None)
            )

        user_bureau = getattr(user, 'bureau', None)
        if not user_bureau:
            return False

        if document.bureau_emetteur_id == user_bureau.id:
            if getattr(document, 'masquer_pour_meme_bureau', False):
                if document.auteur_id == user.id or getattr(user, 'est_coordonnateur', False):
                    return True
                return False
            return True

        if not document.visibility_is_due():
            return False

        if document.bureaux_autorises.filter(id=user_bureau.id).exists():
            return True

        if document.bureau_emetteur_id and PermissionBureau.objects.filter(
            bureau_source_id=document.bureau_emetteur_id,
            bureau_beneficiaire_id=user_bureau.id,
        ).exists():
            return True

        return False

    @staticmethod
    def can_delete(user: Any, document: Any) -> bool:
        if not user or not getattr(user, 'is_authenticated', False):
            return False

        if getattr(document, 'est_prive_bureau', False):
            return bool(
                document.auteur_id == user.id
                and document.bureau_emetteur_id == getattr(user, 'bureau_id', None)
            )

        return document.auteur_id == user.id
