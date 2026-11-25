from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder

from posterform.migration_adoption import APP_LABEL, BASELINE_MIGRATION, compare_schema


class Command(BaseCommand):
    help = (
        'Replace the locally generated posterform migration records of an existing deployment with '
        'the committed migrations, after checking that the live schema matches them. Run before '
        '"migrate". Safe to run repeatedly; changes nothing if the schema does not match.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Report what would change without changing it.')

    def handle(self, *args, dry_run=False, **options):
        loader = MigrationLoader(connection)
        committed = {name for app, name in loader.disk_migrations if app == APP_LABEL}
        recorder = MigrationRecorder(connection)
        recorded = {name for app, name in recorder.applied_migrations() if app == APP_LABEL}

        baseline_models = self.models_at(loader, BASELINE_MIGRATION)
        existing_tables = set(connection.introspection.table_names())
        if not any(model._meta.db_table in existing_tables for model in baseline_models):
            if recorded:
                raise CommandError(f'{APP_LABEL} migrations are recorded as applied ({", ".join(sorted(recorded))}) '
                                   'but its tables are missing. Restore the database before upgrading.')
            self.stdout.write(f'No {APP_LABEL} tables found; nothing to adopt. "migrate" will create them.')
            return

        if recorded and recorded <= committed:
            latest = max(recorded)
            self.check_schema(self.models_at(loader, latest), latest, 'The recorded migrations')
            self.stdout.write(f'{APP_LABEL} migrations are already tracked (latest applied: {latest}); '
                              'the schema matches.')
            return

        self.check_schema(baseline_models, BASELINE_MIGRATION, 'The existing tables')
        local_only = sorted(recorded - {BASELINE_MIGRATION})
        if dry_run:
            self.stdout.write(f'Dry run: would remove {len(local_only)} locally generated migration records '
                              f'({", ".join(local_only) or "none"}) and record {APP_LABEL} {BASELINE_MIGRATION} '
                              'as applied.')
            return

        with transaction.atomic():
            MigrationRecorder.Migration.objects.filter(app=APP_LABEL).delete()
            recorder.record_applied(APP_LABEL, BASELINE_MIGRATION)
        self.stdout.write(f'Removed {len(local_only)} locally generated migration records: '
                          f'{", ".join(local_only) or "none"}')
        self.stdout.write(f'Recorded {APP_LABEL} {BASELINE_MIGRATION} as applied.')

    @staticmethod
    def models_at(loader, migration_name):
        state = loader.project_state((APP_LABEL, migration_name))
        return list(state.apps.get_app_config(APP_LABEL).get_models(include_auto_created=True))

    def check_schema(self, models, migration_name, subject):
        comparison = compare_schema(connection, models)
        for warning in comparison.warnings:
            self.stdout.write(self.style.WARNING(f'Warning: {warning}'))
        if not comparison.matches:
            details = '\n'.join(f'  - {problem}' for problem in comparison.problems)
            raise CommandError(f'{subject} do not match {APP_LABEL} {migration_name}; nothing was changed:\n'
                               f'{details}\nFix the schema by hand (or ask for help) and run this command again.')
