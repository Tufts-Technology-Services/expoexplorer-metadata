from django.conf import settings
from django.http import HttpResponseRedirect
from django.core.exceptions import PermissionDenied

import re


class RequireSuperuserMiddleware(object):
    def __init__(self, get_response):
        self.get_response = get_response
        self.urls = tuple([re.compile(url) for url in settings.SUPERUSER_REQUIRED_URLS])
        self.require_login_path = getattr(settings, 'LOGIN_URL', 'posterform/admin/login/')

    def __call__(self, request):
        # Code to be executed for each request before
        # the view (and later middleware) are called.

        for url in self.urls:
            if url.match(request.path):
                if not request.user.is_authenticated:
                    return HttpResponseRedirect('%s?next=%s' % (self.require_login_path, request.path))
                elif not request.user.is_superuser:
                    raise PermissionDenied

        response = self.get_response(request)

        # Code to be executed for each request/response after
        # the view is called.
        return response
