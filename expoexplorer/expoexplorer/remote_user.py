"""
Shibboleth login.

httpd (mod_shib) authenticates the user and passes the username and email to the app in the
Shib-Remote-User and Shib-Mail request headers, and Django trusts them completely. httpd must set or
remove those headers on every request, and the app's port must only be reachable through httpd.

Replaces the Tufts fork of django-shibboleth-remoteuser. Users and their groups are managed in the
Django admin; logging in only ever adds the defaults below, never takes access away.
"""
from django.conf import settings
from django.contrib.auth.backends import RemoteUserBackend
from django.contrib.auth.middleware import PersistentRemoteUserMiddleware
from django.contrib.auth.models import Group

# What mod_shib/mod_headers send when an attribute is missing.
UNSET_VALUES = {'', '(null)'}


def shib_attribute(request, meta_key):
    value = request.META.get(meta_key, '').strip()
    return None if value in UNSET_VALUES else value


class ShibbolethRemoteUserMiddleware(PersistentRemoteUserMiddleware):
    """
    Logs in the user named in the settings.REMOTE_USER_HEADER request header. The session persists
    on requests without the header, as it did with the fork.
    """
    async_capable = False  # process_request below only filters the sync path

    @property
    def header(self):
        return settings.REMOTE_USER_HEADER

    def process_request(self, request):
        if shib_attribute(request, self.header) is None:
            request.META.pop(self.header, None)
        return super().process_request(request)


class ShibbolethRemoteUserBackend(RemoteUserBackend):
    """
    Creates users on first login. Every login makes the user staff (settings.IS_STAFF_DEFAULT), so
    students can use the admin form, adds them to settings.SHIB_DEFAULT_GROUP, and keeps their email
    in step with Shibboleth. Nothing is taken away, so roles given in the Users admin, including to
    accounts added before the person's first login, are kept.
    """

    def authenticate(self, request, remote_user):
        user = super().authenticate(request, remote_user)
        if user:
            self.apply_login_defaults(user, shib_attribute(request, settings.SHIB_MAIL_HEADER) if request else None)
        return user

    def configure_user(self, request, user, created=True):
        if created:
            user.set_unusable_password()
            user.save()
        return user

    @staticmethod
    def apply_login_defaults(user, mail):
        changed_fields = []
        if settings.IS_STAFF_DEFAULT and not user.is_staff:
            user.is_staff = True
            changed_fields.append('is_staff')
        if mail and user.email != mail:
            user.email = mail
            changed_fields.append('email')
        if changed_fields:
            user.save(update_fields=changed_fields)
        group, _ = Group.objects.get_or_create(name=settings.SHIB_DEFAULT_GROUP)
        user.groups.add(group)
