"""
Configuration Django pour le projet OREPA-Archives (DINEPA / OREPA-Ouest).
Tous les commentaires et messages sont en français.
"""

import os
import warnings
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

ENVIRONMENT = os.environ.get('OREPA_ENV', 'development').lower()

if ENVIRONMENT == 'production' and not os.environ.get('DJANGO_SECRET_KEY'):
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be defined in production.')

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY') or get_random_secret_key()

# Mode de développement local activé pour autoriser l'accès sur localhost sans TLS.
# Sans ce réglage, Django force le HTTPS et le navigateur refuse la connexion.
DEBUG = False if ENVIRONMENT == 'production' else os.environ.get('DJANGO_DEBUG', 'False').lower() == 'true'

# Les hôtes autorisés sont limités à l'environnement local du projet.
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
ALLOWED_HOSTS = [host.strip() for host in ALLOWED_HOSTS if host.strip()]
render_hostname = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if render_hostname and render_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_hostname)

# Sécurité adaptée au développement local : on désactive le HTTPS forcé car aucun
# certificat TLS n'est installé sur ce serveur de test local.
SECURE_SSL_REDIRECT = ENVIRONMENT == 'production'
SESSION_COOKIE_SECURE = ENVIRONMENT == 'production'
CSRF_COOKIE_SECURE = ENVIRONMENT == 'production'
SECURE_HSTS_SECONDS = 31536000 if ENVIRONMENT == 'production' else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = ENVIRONMENT == 'production'
SECURE_HSTS_PRELOAD = ENVIRONMENT == 'production'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 4
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin'
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Applications du projet OREPA-Archives
    'accounts',
    'archives',
    'core',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'orepa_project.middleware.ContentSecurityPolicyMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'orepa_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.global_notifications_processor',
                'core.context_processors.orepa_contact',
            ],
        },
    },
]

WSGI_APPLICATION = 'orepa_project.wsgi.application'

# PostgreSQL est requis en production; SQLite reste réservé au développement.
USE_POSTGRESQL = os.environ.get('USE_POSTGRESQL', str(ENVIRONMENT == 'production')).lower() == 'true'
if ENVIRONMENT == 'production' and not USE_POSTGRESQL:
    raise ImproperlyConfigured('PostgreSQL est obligatoire en production; SQLite est réservé au développement.')

try:
    DB_CONN_MAX_AGE = int(os.environ.get('OREPA_DB_CONN_MAX_AGE', '60'))
except ValueError as exc:
    raise ImproperlyConfigured('OREPA_DB_CONN_MAX_AGE doit être un entier supérieur ou égal à zéro.') from exc
if DB_CONN_MAX_AGE < 0:
    raise ImproperlyConfigured('OREPA_DB_CONN_MAX_AGE doit être un entier supérieur ou égal à zéro.')

if USE_POSTGRESQL:
    database_url = os.environ.get('DATABASE_URL', '').strip()
    if database_url:
        from urllib.parse import urlsplit

        if urlsplit(database_url).scheme.lower() not in {'postgres', 'postgresql'}:
            raise ImproperlyConfigured(
                'DATABASE_URL must be a PostgreSQL URL. On Render, set it to the '
                'internal URL of your PostgreSQL database.'
            )

        import dj_database_url

        DATABASES = {
            'default': dj_database_url.parse(
                database_url,
                conn_max_age=DB_CONN_MAX_AGE,
                ssl_require=os.environ.get('PGSSLMODE', 'require') == 'require',
            )
        }
        DATABASES['default']['CONN_HEALTH_CHECKS'] = True
    else:
        required_database_settings = ('PGDATABASE', 'PGUSER', 'PGPASSWORD')
        missing_database_settings = [name for name in required_database_settings if not os.environ.get(name)]
        if missing_database_settings:
            raise ImproperlyConfigured('Missing PostgreSQL settings: ' + ', '.join(missing_database_settings))
        DATABASES = {
            'default': {
                'ENGINE': 'django.db.backends.postgresql',
                'NAME': os.environ['PGDATABASE'],
                'USER': os.environ['PGUSER'],
                'PASSWORD': os.environ['PGPASSWORD'],
                'HOST': os.environ.get('PGHOST', 'localhost'),
                'PORT': os.environ.get('PGPORT', '5432'),
                'CONN_MAX_AGE': DB_CONN_MAX_AGE,
                'CONN_HEALTH_CHECKS': True,
                'OPTIONS': {
                    'sslmode': os.environ.get('PGSSLMODE', 'require'),
                },
            }
        }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_USER_MODEL = 'accounts.Utilisateur'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'America/Port-au-Prince'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_STORAGE = os.environ.get('OREPA_MEDIA_STORAGE', 'filesystem').strip().lower()
