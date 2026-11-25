"""
Settings for running the 2019 and 2024 production code during the upgrade rehearsal. Copied into
those checkouts by rehearse_upgrade.sh; points the database at the rehearsal database.
"""
import os

from expoexplorer.settings import *  # noqa: F401,F403

if os.environ.get('REHEARSAL_SQLITE'):
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': os.environ['REHEARSAL_SQLITE']}}
else:
    DATABASES['default'].update(HOST=os.environ['DB_HOST'], PORT=os.environ.get('DB_PORT', ''))  # noqa: F405
