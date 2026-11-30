#!/bin/sh
set -e

# gunicorn's settings come from the container environment (podman -e, or Environment= in a
# quadlet). Django reads posterform.env only after gunicorn has started, so a GUNICORN_* line
# there would be ignored without a word. Stop instead of starting with the defaults.
env_file="${POSTERFORM_ENV_FILE:-/app/expoexplorer/posterform.env}"
if [ -r "$env_file" ]; then
    misplaced=$(sed -n 's/^[[:space:]]*\(export[[:space:]]\{1,\}\)\{0,1\}\(GUNICORN_[A-Za-z0-9_]*\).*/\2/p' "$env_file")
    if [ -n "$misplaced" ]; then
        echo "$env_file sets $(echo $misplaced), which it cannot do: Django reads that file only" \
            "after gunicorn has started. Remove the line and pass the setting as container" \
            "environment instead, e.g. podman run -e GUNICORN_BIND=127.0.0.1:8000." >&2
        exit 64
    fi
fi

case "$1" in
    web)
        shift
        # With host networking set GUNICORN_BIND=127.0.0.1:8000 in the container environment: only
        # httpd may reach the app, because it trusts the Shib-Remote-User header.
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
