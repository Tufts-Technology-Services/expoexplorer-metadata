#!/usr/bin/env bash
# Rehearse the Django 6 upgrade against a database built the way production's was:
#
#   2019  Django 2.1 (Python 3.8), code at 6ac4d63 (what the host ran until 2024), production's own posterform migrations 0001-0007
#         and the Tufts Shibboleth fork; constance values pickled in the old constance_config table.
#   2024  Django 4.2.14 (Python 3.9), the code from the production host (694c005): migrates auth and
#         constance as production did, adds the AllowedUser access list and the posterform migration
#         record that has no file, and snapshots /posters/api/metadata.
#   2024 again, on a copy of the database (after the move to PostgreSQL 16 when NEW_DB_PORT is set):
#         check_2024_on_new_server.py, because production upgrades PostgreSQL before the app.
#   new   This checkout (Django 6.1): adopt_posterform_migrations, migrate, then verify_upgrade.py.
#
# Usage (from the repository root, uv on PATH):
#   scripts/rehearse_upgrade.sh                  # SQLite in a temporary directory
#   DB_HOST=localhost DB_PORT=5432 DB_NAME=posters DB_USER=postgres DB_PASSWD=postgres \
#       scripts/rehearse_upgrade.sh              # an empty PostgreSQL database
#   ... NEW_DB_PORT=5433 scripts/rehearse_upgrade.sh
#       # as in CI and the runbook: 2019/2024 on PostgreSQL 13 (DB_PORT), then pg_dump/pg_restore
#       # into an empty database of the same name on PostgreSQL 16 (NEW_DB_PORT) for the upgrade.
#       # PG_DUMP and PG_RESTORE override the client commands; they must come from PostgreSQL 16
#       # (newer pg_dump writes settings, such as transaction_timeout, that 16 rejects).
set -euo pipefail

REPO=$(git rev-parse --show-toplevel)
WORK=$(mktemp -d "${TMPDIR:-/tmp}/rehearsal.XXXXXX")
FORK="https://github.com/Tufts-Technology-Services/django-shibboleth-remoteuser/archive/f533a86b8056f836d75b807961bf89d486c7e0e7.tar.gz"
echo "rehearsal working directory: $WORK"

export SECRET_KEY=rehearsal ALLOWED_HOSTS='testserver;localhost' CSRF_TRUSTED='https://localhost' \
    SHIB_LOGIN_URL=/Shibboleth.sso/Login LOG_PATH="$WORK/app.log" POSTER_ROOT="$WORK/media/" \
    SNAPSHOT_PATH="$WORK/metadata-2024.json"
export DB_NAME=${DB_NAME:-posters} DB_USER=${DB_USER:-posteradmin} DB_PASSWD=${DB_PASSWD:-unused}
mkdir -p "$WORK/media"
if [ -z "${DB_HOST:-}" ]; then
    export REHEARSAL_SQLITE="$WORK/posters.sqlite3"
    LEGACY_DJANGO=2.1.15   # 2.1.3 cannot migrate on SQLite >= 3.26; production used it on PostgreSQL
    PG_DRIVER=()
else
    LEGACY_DJANGO=2.1.3
    PG_DRIVER=(psycopg2-binary==2.8.6)
fi

# These commit ids changed when the history was rewritten on 2026-11-25 to remove two data files.
PRODUCTION_2019=6ac4d63
PRODUCTION_2024=694c005

checkout() {  # checkout <commit> <dir>: the expoexplorer project directory as of <commit>
    if ! git -C "$REPO" cat-file -e "$1^{commit}" 2>/dev/null; then
        echo "commit $1 is not in this clone (CI needs fetch-depth: 0); update the ids at the top of $0" >&2
        exit 1
    fi
    mkdir -p "$2"
    git -C "$REPO" archive "$1" expoexplorer | tar -x -C "$2"
    cp "$REPO/scripts/rehearsal/production_settings.py" "$2/expoexplorer/expoexplorer/rehearsal_settings.py"
}

shibboleth_migrations() {  # the fork ships none; production generated 0001 in 2019
    "$1/bin/python" -c 'import os, shibboleth; print(os.path.dirname(shibboleth.__file__))'
}

