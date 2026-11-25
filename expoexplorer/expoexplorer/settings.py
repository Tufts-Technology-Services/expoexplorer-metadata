"""
Django settings for the ExpoExplorer poster metadata app.

All deployment-specific values come from environment variables (see posterform.env.example).
For local development they can also be put in expoexplorer/posterform.env.

https://docs.djangoproject.com/en/6.1/ref/settings/
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(dotenv_path=BASE_DIR / 'posterform.env')

required_env = ['SECRET_KEY', 'ALLOWED_HOSTS', 'DB_NAME', 'DB_USER', 'DB_PASSWD', 'SHIB_LOGIN_URL', 'POSTER_ROOT']
missing_env = [name for name in required_env if name not in os.environ]
if missing_env:
    raise Exception(f'environment variables {required_env} are all required; missing {missing_env}.')


def env_list(name, default=''):
    """Split a semicolon-separated environment variable into a list, dropping empty items."""
    return [item.strip() for item in os.environ.get(name, default).split(';') if item.strip()]


SECRET_KEY = os.environ['SECRET_KEY']

DEBUG = os.environ.get('DEBUG', 'false').lower() == 'true'

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS')
# CSRF_TRUSTED is the name the production env file has used.
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS') or env_list('CSRF_TRUSTED')

# Requests arrive through the load balancer (which ends TLS) and httpd (which authenticates with
# Shibboleth and proxies to the app).
USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

INSTALLED_APPS = [
    'posterform.apps.PosterformConfig',
    'constance',
    'django_rq',
    'grappelli',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

MIDDLEWARE = [
    'expoexplorer.health.HealthCheckMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'expoexplorer.remote_user.ShibbolethRemoteUserMiddleware',
    'expoexplorer.middleware.RequireSuperuserMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'expoexplorer.urls'

SUPERUSER_REQUIRED_URLS = (
    '/admin/django-rq/(.*)$',
)

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'expoexplorer.wsgi.application'

# DB_HOST may be a hostname or the directory holding the PostgreSQL socket (e.g. /var/run/postgresql).
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ['DB_NAME'],
        'USER': os.environ['DB_USER'],
        'PASSWORD': os.environ['DB_PASSWD'],
        'HOST': os.environ.get('DB_HOST', ''),
        'PORT': os.environ.get('DB_PORT', ''),
    }
}

# Existing tables use 32-bit integer keys. Django 6 defaults to BigAutoField, which would
# otherwise generate migrations that rewrite every table.
DEFAULT_AUTO_FIELD = 'django.db.models.AutoField'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

AUTHENTICATION_BACKENDS = [
    'expoexplorer.remote_user.ShibbolethRemoteUserBackend',
    'django.contrib.auth.backends.ModelBackend',
]

# Shibboleth. httpd passes the user's attributes in the Shib-Remote-User and Shib-Mail request
# headers; it must overwrite them on every request (see expoexplorer/remote_user.py).
LOGIN_URL = os.environ['SHIB_LOGIN_URL']
REMOTE_USER_HEADER = os.environ.get('REMOTE_USER_HEADER', 'HTTP_SHIB_REMOTE_USER')
SHIB_MAIL_HEADER = os.environ.get('SHIB_MAIL_HEADER', 'HTTP_SHIB_MAIL')
# Users created on first Shibboleth login (students) get these.
IS_STAFF_DEFAULT = True
SHIB_DEFAULT_GROUP = 'poster_user'

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

GRAPPELLI_ADMIN_TITLE = 'Expo Explorer'

# Logs go to the console (container log); set LOG_PATH to also write a file.
LOG_PATH = os.environ.get('LOG_PATH', '')
LOG_HANDLERS = ['console', 'file'] if LOG_PATH else ['console']
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'root': {'level': 'INFO', 'handlers': LOG_HANDLERS},
    'handlers': {
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'app',
        },
        **({'file': {
            'level': 'DEBUG',
            'class': 'logging.FileHandler',
            'filename': LOG_PATH,
            'formatter': 'app',
        }} if LOG_PATH else {}),
    },
    'loggers': {
        'django': {'handlers': LOG_HANDLERS, 'level': 'INFO', 'propagate': False},
    },
    'formatters': {
        'app': {
            'format': '%(asctime)s [%(levelname)-8s] (%(module)s.%(funcName)s) %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
    },
}

# Static files are served by WhiteNoise from the container; media (posters and thumbnails)
# are served by httpd straight from POSTER_ROOT.
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'static'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}

MEDIA_URL = '/media/'
MEDIA_ROOT = os.environ['POSTER_ROOT']

FILE_UPLOAD_PERMISSIONS = 0o664

THUMBNAILS_SUPPORTED_SIZES = (300, 1500,)

# constance
CONSTANCE_BACKEND = 'constance.backends.database.DatabaseBackend'

# todo: refactor to remove constance, move to environment variables where appropriate
CONSTANCE_CONFIG = {
    'BASE_THUMB_PATH': ('thumbs/', 'local path to thumbnails', str),
    'GEONAMES_API_KEY': ('data_lab', 'Geonames api key (username)', str),
    'GEONAMES_NAME_SEARCH_URL': ('http://api.geonames.org/search', 'URL to Geonames name search api', str),
    'GEONAMES_ID_SEARCH_URL': ('http://api.geonames.org/getJSON', 'URL to Geonames id search api', str),
    'EARLIEST_VALID_YEAR': (2007, 'earliest valid year for a poster in the system', int),
    'SOLR_URL': ('http://localhost:8983/solr/posters', 'solr index url', str),
    'SOLR_USER': ('', 'solr user name', str),
    'SOLR_PASSWD': ('', 'solr password', str),
    'BASE_MEDIA_URL': ('https://datalab-projects.it.tufts.edu/media/',
                       'base url for media. used for solr index. trailing slash required.')
}

CONSTANCE_CONFIG_FIELDSETS = {
    'Thumbnail Conversion Options': ('BASE_THUMB_PATH',),
    'Solr': ('SOLR_URL', 'SOLR_USER', 'SOLR_PASSWD', 'BASE_MEDIA_URL',),
    'Geonames': ('GEONAMES_NAME_SEARCH_URL', 'GEONAMES_ID_SEARCH_URL', 'GEONAMES_API_KEY',),
    'Misc': ('EARLIEST_VALID_YEAR',),
}

# django-rq
REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
RQ_QUEUES = {
    'thumbnail': {'URL': REDIS_URL},
    'reindex': {'URL': REDIS_URL},
    'missing_thumbnails': {'URL': REDIS_URL},
}
# django-rq 4 would otherwise add its dashboard to the admin, where every staff user (all
# students) could reach it. The dashboard stays at admin/django-rq/, limited to superusers.
RQ_SHOW_ADMIN_LINK = False
