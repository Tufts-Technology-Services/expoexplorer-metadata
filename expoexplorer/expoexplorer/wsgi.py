"""
WSGI config for expoexplorer project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/2.0/howto/deployment/wsgi/
"""

import os
from dotenv import load_dotenv
from django.core.wsgi import get_wsgi_application

load_dotenv(dotenv_path='/usr/local/djangoapps/posterform/expoexplorer-django/expoexplorer/posterform.env')
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "expoexplorer.settings")

application = get_wsgi_application()
