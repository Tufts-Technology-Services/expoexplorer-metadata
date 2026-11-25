"""
Shibboleth login in production: httpd passes Shib-Remote-User, Shib-Mail and Shib-Display-Name
request headers; InjectShibAttributesMiddleware copies them into request.META and the Tufts fork of
django-shibboleth-remoteuser logs the user in. On each new session the fork makes the user staff,
applies the AllowedUser access list and removes any other groups.
"""
from django.contrib.auth.models import Group, User
from django.test import TestCase
from shibboleth.models import AllowedGroup, AllowedUser

from .records import create_superuser

ADMIN_INDEX = '/admin/'


def shib_headers(username, mail='jdoe@tufts.edu', display_name=''):
    return {'HTTP_SHIB_REMOTE_USER': username, 'HTTP_SHIB_MAIL': mail, 'HTTP_SHIB_DISPLAY_NAME': display_name}


def add_allowed_user(username, group_names=(), is_staff=True, is_superuser=False):
    allowed = AllowedUser.objects.create(username=username, is_staff=is_staff, is_superuser=is_superuser)
    allowed.groups.set([AllowedGroup.objects.create(name=name) for name in group_names])
    return allowed


class ShibbolethLoginTests(TestCase):
    def test_first_login_fails_and_the_retry_succeeds(self):
        """Production bug: the fork calls configure_user(user), which Django 4.2 rejects, after creating the user."""
        with self.assertRaisesMessage(TypeError, "configure_user() missing 1 required positional argument"):
            self.client.get(ADMIN_INDEX, **shib_headers('jdoe01', mail='Jane.Doe@tufts.edu'))

        response = self.client.get(ADMIN_INDEX, **shib_headers('jdoe01', mail='Jane.Doe@tufts.edu'))

        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username='jdoe01')
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.email, 'Jane.Doe@tufts.edu')
        self.assertEqual([g.name for g in user.groups.all()], ['poster_user'])

    def test_existing_user_without_mail_attribute_fails(self):
        """Production bug: with no Shib-Mail there are no attributes to compare and min([]) raises."""
        User.objects.create_user('jdoe01')

        with self.assertRaises(ValueError):
            self.client.get(ADMIN_INDEX, **shib_headers('jdoe01', mail=''))

    def test_allowed_user_gets_flags_and_groups_from_access_list(self):
        add_allowed_user('admin01', ['poster_admin'], is_superuser=True)
        User.objects.create_user('admin01')

        self.client.get(ADMIN_INDEX, **shib_headers('admin01'))

        user = User.objects.get(username='admin01')
        self.assertTrue(user.is_superuser)
        self.assertEqual(sorted(g.name for g in user.groups.all()), ['poster_admin', 'poster_user'])

    def test_login_removes_groups_not_on_access_list(self):
        user = User.objects.create_user('jdoe01')
        user.groups.add(Group.objects.create(name='poster_editor'))

        self.client.get(ADMIN_INDEX, **shib_headers('jdoe01'))

        self.assertEqual([g.name for g in user.groups.all()], ['poster_user'])

    def test_access_list_can_revoke_superuser(self):
        create_superuser('admin01')
        add_allowed_user('admin01', is_superuser=False)

        self.client.get(ADMIN_INDEX, **shib_headers('admin01'))

        self.assertFalse(User.objects.get(username='admin01').is_superuser)

    def test_superuser_not_on_access_list_stays_superuser(self):
        create_superuser('admin01')

        self.client.get(ADMIN_INDEX, **shib_headers('admin01'))

        self.assertTrue(User.objects.get(username='admin01').is_superuser)

    def test_session_persists_on_requests_without_the_header(self):
        User.objects.create_user('jdoe01')
        self.client.get(ADMIN_INDEX, **shib_headers('jdoe01'))

        response = self.client.get(ADMIN_INDEX)

        self.assertEqual(response.status_code, 200)

    def test_unset_placeholder_values_are_ignored(self):
        for value in ('', '(null)'):
            with self.subTest(value=value):
                response = self.client.get(ADMIN_INDEX, **shib_headers(value))

                self.assertEqual(response.status_code, 302)
                self.assertFalse(User.objects.exists())
