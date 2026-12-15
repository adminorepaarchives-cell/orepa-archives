from urllib.parse import urlparse

from django.conf import settings
from django.utils.http import url_has_allowed_host_and_scheme


class SecurityPolicy:
    """Règles de sécurité transverses pour le projet.

    Les redirections ouvertes sont un risque classique : un attaquant peut forcer un
    utilisateur à aller vers un site externe malveillant. Cette politique vérifie que
    la destination cible est bien interne au projet avant d'autoriser le transfert.
    """

    @staticmethod
    def is_safe_redirect_url(url):
        # Une URL vide ou absente est refusée pour éviter les redirections ambigües.
        if not url:
            return False

        # On autorise uniquement les URLs internes de l'application et on refuse les
        # redirections externes ambiguës.
        allowed_hosts = {host for host in settings.ALLOWED_HOSTS if host}
        return url_has_allowed_host_and_scheme(url, allowed_hosts=allowed_hosts)

    @staticmethod
    def get_safe_redirect_url(request, default_url='dashboard'):
        # Django utilise souvent le paramètre `next` pour rediriger après connexion.
        # On le vérifie pour éviter les open redirect.
        next_url = request.GET.get('next') or request.POST.get('next')
        if next_url and SecurityPolicy.is_safe_redirect_url(next_url):
            return next_url
        return default_url
