#!/usr/bin/env python
"""Point d'entrée du projet Django OREPA-Archives.

Ce fichier est le lanceur principal de l'application : il initialise le projet Django,
charge les réglages du projet, puis exécute les commandes de gestion (runserver,
makemigrations, migrate, test, shell, etc.).

C'est la porte d'entrée standard pour démarrer ou administrer le système.
"""
import os
import sys


def main():
    """Lance le gestionnaire Django avec les paramètres du projet."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orepa_project.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
