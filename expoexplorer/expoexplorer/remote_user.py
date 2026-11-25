"""
Shibboleth login.

httpd (mod_shib) authenticates the user and passes the username and email to the app in the
Shib-Remote-User and Shib-Mail request headers, and Django trusts them completely. httpd must set or
remove those headers on every request, and the app's port must only be reachable through httpd.

Replaces the Tufts fork of django-shibboleth-remoteuser. Users and their groups are managed in the
Django admin; logging in no longer changes anyone's flags or groups.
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
    Creates users on first login as staff in settings.SHIB_DEFAULT_GROUP, so students can use the
    admin form, and keeps their email in step with Shibboleth.
    """

    def authenticate(self, request, remote_user):
        user = super().authenticate(request, remote_user)
        mail = shib_attribute(request, settings.SHIB_MAIL_HEADER) if request else None
        if user and mail and user.email != mail:
            user.email = mail
            user.save(update_fields=['email'])
        return user

    def configure_user(self, request, user, created=True):
        if created:
            user.set_unusable_password()
            user.is_staff = settings.IS_STAFF_DEFAULT
            user.save()
            group, _ = Group.objects.get_or_create(name=settings.SHIB_DEFAULT_GROUP)
            user.groups.add(group)
        return user
