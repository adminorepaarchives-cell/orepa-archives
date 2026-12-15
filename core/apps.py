"""Configuration de l'application core.

Le module core contient les éléments transverses du projet : sécurité, audit,
notifications globales et vues utiles à l'ensemble de l'application.
"""
from django.apps import AppConfig

class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
    verbose_name = 'Core Application'
