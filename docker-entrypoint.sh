#!/bin/sh
set -e

case "$1" in
    web)
        shift
        # With host networking set GUNICORN_BIND=127.0.0.1:8000: only httpd may reach the app,
        # because it trusts the Shib-Remote-User header.
        exec gunicorn expoexplorer.wsgi \
            --bind "${GUNICORN_BIND:-0.0.0.0:8000}" \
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
