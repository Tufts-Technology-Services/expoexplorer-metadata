#!/bin/sh
set -e

case "$1" in
    web)
        shift
        exec gunicorn expoexplorer.wsgi \
            --bind 0.0.0.0:8000 \
            --workers "${GUNICORN_WORKERS:-3}" \
            --timeout "${GUNICORN_TIMEOUT:-120}" \
            --access-logfile - \
            "$@"
        ;;
    worker)
        shift
        if [ "$#" -eq 0 ]; then
            set -- thumbnail reindex
        fi
        exec python manage.py rqworker "$@"
        ;;
    migrate)
        # Existing deployments: swap locally generated migration records for the committed ones
        # (only if the schema matches), then apply Django, constance and posterform migrations.
        python manage.py adopt_posterform_migrations
        exec python manage.py migrate --noinput
        ;;
    manage)
        shift
        exec python manage.py "$@"
        ;;
    *)
        exec "$@"
        ;;
esac
