"""
Settings for running the test suite: ``python manage.py test --settings=expoexplorer.settings_test``.

Fills in the environment variables that settings.py requires, then uses SQLite unless
DB_HOST is set (CI sets DB_HOST to run the suite against PostgreSQL).
"""
import os
import tempfile

_test_env = {
    'SECRET_KEY': 'test-secret-key-not-for-production',
    'ALLOWED_HOSTS': 'testserver;localhost',
    'DB_NAME': 'expoexplorer_test',
    'DB_USER': 'postgres',
    'DB_PASSWD': 'postgres',
    'SHIB_LOGIN_URL': '/Shibboleth.sso/Login',
    'LOG_PATH': os.devnull,
    'CSRF_TRUSTED': 'https://testserver',
    'POSTER_ROOT': os.path.join(tempfile.gettempdir(), 'expoexplorer-test-media'),
}
for _key, _value in _test_env.items():
    os.environ.setdefault(_key, _value)

from .settings import *  # noqa: E402,F401,F403

if not os.environ.get('DB_HOST'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.environ.get('SQLITE_PATH') or os.path.join(tempfile.gettempdir(), 'expoexplorer-test.sqlite3'),
        }
    }

PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
