"""
Moving existing deployments onto the committed posterform migrations.

Until the Django 6 upgrade, posterform/migrations was gitignored, so every deployment generated
its own migrations and its django_migrations table lists names that exist nowhere else. Before
those records are swapped for the committed ones, compare_schema() checks that the live tables
match what the committed migrations describe.
"""
import re
from dataclasses import dataclass, field

APP_LABEL = 'posterform'
BASELINE_MIGRATION = '0001_initial'


@dataclass
class SchemaComparison:
    problems: list = field(default_factory=list)   # differences that make the migration records untrustworthy
    warnings: list = field(default_factory=list)   # differences worth fixing, but safe to adopt with

    @property
    def matches(self):
        return not self.problems


def normalize_column_type(db_type):
    """Spell column types the same way whether they come from Django or from the database catalog."""
    normalized = re.sub(r'\s+', ' ', db_type.strip().lower())
    normalized = re.sub(r'^character varying', 'varchar', normalized)
    normalized = re.sub(r'^character\b', 'char', normalized)
    return {'serial': 'integer', 'bigserial': 'bigint', 'smallserial': 'smallint'}.get(normalized, normalized)


def live_columns(connection, cursor, table):
    """Map each column of a live table to (normalized type or None, allows NULL)."""
    if connection.vendor == 'postgresql':
        cursor.execute(
            'SELECT a.attname, format_type(a.atttypid, a.atttypmod), NOT a.attnotnull '
            'FROM pg_attribute a WHERE a.attrelid = to_regclass(%s) AND a.attnum > 0 AND NOT a.attisdropped',
            [connection.ops.quote_name(table)])
        return {name: (normalize_column_type(col_type), nullable) for name, col_type, nullable in cursor.fetchall()}
    if connection.vendor == 'sqlite':
        cursor.execute(f'PRAGMA table_info({connection.ops.quote_name(table)})')
        return {row[1]: (normalize_column_type(row[2]), not row[3]) for row in cursor.fetchall()}
    return {info.name: (None, info.null_ok) for info in connection.introspection.get_table_description(cursor, table)}


def describe_columns(columns):
    return '(' + ', '.join(columns) + ')'


def compare_model_table(connection, cursor, model, comparison):
    table = model._meta.db_table
    actual_columns = live_columns(connection, cursor, table)
    constraints = connection.introspection.get_constraints(cursor, table)

    def find_constraints(columns, **flags):
        """Names of the constraints and indexes on exactly these columns that have the given flags."""
        return [name for name, info in constraints.items()
                if info['columns'] == list(columns) and all(info.get(flag) == value for flag, value in flags.items())]

    expected_columns = set()
    for model_field in model._meta.local_fields:
        column = model_field.column
        expected_columns.add(column)
        if column not in actual_columns:
            comparison.problems.append(f'{table}: missing column {column}')
            continue

        actual_type, actual_nullable = actual_columns[column]
        expected_type = normalize_column_type(model_field.db_type(connection))
        if actual_type is not None and actual_type != expected_type:
            comparison.problems.append(f'{table}.{column}: type {actual_type}, expected {expected_type}')
        if actual_nullable != model_field.null:
            actual_null = 'allows NULL' if actual_nullable else 'is NOT NULL'
            expected_null = 'NULL' if model_field.null else 'NOT NULL'
            comparison.problems.append(f'{table}.{column}: {actual_null}, expected {expected_null}')

        if model_field.primary_key:
            if not find_constraints([column], primary_key=True):
                comparison.problems.append(f'{table}: no primary key on ({column})')
        elif model_field.unique:
            if not find_constraints([column], unique=True):
                comparison.problems.append(f'{table}: no unique constraint on ({column})')
        elif model_field.db_index and not find_constraints([column]):
            comparison.warnings.append(f'{table}: no index on ({column})')

        if model_field.remote_field and model_field.db_constraint:
            target = model_field.target_field
            expected_fk = (target.model._meta.db_table, target.column)
            if not [name for name in find_constraints([column]) if constraints[name]['foreign_key'] == expected_fk]:
                comparison.warnings.append(f'{table}: no foreign key from ({column}) to {expected_fk[0]}')

    for extra_column in sorted(set(actual_columns) - expected_columns):
        comparison.warnings.append(f'{table}: extra column {extra_column}')

    for field_names in model._meta.unique_together:
        columns = [model._meta.get_field(name).column for name in field_names]
        if not find_constraints(columns, unique=True):
            comparison.problems.append(f'{table}: no unique constraint on {describe_columns(columns)}')

    for index in model._meta.indexes:
        columns = [model._meta.get_field(name).column for name in index.fields]
        matching = find_constraints(columns, index=True)
        if not matching:
            comparison.warnings.append(f'{table}: no index on {describe_columns(columns)}')
        elif index.name not in matching:
            comparison.warnings.append(
                f'{table}: index on {describe_columns(columns)} is not named {index.name}; a later migration '
                f'that removes or renames it would fail')


def compare_schema(connection, models):
    """Compare the live tables of the given (historical) models with what those models describe."""
    comparison = SchemaComparison()
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
        for model in models:
            if model._meta.db_table not in tables:
                comparison.problems.append(f'missing table {model._meta.db_table}')
            else:
                compare_model_table(connection, cursor, model, comparison)
    return comparison
