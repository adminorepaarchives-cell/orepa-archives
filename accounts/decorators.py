"""Décorateurs de sécurité pour les écrans sensibles du projet.

Ils sont chargés de vérifier les droits avant d'ouvrir une vue. Le but est de garder
les règles d'accès au même endroit et de ne pas reproduire les contrôles dans chaque vue.
"""
from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages

from accounts.policies import UserAccessPolicy


def admin_archives_required(view_func):
    """
    Décorateur restreignant l'accès aux vues uniquement aux utilisateurs ayant le rôle ADMIN_ARCHIVES ou Superuser.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.info(request, "Veuillez vous connecter pour accéder à l'espace d'administration.")
            return redirect('login')
        if not UserAccessPolicy.can_access_admin_archive(request.user):
            messages.error(
                request,
                "Accès refusé. L'espace 'Administration des Archives' est strictement réservé à l'Administrateur des Archives."
            )
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return _wrapped_view
