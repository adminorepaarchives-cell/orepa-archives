from __future__ import annotations

from typing import Any


class UserAccessPolicy:
    """Règles d'accès et de validation liées à l'utilisateur.

    Cette couche de politique applique les règles fonctionnelles :
    - blocage des comptes non approuvés,
    - restriction du super-admin aux écrans sensibles,
    - vérification du bureau avant une action de gestion.

    L'objectif est de maintenir une règle unique et cohérente, plutôt que de la réécrire
    dans chaque vue ou template.
    """

    @staticmethod
    def can_login(user: Any) -> bool:
        # Les utilisateurs anonymes ou non authentifiés ne doivent jamais passer.
        if user is None or not getattr(user, 'is_authenticated', False):
            return False

        # Les super-utilisateurs et les administrateurs d'archives ont des droits
        # exceptionnels pour accéder sans validation supplémentaire.
        if user.is_superuser or user.role == 'ADMIN_ARCHIVES':
            return True

        if getattr(user, 'est_compte_test', False):
            return bool(user.is_active and user.est_approuve and user.statut_inscription == 'APPROUVE')

        if not getattr(user, 'email_verifie', False):
            return False

        # Un compte refusé ou suspendu ne peut pas se connecter.
        if user.statut_inscription in ('REFUSE', 'SUSPENDU'):
            return False

        # Un compte est autorisé seulement s'il est approuvé, actif et non en attente.
        if not user.est_approuve or not user.is_active or user.statut_inscription == 'EN_ATTENTE':
            return False

        return True

    @staticmethod
    def can_access_admin_archive(user: Any) -> bool:
        # L'administration des archives est réservée à une personne explicitement
        # autorisée, soit via le rôle ADMIN_ARCHIVES, soit via le statut superuser.
        if user is None or not getattr(user, 'is_authenticated', False):
            return False
        return bool(user.is_superuser or user.role == 'ADMIN_ARCHIVES')

    @staticmethod
    def can_manage_bureau(user: Any, bureau: Any) -> bool:
        # Le gestionnaire d'un bureau doit être l'utilisateur concerné ou une personne
        # ayant une autorité globale (superadmin / admin archives).
        if user is None or not getattr(user, 'is_authenticated', False):
            return False
        if user.is_superuser or user.role == 'ADMIN_ARCHIVES':
            return True
        return bool(bureau and getattr(user, 'bureau', None) == bureau)
