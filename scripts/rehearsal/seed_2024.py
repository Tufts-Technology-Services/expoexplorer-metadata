"""
State added by the 2024 production app (Django 4.2.14): the AllowedUser access list, the posterform
migration record that has no file, and a snapshot of the metadata JSON that ExpoExplorer reads.
Run with manage.py shell; SNAPSHOT_PATH names the snapshot file.
"""
import os

from django.db.migrations.recorder import MigrationRecorder
from django.test import Client
from shibboleth.models import AllowedGroup, AllowedUser

admin_group = AllowedGroup.objects.create(name='poster_admin')
editor_group = AllowedGroup.objects.create(name='poster_editor')
AllowedUser.objects.create(username='admin01', is_superuser=True).groups.set([admin_group])
AllowedUser.objects.create(username='editor01').groups.set([editor_group])
AllowedUser.objects.create(username='newadm01', is_superuser=True).groups.set([admin_group])  # never logged in

MigrationRecorder(__import__('django.db', fromlist=['connection']).connection).record_applied(
    'posterform', '0002_auto_20190506_2149')

response = Client().get('/posters/api/metadata')
assert response.status_code == 200, response.status_code
with open(os.environ['SNAPSHOT_PATH'], 'wb') as snapshot:
    snapshot.write(response.content)
print('seeded 2024 data and saved the metadata snapshot')