if MEDIA_STORAGE not in {'filesystem', 's3'}:
    raise ImproperlyConfigured('OREPA_MEDIA_STORAGE doit être "filesystem" ou "s3".')
if MEDIA_STORAGE == 's3':
    s3_required_settings = ('AWS_STORAGE_BUCKET_NAME', 'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_S3_ENDPOINT_URL')
    missing_s3_settings = [name for name in s3_required_settings if not os.environ.get(name)]
    if missing_s3_settings:
        raise ImproperlyConfigured('Configuration S3 incomplète : ' + ', '.join(missing_s3_settings))
    INSTALLED_APPS.append('storages')
    STORAGES = {
        'default': {'BACKEND': 'storages.backends.s3.S3Storage'},
        'staticfiles': {
            'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'
            if ENVIRONMENT == 'production'
            else 'django.contrib.staticfiles.storage.StaticFilesStorage'
        },
    }
    AWS_STORAGE_BUCKET_NAME = os.environ['AWS_STORAGE_BUCKET_NAME']
    AWS_ACCESS_KEY_ID = os.environ['AWS_ACCESS_KEY_ID']
    AWS_SECRET_ACCESS_KEY = os.environ['AWS_SECRET_ACCESS_KEY']
    AWS_S3_ENDPOINT_URL = os.environ['AWS_S3_ENDPOINT_URL']
    AWS_S3_REGION_NAME = os.environ.get('AWS_S3_REGION_NAME', 'auto')
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = True
    AWS_S3_FILE_OVERWRITE = False
    AWS_S3_OBJECT_PARAMETERS = {'CacheControl': 'private, max-age=0, no-cache'}
    AWS_S3_VERIFY = True
    AWS_LOCATION = 'media'
elif ENVIRONMENT == 'production':
    warnings.warn(
        'OREPA_MEDIA_STORAGE=filesystem : les médias peuvent disparaître au redémarrage de Render; configurez un disque persistant ou un stockage objet.',
        RuntimeWarning,
    )
if ENVIRONMENT == 'production':
    if MEDIA_STORAGE != 's3':
        STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
        }
else:
    # En développement, éviter d’exiger un manifest collectstatic après chaque
    # ajout de fichier statique; les templates sont ainsi utilisables tout de suite.
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    }

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'orepa_cache',
        'TIMEOUT': 60 * 60,
        'OPTIONS': {'MAX_ENTRIES': 10000},
    }
}

LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/dashboard/'
LOGOUT_REDIRECT_URL = '/login/'

# Configuration de la taille maximale des téléversements et requêtes POST (Scan multi-pages & modèles volumineux)
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 5000

