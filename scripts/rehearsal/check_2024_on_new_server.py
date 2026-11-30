"""
The 2024 production app (Django 4.2.14, psycopg2-binary 2.8.6) on the database server the upgrade
moves to. Runbook step 3 upgrades PostgreSQL days before the app, so the old app must keep working on
PostgreSQL 16. Run with manage.py shell against a throwaway copy of the database: the login below
writes rows that the Django 6.1 checks must not see.

SNAPSHOT_PATH names the 2024 metadata snapshot; EXPECT_PG_MAJOR (optional) the server's major version.
"""
import json
import os

from constance import config
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.db import connection
from django.test import Client

failures = []


def check(condition, message):
    print(('ok    ' if condition else 'FAIL  ') + message)
    if not condition:
        failures.append(message)


connection.ensure_connection()
if os.environ.get('EXPECT_PG_MAJOR'):
    import psycopg2

    major = connection.pg_version // 10000
    check(major == int(os.environ['EXPECT_PG_MAJOR']),
          f'server is PostgreSQL {connection.pg_version}; psycopg2 {psycopg2.__version__}, libpq {psycopg2.__libpq_version__}')


def comparable(docs):
    """As in verify_upgrade.py: drop the per-request child ids and sort what has no stable order."""
    for doc in docs:
        if doc is None:
            continue
        for child in doc.get('_childDocuments_', []):
            child.pop('id', None)
        doc['_childDocuments_'] = sorted(doc.get('_childDocuments_', []), key=lambda child: json.dumps(child, sort_keys=True))
        for key, value in doc.items():
            if key.endswith('_ss') and isinstance(value, list):
                doc[key] = sorted(value)
    return docs


with open(os.environ['SNAPSHOT_PATH']) as snapshot:
    before = comparable(json.load(snapshot))
response = Client(HTTP_HOST='localhost').get('/posters/api/metadata')
check(response.status_code == 200 and comparable(json.loads(response.content)) == before,
      f'ExpoExplorer metadata JSON unchanged ({response.status_code})')

# A Shibboleth login through the 2024 middleware and fork: writes the user, its groups and a session.
sessions_before = Session.objects.count()
login = Client(HTTP_HOST='localhost').get('/admin/', HTTP_SHIB_REMOTE_USER='admin01', HTTP_SHIB_MAIL='a@tufts.edu')
check(login.status_code == 200, f'Shibboleth login to the admin works ({login.status_code})')
check(User.objects.filter(username='admin01', last_login__isnull=False).exists(), 'last_login written')
check(Session.objects.count() > sessions_before, 'session written')

# constance keeps pickled values in its own table.
year = config.EARLIEST_VALID_YEAR
config.EARLIEST_VALID_YEAR = year + 1
check(config.EARLIEST_VALID_YEAR == year + 1, 'constance value written and read back')
config.EARLIEST_VALID_YEAR = year

if failures:
    raise SystemExit(f'{len(failures)} checks of the 2024 app failed')
print('the 2024 app works on this database server')
