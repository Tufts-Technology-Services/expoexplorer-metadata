"""
Django settings for the ExpoExplorer poster metadata app.

Deployment-specific values come from environment variables, or from expoexplorer/posterform.env
(see posterform.env.example).

https://docs.djangoproject.com/en/6.1/ref/settings/
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(dotenv_path=BASE_DIR / 'posterform.env')

required_env = ['SECRET_KEY', 'ALLOWED_HOSTS', 'DB_NAME', 'DB_USER', 'DB_PASSWD', 'SHIB_LOGIN_URL', 'LOG_PATH',
                'POSTER_ROOT']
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

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ['DB_NAME'],
        'USER': os.environ['DB_USER'],
        'PASSWORD': os.environ['DB_PASSWD'],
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

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'root': {'level': 'INFO', 'handlers': ['file']},
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': os.environ['LOG_PATH'],
            'formatter': 'app',
        },
    },
    'loggers': {
        'django': {'handlers': ['file'], 'level': 'INFO', 'propagate': False},
    },
    'formatters': {
        'app': {
            'format': '%(asctime)s [%(levelname)-8s] (%(module)s.%(funcName)s) %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
    },
}

# httpd serves static files from STATIC_ROOT and media (posters, thumbnails) from POSTER_ROOT.
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'static'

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
RQ_QUEUES = {
    'thumbnail': {'HOST': 'localhost', 'PORT': 6379, 'DB': 0},
    'reindex': {'HOST': 'localhost', 'PORT': 6379, 'DB': 0},
    'missing_thumbnails': {'HOST': 'localhost', 'PORT': 6379, 'DB': 0},
}
# django-rq 4 would otherwise add its dashboard to the admin, where every staff user (all
# students) could reach it. The dashboard stays at admin/django-rq/, limited to superusers.
RQ_SHOW_ADMIN_LINK = False
