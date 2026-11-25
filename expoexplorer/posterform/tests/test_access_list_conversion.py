"""
Migration 0002 turns the Shibboleth fork's AllowedUser access list (shibboleth_* tables, present only
in existing deployments) into ordinary Django users and groups. It only adds access: roles that
admins gave in the Users admin are kept, and differences from the list are reported for review.
"""
import importlib
from io import StringIO
from unittest import mock

from django.apps import apps
from django.contrib.auth.models import Group, User
from django.db import connection
from django.test import TestCase

conversion = importlib.import_module('posterform.migrations.0002_convert_shibboleth_access_list')

SHIBBOLETH_TABLES_SQL = [
    'CREATE TABLE shibboleth_allowedgroup (id integer PRIMARY KEY, name varchar(100) NOT NULL)',
    'CREATE TABLE shibboleth_alloweduser (id integer PRIMARY KEY, username varchar(10) NOT NULL, '
    'is_staff boolean NOT NULL, is_superuser boolean NOT NULL)',
    'CREATE TABLE shibboleth_alloweduser_groups (id integer PRIMARY KEY, alloweduser_id integer NOT NULL, '
    'allowedgroup_id integer NOT NULL)',
]


def create_shibboleth_tables():
    with connection.cursor() as cursor:
        for sql in SHIBBOLETH_TABLES_SQL:
            cursor.execute(sql)


def add_allowed_user(user_id, username, group_names=(), is_staff=True, is_superuser=False):
    with connection.cursor() as cursor:
        cursor.execute('INSERT INTO shibboleth_alloweduser (id, username, is_staff, is_superuser) VALUES (%s, %s, %s, %s)',
                       [user_id, username, is_staff, is_superuser])
        for name in group_names:
            cursor.execute('SELECT id FROM shibboleth_allowedgroup WHERE name = %s', [name])
            row = cursor.fetchone()
            if row:
                group_id = row[0]
            else:
                cursor.execute('SELECT COUNT(*) FROM shibboleth_allowedgroup')
                group_id = cursor.fetchone()[0] + 1
                cursor.execute('INSERT INTO shibboleth_allowedgroup (id, name) VALUES (%s, %s)', [group_id, name])
            cursor.execute('SELECT COUNT(*) FROM shibboleth_alloweduser_groups')
            link_id = cursor.fetchone()[0] + 1
            cursor.execute('INSERT INTO shibboleth_alloweduser_groups (id, alloweduser_id, allowedgroup_id) '
                           'VALUES (%s, %s, %s)', [link_id, user_id, group_id])


def create_shibboleth_user(username, group_names=(), **flags):
    """A user created by Shibboleth login: no usable password."""
    user = User.objects.create_user(username, **flags)
    user.groups.set([Group.objects.get_or_create(name=name)[0] for name in group_names])
    return user


def run_conversion():
    output = StringIO()
    with mock.patch('sys.stdout', output):
        conversion.convert_access_list(apps, None)
    return output.getvalue()


def group_names(username):
    return sorted(User.objects.get(username=username).groups.values_list('name', flat=True))


class AccessListConversionTests(TestCase):
    def test_without_shibboleth_tables_nothing_changes(self):
        create_shibboleth_user('jdoe01', ['poster_editor'])

        output = run_conversion()

        self.assertEqual(group_names('jdoe01'), ['poster_editor'])
        self.assertIn('no AllowedUser access list', output)

    def test_listed_user_gets_flags_and_groups_from_the_list(self):
        create_shibboleth_tables()
        add_allowed_user(1, 'admin01', ['poster_admin'], is_superuser=True)
        create_shibboleth_user('admin01')

        output = run_conversion()

        user = User.objects.get(username='admin01')
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertEqual(group_names('admin01'), ['poster_admin', 'poster_user'])
        self.assertIn('admin01', output)

    def test_groups_given_in_the_admin_are_kept_and_reported(self):
        create_shibboleth_tables()
        add_allowed_user(1, 'admin01', ['poster_admin'])
        create_shibboleth_user('admin01', ['poster_user', 'poster_editor'])
        create_shibboleth_user('jdoe01', ['poster_user', 'poster_editor'])

        output = run_conversion()

        self.assertEqual(group_names('admin01'), ['poster_admin', 'poster_editor', 'poster_user'])
        self.assertEqual(group_names('jdoe01'), ['poster_editor', 'poster_user'])
        self.assertIn("jdoe01: keeps ['poster_editor'], which the access list doesn't give", output)

    def test_superuser_not_given_by_the_list_is_kept_and_reported(self):
        create_shibboleth_tables()
        add_allowed_user(1, 'admin01', is_superuser=False)
        create_shibboleth_user('admin01', is_superuser=True, is_staff=True)

        output = run_conversion()

        self.assertTrue(User.objects.get(username='admin01').is_superuser)
        self.assertIn('admin01: keeps superuser, which the access list doesn\'t give', output)

    def test_shibboleth_user_gets_staff_and_the_default_group(self):
        create_shibboleth_tables()
        create_shibboleth_user('jdoe01')

        run_conversion()

        self.assertTrue(User.objects.get(username='jdoe01').is_staff)
        self.assertEqual(group_names('jdoe01'), ['poster_user'])

    def test_placeholder_account_is_skipped(self):
        create_shibboleth_tables()
        create_shibboleth_user('(null)')

        output = run_conversion()

        self.assertFalse(User.objects.get(username='(null)').is_staff)
        self.assertEqual(group_names('(null)'), [])
        self.assertIn('(null): skipped', output)

    def test_accounts_with_passwords_are_left_alone(self):
        create_shibboleth_tables()
        local = User.objects.create_user('localadmin', password='s3cret-pass', is_superuser=True)
        local.groups.add(Group.objects.create(name='poster_editor'))

        run_conversion()

        self.assertEqual(group_names('localadmin'), ['poster_editor'])

    def test_listed_username_without_account_gets_one(self):
        create_shibboleth_tables()
        add_allowed_user(1, 'newadm01', ['poster_editor'])

        run_conversion()

        user = User.objects.get(username='newadm01')
        self.assertTrue(user.is_staff)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(group_names('newadm01'), ['poster_editor', 'poster_user'])

    def test_running_twice_changes_nothing_more(self):
        create_shibboleth_tables()
        add_allowed_user(1, 'admin01', ['poster_admin'], is_superuser=True)
        create_shibboleth_user('admin01')

        run_conversion()
        output = run_conversion()

        self.assertEqual(group_names('admin01'), ['poster_admin', 'poster_user'])
        self.assertIn('no changes', output)
