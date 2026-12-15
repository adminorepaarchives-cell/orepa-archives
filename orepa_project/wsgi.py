"""Module WSGI pour déployer le projet dans un serveur web compatible WSGI.

Ce fichier est utilisé par les environnements de production pour interfacer Django
avec un serveur HTTP comme Gunicorn, uWSGI ou un environnement de déploiement.
Il ne contient pas la logique métier, seulement l'activation de l'application Django.
"""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orepa_project.settings')
application = get_wsgi_application()