echo "== 2019: Django $LEGACY_DJANGO"
checkout "$PRODUCTION_2019" "$WORK/2019"
mkdir -p "$WORK/2019/expoexplorer/posterform/migrations"
cp "$REPO"/scripts/rehearsal/production_migrations/*.py "$WORK/2019/expoexplorer/posterform/migrations/"
uv venv -q -p 3.8 "$WORK/venv-2019"
uv pip install -q -p "$WORK/venv-2019" "Django==$LEGACY_DJANGO" django-constance==2.3.1 django-picklefield==1.0.0 \
    django-grappelli==2.12.1 django-rq==2.4.0 rq==1.7.0 redis==3.5.0 pysolr==3.7.0 requests==2.20.1 \
    python-dotenv==0.15.0 'setuptools<70' "$FORK" ${PG_DRIVER[@]+"${PG_DRIVER[@]}"}
(
    cd "$WORK/2019/expoexplorer"
    export DJANGO_SETTINGS_MODULE=expoexplorer.rehearsal_settings
    "$WORK/venv-2019/bin/python" manage.py makemigrations shibboleth -v 0
    "$WORK/venv-2019/bin/python" manage.py migrate -v 0
    "$WORK/venv-2019/bin/python" manage.py shell -c "exec(open('$REPO/scripts/rehearsal/seed_2019.py').read(), {})"
)

echo "== 2024: Django 4.2.14"
checkout "$PRODUCTION_2024" "$WORK/2024"
cp -R "$WORK/2019/expoexplorer/posterform/migrations" "$WORK/2024/expoexplorer/posterform/"
uv venv -q -p 3.9 "$WORK/venv-2024"
uv pip install -q -p "$WORK/venv-2024" Django==4.2.14 django-constance==3.1.0 django-picklefield==3.2 \
    django-grappelli==4.0.1 django-rq==2.4.0 rq==1.7.0 redis==3.5.0 pysolr==3.7.0 requests==2.20.1 \
    urllib3==1.24.3 idna==2.7 python-dotenv==0.15.0 'setuptools<70' "$FORK" ${PG_DRIVER[@]+"${PG_DRIVER[@]}"}
cp -R "$(shibboleth_migrations "$WORK/venv-2019")/migrations" "$(shibboleth_migrations "$WORK/venv-2024")/"
(
    cd "$WORK/2024/expoexplorer"
    export DJANGO_SETTINGS_MODULE=expoexplorer.rehearsal_settings
    "$WORK/venv-2024/bin/python" manage.py migrate -v 0
    "$WORK/venv-2024/bin/python" manage.py shell -c "exec(open('$REPO/scripts/rehearsal/seed_2024.py').read(), {})"
)

if [ -n "${NEW_DB_PORT:-}" ]; then
    echo "== moving the database to the server on port $NEW_DB_PORT"
    read -r -a pg_dump_command <<< "${PG_DUMP:-pg_dump}"
    read -r -a pg_restore_command <<< "${PG_RESTORE:-pg_restore}"
    export PGPASSWORD="$DB_PASSWD"
    "${pg_dump_command[@]}" -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -Fc --no-owner "$DB_NAME" > "$WORK/posters.dump"
    "${pg_restore_command[@]}" -h "${NEW_DB_HOST:-$DB_HOST}" -p "$NEW_DB_PORT" -U "$DB_USER" --no-owner \
        --exit-on-error -d "$DB_NAME" < "$WORK/posters.dump"
    export DB_HOST="${NEW_DB_HOST:-$DB_HOST}" DB_PORT="$NEW_DB_PORT"
fi

# Runbook step 3 moves production to PostgreSQL 16 days before the new app, so check that the 2024
# app works on the new server too. It runs on a copy, because it writes rows (a login, a constance
# value) that the Django 6.1 checks below must not see.
if [ -n "${NEW_DB_PORT:-}" ] || [ -n "${REHEARSAL_SQLITE:-}" ]; then
    echo "== 2024: Django 4.2.14 on the new server, using a copy of the database"
    (
        if [ -n "${NEW_DB_PORT:-}" ]; then
            export DB_NAME="${DB_NAME}_old_app" EXPECT_PG_MAJOR=16
            "$WORK/venv-2024/bin/python" - <<'EOF'
import os, psycopg2
connection = psycopg2.connect(host=os.environ['DB_HOST'], port=os.environ['DB_PORT'], dbname='postgres',
                              user=os.environ['DB_USER'], password=os.environ['DB_PASSWD'])
connection.autocommit = True
connection.cursor().execute('CREATE DATABASE "%s"' % os.environ['DB_NAME'])
EOF
            "${pg_restore_command[@]}" -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" --no-owner \
                --exit-on-error -d "$DB_NAME" < "$WORK/posters.dump"
        else
            cp "$REHEARSAL_SQLITE" "$WORK/old-app.sqlite3"
            export REHEARSAL_SQLITE="$WORK/old-app.sqlite3"
        fi
        cd "$WORK/2024/expoexplorer"
        export DJANGO_SETTINGS_MODULE=expoexplorer.rehearsal_settings
        "$WORK/venv-2024/bin/python" manage.py shell -c \
            "exec(open('$REPO/scripts/rehearsal/check_2024_on_new_server.py').read(), {})"
    )
fi

echo "== new: Django 6.1"
(
    cd "$REPO/expoexplorer"
    export DJANGO_SETTINGS_MODULE=expoexplorer.settings_test SQLITE_PATH="${REHEARSAL_SQLITE:-}"
    uv run --frozen python manage.py adopt_posterform_migrations
    uv run --frozen python manage.py migrate
    uv run --frozen python manage.py migrate --check
    uv run --frozen python manage.py makemigrations --check --dry-run
    uv run --frozen python manage.py shell -c "exec(open('$REPO/scripts/rehearsal/verify_upgrade.py').read(), {})"
)
