"""
Shibboleth login. httpd passes the Shib-Remote-User and Shib-Mail request headers; Django trusts them.
Roles are managed in the Django admin; logging in only adds staff, the default group and the email.
"""
from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings

from .records import create_superuser

ADMIN_INDEX = '/admin/'


def shib_headers(username, mail='jdoe@tufts.edu'):
    return {'HTTP_SHIB_REMOTE_USER': username, 'HTTP_SHIB_MAIL': mail}


class ShibbolethLoginTests(TestCase):
    def test_first_login_creates_staff_user_in_default_group(self):
        response = self.client.get(ADMIN_INDEX, **shib_headers('jdoe01', mail='Jane.Doe@tufts.edu'))

        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username='jdoe01')
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.email, 'Jane.Doe@tufts.edu')
        self.assertEqual([g.name for g in user.groups.all()], ['poster_user'])

    def test_login_keeps_groups_and_flags_set_in_admin(self):
        user = create_superuser('admin01')
        user.groups.add(Group.objects.create(name='poster_admin'))

        response = self.client.get(ADMIN_INDEX, **shib_headers('admin01'))

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_superuser)
        self.assertEqual(sorted(g.name for g in user.groups.all()), ['poster_admin', 'poster_user'])

    def test_account_created_before_first_login_gets_staff_and_default_group(self):
        """Admins give roles ahead of time by adding the user (no password) in the Users admin."""
        user = User.objects.create_user('newed01')
        user.groups.add(Group.objects.create(name='poster_editor'))

        response = self.client.get(ADMIN_INDEX, **shib_headers('newed01'))

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_staff)
        self.assertEqual(sorted(g.name for g in user.groups.all()), ['poster_editor', 'poster_user'])

    def test_login_updates_email(self):
        User.objects.create_user('jdoe01', email='old@tufts.edu', is_staff=True)

        self.client.get(ADMIN_INDEX, **shib_headers('jdoe01', mail='Jane.Doe@tufts.edu'))

        self.assertEqual(User.objects.get(username='jdoe01').email, 'Jane.Doe@tufts.edu')

    def test_login_without_mail_attribute_keeps_email(self):
        User.objects.create_user('jdoe01', email='old@tufts.edu', is_staff=True)

        response = self.client.get(ADMIN_INDEX, **shib_headers('jdoe01', mail='(null)'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.get(username='jdoe01').email, 'old@tufts.edu')

    def test_session_persists_on_requests_without_the_header(self):
        self.client.get(ADMIN_INDEX, **shib_headers('jdoe01'))

        response = self.client.get(ADMIN_INDEX)

        self.assertEqual(response.status_code, 200)

    def test_unset_placeholder_values_are_ignored(self):
        for value in ('', '(null)'):
            with self.subTest(value=value):
                response = self.client.get(ADMIN_INDEX, **shib_headers(value))

                self.assertEqual(response.status_code, 302)
                self.assertFalse(User.objects.exists())

    def test_wsgi_remote_user_is_ignored_by_default(self):
        response = self.client.get(ADMIN_INDEX, REMOTE_USER='jdoe01')

        self.assertEqual(response.status_code, 302)
        self.assertFalse(User.objects.exists())

    @override_settings(REMOTE_USER_HEADER='REMOTE_USER')
    def test_header_is_configurable(self):
        response = self.client.get(ADMIN_INDEX, REMOTE_USER='jdoe01')

        self.assertEqual(response.status_code, 200)

    @override_settings(SHIB_DEFAULT_GROUP='poster_editor', IS_STAFF_DEFAULT=False)
    def test_default_group_and_staff_flag_come_from_settings(self):
        self.client.get(ADMIN_INDEX, **shib_headers('jdoe01'))

        user = User.objects.get(username='jdoe01')
        self.assertFalse(user.is_staff)
        self.assertEqual([g.name for g in user.groups.all()], ['poster_editor'])
