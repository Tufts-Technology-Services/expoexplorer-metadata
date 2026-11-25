"""Checks after the upgrade (Django 6.1). Run with manage.py shell; SNAPSHOT_PATH names the 2024 snapshot."""
import json
import os

from constance import config
from django.contrib.auth.models import User
from django.db.migrations.recorder import MigrationRecorder
from django.test import Client

from posterform.models import Poster, StudentInfo

failures = []


def check(condition, message):
    print(('ok    ' if condition else 'FAIL  ') + message)
    if not condition:
        failures.append(message)


recorded = sorted(MigrationRecorder.Migration.objects.filter(app='posterform').values_list('name', flat=True))
check(recorded == ['0001_initial', '0002_convert_shibboleth_access_list'], f'posterform migration records: {recorded}')

check(Poster.objects.count() == 3 and StudentInfo.objects.count() == 3, 'posters and students kept')
check(config.SOLR_URL == 'http://solr.example.edu:8983/solr/posters', 'constance SOLR_URL kept')
check(config.SOLR_PASSWD == 'rehearsal-secret', 'constance SOLR_PASSWD kept')
check(config.EARLIEST_VALID_YEAR == 2008, 'constance EARLIEST_VALID_YEAR kept')


def roles(username):
    user = User.objects.get(username=username)
    return user.is_staff, user.is_superuser, sorted(user.groups.values_list('name', flat=True))


check(roles('admin01') == (True, True, ['poster_admin', 'poster_user']), f'admin01 roles {roles("admin01")}')
check(roles('editor01') == (True, False, ['poster_editor', 'poster_user']), f'editor01 roles {roles("editor01")}')
check(roles('student1') == (True, False, ['poster_user']), f'student1 roles {roles("student1")}')
check(roles('newadm01') == (True, True, ['poster_admin', 'poster_user']), f'newadm01 roles {roles("newadm01")}')
check(roles('localadm') == (True, True, []), f'localadm untouched {roles("localadm")}')


def without_child_ids(docs):
    """Child documents get a fresh uuid4 on every request; drop those before comparing."""
    for doc in docs:
        for child in (doc or {}).get('_childDocuments_', []):
            child.pop('id', None)
    return docs


with open(os.environ['SNAPSHOT_PATH']) as snapshot:
    before = without_child_ids(json.load(snapshot))
response = Client(HTTP_HOST='localhost').get('/posters/api/metadata')
after = without_child_ids(json.loads(response.content))
check(response.status_code == 200 and after == before, 'ExpoExplorer metadata JSON unchanged')

login = Client(HTTP_HOST='localhost').get('/admin/', HTTP_SHIB_REMOTE_USER='newstu01', HTTP_SHIB_MAIL='n@tufts.edu')
check(login.status_code == 200, f'first Shibboleth login works ({login.status_code})')

if failures:
    raise SystemExit(f'{len(failures)} rehearsal checks failed')
print('all rehearsal checks passed')
