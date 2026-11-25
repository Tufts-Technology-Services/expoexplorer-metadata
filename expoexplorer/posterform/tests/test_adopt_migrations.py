"""
Existing deployments generated their own posterform migrations (the migrations directory used to be
gitignored). adopt_posterform_migrations swaps those records for the committed migrations, but only
after checking that the live schema matches what the committed migrations describe.
"""
import copy
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.test import TransactionTestCase

from posterform.models import Course, Poster

LEGACY_MIGRATIONS = ['0001_initial', '0002_auto_20181204_1530', '0003_poster_printed']
# What production's django_migrations table records for posterform (2026-11-25). 0002_auto_20190506_2149
# has no migration file anywhere; it was applied in 2019 alongside 0001.
PRODUCTION_MIGRATIONS = ['0001_initial', '0002_auto_20190506_2113', '0002_auto_20190506_2149',
                         '0003_auto_20191217_1649', '0004_auto_20191217_1658', '0005_auto_20200504_1638',
                         '0006_auto_20210827_1559', '0007_auto_20231121_1844']


def recorded_posterform_migrations():
    return sorted(MigrationRecorder.Migration.objects.filter(app='posterform').values_list('name', flat=True))


def record_legacy_migrations(names=LEGACY_MIGRATIONS):
    MigrationRecorder.Migration.objects.filter(app='posterform').delete()
    recorder = MigrationRecorder(connection)
    for name in names:
        recorder.record_applied('posterform', name)


def run_adopt_command(*args):
    output = StringIO()
    call_command('adopt_posterform_migrations', *args, stdout=output)
    return output.getvalue()


class AdoptMigrationsTests(TransactionTestCase):
    def alter_column(self, model, field_name, **changes):
        """Change a column in the live schema; the change is undone after the test."""
        old_field = model._meta.get_field(field_name)
        new_field = copy.deepcopy(old_field)
        for attr, value in changes.items():
            setattr(new_field, attr, value)
        with connection.schema_editor() as editor:
            editor.alter_field(model, old_field, new_field)

        def restore():
            with connection.schema_editor() as editor:
                editor.alter_field(model, new_field, old_field)
        self.addCleanup(restore)

    def drop_poster_column(self, field_name):
        field = Poster._meta.get_field(field_name)
        with connection.schema_editor() as editor:
            editor.remove_field(Poster, field)

        def restore():
            with connection.schema_editor() as editor:
                editor.add_field(Poster, field)
        self.addCleanup(restore)

    def drop_poster_index(self, index_name):
        [index] = [i for i in Poster._meta.indexes if i.name == index_name]
        with connection.schema_editor() as editor:
            editor.remove_index(Poster, index)

        def restore():
            with connection.schema_editor() as editor:
                editor.add_index(Poster, index)
        self.addCleanup(restore)

    def add_poster_column(self, sql_definition):
        with connection.cursor() as cursor:
            cursor.execute(f'ALTER TABLE posterform_poster ADD COLUMN {sql_definition}')

        column = sql_definition.split()[0]

        def restore():
            with connection.cursor() as cursor:
                cursor.execute(f'ALTER TABLE posterform_poster DROP COLUMN {column}')
        self.addCleanup(restore)

    def test_replaces_locally_generated_records_with_committed_ones(self):
        record_legacy_migrations()

        output = run_adopt_command()

        self.assertEqual(recorded_posterform_migrations(), ['0001_initial'])
        self.assertIn('0002_auto_20181204_1530', output)
        self.assertIn('0003_poster_printed', output)
        self.assertIn('Recorded posterform 0001_initial as applied', output)

    def test_production_records_are_replaced(self):
        record_legacy_migrations(PRODUCTION_MIGRATIONS)

        output = run_adopt_command()

        self.assertEqual(recorded_posterform_migrations(), ['0001_initial'])
        self.assertIn('Removed 7 locally generated migration records', output)

    def test_dry_run_changes_nothing(self):
        record_legacy_migrations()

        output = run_adopt_command('--dry-run')

        self.assertEqual(recorded_posterform_migrations(), LEGACY_MIGRATIONS)
        self.assertIn('Dry run', output)

    def test_tables_without_migration_records_are_adopted(self):
        record_legacy_migrations([])

        run_adopt_command()

        self.assertEqual(recorded_posterform_migrations(), ['0001_initial'])

    def test_already_tracked_database_is_left_alone(self):
        output = run_adopt_command()

        self.assertEqual(recorded_posterform_migrations(), ['0001_initial', '0002_convert_shibboleth_access_list'])
        self.assertIn('already tracked', output)

    def test_running_twice_is_harmless(self):
        record_legacy_migrations()

        run_adopt_command()
        output = run_adopt_command()

        self.assertEqual(recorded_posterform_migrations(), ['0001_initial'])
        self.assertIn('already tracked', output)

    def test_missing_column_blocks_adoption(self):
        record_legacy_migrations()
        self.drop_poster_column('printed')

        with self.assertRaisesMessage(CommandError, 'posterform_poster: missing column printed'):
            run_adopt_command()

        self.assertEqual(recorded_posterform_migrations(), LEGACY_MIGRATIONS)

    def test_column_type_mismatch_blocks_adoption(self):
        record_legacy_migrations()
        self.alter_column(Poster, 'created_by', max_length=20)

        with self.assertRaisesMessage(CommandError, 'posterform_poster.created_by: type varchar(20), expected varchar(10)'):
            run_adopt_command()

        self.assertEqual(recorded_posterform_migrations(), LEGACY_MIGRATIONS)

    def test_nullability_mismatch_blocks_adoption(self):
        record_legacy_migrations()
        self.alter_column(Poster, 'title', null=True)

        with self.assertRaisesMessage(CommandError, 'posterform_poster.title: allows NULL, expected NOT NULL'):
            run_adopt_command()

    def test_missing_unique_constraint_blocks_adoption(self):
        record_legacy_migrations()
        self.alter_column(Course, 'name', _unique=False)

        with self.assertRaisesMessage(CommandError, 'posterform_course: no unique constraint on (name)'):
            run_adopt_command()

        self.assertEqual(recorded_posterform_migrations(), LEGACY_MIGRATIONS)


    def test_missing_index_is_only_a_warning(self):
        record_legacy_migrations()
        self.drop_poster_index('posterform__title_445b6a_idx')

        output = run_adopt_command()

        self.assertIn('Warning: posterform_poster: no index on (title)', output)
        self.assertEqual(recorded_posterform_migrations(), ['0001_initial'])

    def test_extra_column_is_only_a_warning(self):
        record_legacy_migrations()
        self.add_poster_column('legacy_notes varchar(100) NULL')

        output = run_adopt_command()

        self.assertIn('Warning: posterform_poster: extra column legacy_notes', output)
        self.assertEqual(recorded_posterform_migrations(), ['0001_initial'])

    def test_already_tracked_but_mismatched_schema_is_reported(self):
        self.drop_poster_column('printed')

        with self.assertRaisesMessage(CommandError, 'missing column printed'):
            run_adopt_command()

    def test_fresh_database_needs_nothing(self):
        record_legacy_migrations([])
        with mock.patch.object(connection.introspection, 'table_names', return_value=['django_migrations']):
            output = run_adopt_command()

        self.assertIn('nothing to adopt', output)
        self.assertEqual(recorded_posterform_migrations(), [])

    def test_records_without_tables_is_an_error(self):
        record_legacy_migrations()
        with mock.patch.object(connection.introspection, 'table_names', return_value=['django_migrations']):
            with self.assertRaisesMessage(CommandError, 'but its tables are missing'):
                run_adopt_command()
