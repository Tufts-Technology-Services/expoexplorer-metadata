from io import StringIO

from django.core.management import call_command
from django.test import TestCase


class MigrationsTests(TestCase):
    def test_committed_migrations_match_the_models(self):
        output = StringIO()
        try:
            call_command('makemigrations', '--check', '--dry-run', stdout=output, stderr=output)
        except SystemExit:
            self.fail('Models have changes without a migration:\n' + output.getvalue())
