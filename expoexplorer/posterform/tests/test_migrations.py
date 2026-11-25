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

    def test_media_path_is_not_part_of_the_migrations(self):
        """POSTER_ROOT differs between deployments, so it must not end up in a migration."""
        from posterform.models import Poster
        from posterform.storage import poster_storage

        _, _, _, kwargs = Poster._meta.get_field('pdf_poster').deconstruct()

        self.assertIs(kwargs['storage'], poster_storage)