# Les journaux d'audit sont structurés afin de pouvoir être collectés par un SIEM
# (stdout/stderr du serveur WSGI, journald, Event Viewer ou agent cloud).
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'audit': {
            'format': '%(message)s',
        },
    },
    'handlers': {
        'audit_console': {
            'class': 'logging.StreamHandler',
            'formatter': 'audit',
        },
    },
    'loggers': {
        'orepa.audit': {
            'handlers': ['audit_console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

BACKUP_ROOT = Path(os.environ.get('OREPA_BACKUP_ROOT', BASE_DIR / 'backups'))
BACKUP_ENCRYPTION_KEY = os.environ.get('OREPA_BACKUP_ENCRYPTION_KEY', '').strip()

# En développement, la console reste le défaut si SMTP est incomplet.
# Brevo peut être utilisé en SMTP ou en API HTTPS.
EMAIL_MODE = os.environ.get(
    'OREPA_EMAIL_MODE', 'smtp' if ENVIRONMENT == 'production' else 'console'
).strip().lower()
if EMAIL_MODE == 'console':
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
    DEFAULT_FROM_EMAIL = os.environ.get(
        'DEFAULT_FROM_EMAIL', 'OREPA-Archives <notifications@orepa-archives.cc.cd>'
    ).strip()
elif EMAIL_MODE == 'smtp':
    EMAIL_HOST = os.environ.get('EMAIL_HOST', '').strip()
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
    EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '').strip()
    EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
    EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True').lower() == 'true'
    EMAIL_USE_SSL = os.environ.get('EMAIL_USE_SSL', 'False').lower() == 'true'
    DEFAULT_FROM_EMAIL = os.environ.get(
        'DEFAULT_FROM_EMAIL', 'OREPA-Archives <notifications@orepa-archives.cc.cd>'
    ).strip()
    missing_smtp_settings = not all((
        EMAIL_HOST,
        EMAIL_HOST_USER,
        EMAIL_HOST_PASSWORD,
        DEFAULT_FROM_EMAIL,
    )) or EMAIL_USE_TLS and EMAIL_USE_SSL
    if missing_smtp_settings and ENVIRONMENT == 'production':
        raise ImproperlyConfigured(
            'Configurez EMAIL_HOST, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL et un seul mode TLS/SSL pour l’envoi SMTP.'
        )
    if missing_smtp_settings:
        warnings.warn(
            'SMTP est demandé mais sa configuration est incomplète; utilisation temporaire du backend console. Configurez EMAIL_HOST_PASSWORD pour envoyer les courriels.',
            RuntimeWarning,
        )
        EMAIL_MODE = 'console'
        EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
    else:
        EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
elif EMAIL_MODE == 'api':
    EMAIL_API_URL = 'https://api.brevo.com/v3/smtp/email'
    EMAIL_API_KEY = os.environ.get('EMAIL_API_KEY', '').strip()
    DEFAULT_FROM_EMAIL = os.environ.get(
        'DEFAULT_FROM_EMAIL', ''
    ).strip()
    if not EMAIL_API_URL.startswith('https://') or not EMAIL_API_KEY or not DEFAULT_FROM_EMAIL:
        raise ImproperlyConfigured(
            'EMAIL_MODE=api exige EMAIL_API_KEY et DEFAULT_FROM_EMAIL avec '
            'une adresse vérifiée dans Brevo.'
        )
    EMAIL_BACKEND = 'accounts.email_backend.BrevoEmailBackend'
else:
    raise ImproperlyConfigured('OREPA_EMAIL_MODE doit être "smtp", "api" ou "console".')
EMAIL_TIMEOUT = 10

OREPA_ADMIN_EMAIL = os.environ.get('OREPA_ADMIN_EMAIL', 'adminarchivesorepa@gmail.com').strip()
OREPA_CONTACT_EMAIL = os.environ.get('OREPA_CONTACT_EMAIL', 'adminarchivesorepa@gmail.com').strip()
OREPA_ADDRESS = os.environ.get(
    'OREPA_ADDRESS', 'Impasse du Basilic, Delmas, Département de l’Ouest'
).strip()
RECAPTCHA_ENABLED = os.environ.get(
    'RECAPTCHA_ENABLED', 'true' if ENVIRONMENT == 'production' else 'false'
).lower() == 'true'
RECAPTCHA_SITE_KEY = os.environ.get('RECAPTCHA_SITE_KEY', '').strip()
RECAPTCHA_SECRET_KEY = os.environ.get('RECAPTCHA_SECRET_KEY', '').strip()
RECAPTCHA_ALLOWED_HOSTS = [
    host.strip().lower()
    for host in os.environ.get('RECAPTCHA_ALLOWED_HOSTS', '').split(',')
    if host.strip()
]
OREPA_TRUSTED_PROXY_CIDRS = [
    network.strip()
    for network in os.environ.get('OREPA_TRUSTED_PROXY_CIDRS', '').split(',')
    if network.strip()
]
if ENVIRONMENT == 'production' and RECAPTCHA_ENABLED and not (RECAPTCHA_SITE_KEY and RECAPTCHA_SECRET_KEY):
    raise ImproperlyConfigured('RECAPTCHA_SITE_KEY et RECAPTCHA_SECRET_KEY sont requis lorsque reCAPTCHA est activé en production.')

# Audience measurement is disabled unless a self-hosted Plausible endpoint is
# configured. Its public site identifier is not a secret; no private API key is
# ever sent to the browser.
ANALYTICS_SCRIPT_URL = os.environ.get('OREPA_ANALYTICS_SCRIPT_URL', '').strip()
ANALYTICS_DOMAIN = os.environ.get('OREPA_ANALYTICS_DOMAIN', '').strip()
if ANALYTICS_SCRIPT_URL and not ANALYTICS_SCRIPT_URL.startswith('https://'):
    raise ImproperlyConfigured('OREPA_ANALYTICS_SCRIPT_URL must use HTTPS.')
