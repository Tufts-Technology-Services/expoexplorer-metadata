from django.conf import settings
from django.http import HttpResponseRedirect
from django.core.exceptions import PermissionDenied

import re
import logging
import os

logger = logging.getLogger(__name__)


class InjectShibAttributesMiddleware(object):
    def __init__(self, get_response):
        self.get_response = get_response
  
    def __call__(self, request):
        #'Shib-Remote-User': 'cbarne02', 
        #'Shib-Display-Name': 'Christopher S Barnett', 
        #'Shib-Mail': 'Christopher.Barnett@tufts.edu'
        ru = request.headers.get("Shib-Remote-User", "")
        ru = ru.replace("(null)", '').strip()
        if len(ru) > 0:
            request.META['REMOTE_USER'] = ru
        mail = request.headers.get("Shib-Mail", "")
        mail = mail.replace("(null)", "").strip()
        if len(mail) > 0:
            request.META['SHIB_MAIL'] = mail
        dn = request.headers.get("Shib-Display-Name", "")
        dn = dn.replace("(null)", "").strip()
        if len(dn) > 0:
            request.META['SHIB_DISPLAY_NAME'] = dn
        return self.get_response(request)


class RequireSuperuserMiddleware(object):
    def __init__(self, get_response):
        self.get_response = get_response
        self.urls = tuple([re.compile(url) for url in settings.SUPERUSER_REQUIRED_URLS])
        self.require_login_path = getattr(settings, 'LOGIN_URL', 'admin/login/')

    def __call__(self, request):
        # Code to be executed for each request before
        # the view (and later middleware) are called.

        for url in self.urls:
            if url.match(request.path):
                if not request.user.is_authenticated:
                    return HttpResponseRedirect('%s?target=%s' % (self.require_login_path, request.path))
                elif not request.user.is_superuser:
                    raise PermissionDenied

        response = self.get_response(request)

        # Code to be executed for each request/response after
        # the view is called.
        return response
