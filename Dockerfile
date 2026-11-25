# Poster metadata app (Django 6.1). See docs/upgrade-to-django-6.md for how it is deployed.
#   web (default): gunicorn on port 8000      worker: RQ worker for thumbnails and reindexing
#   migrate:       adopt_posterform_migrations, then migrate      manage <args>: manage.py <args>

FROM ghcr.io/astral-sh/uv:0.13.10 AS uv

FROM python:3.13-slim-trixie AS build
COPY --from=uv /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev
COPY expoexplorer ./expoexplorer
# collectstatic only needs the settings to import; these values are not kept in the image.
RUN cd expoexplorer && SECRET_KEY=collectstatic ALLOWED_HOSTS=localhost DB_NAME=x DB_USER=x DB_PASSWD=x \
    SHIB_LOGIN_URL=/login POSTER_ROOT=/tmp /opt/venv/bin/python manage.py collectstatic --noinput

FROM python:3.13-slim-trixie
# graphicsmagick (with ghostscript for PDFs) makes the thumbnails; curl is for the podman probes.
RUN set -ex; \
    apt-get update; \
    apt-get install -y --no-install-recommends graphicsmagick ghostscript curl; \
    rm -rf /var/lib/apt/lists/*
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=expoexplorer.settings
COPY --from=build /opt/venv /opt/venv
COPY --from=build /app/expoexplorer /app/expoexplorer
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
WORKDIR /app/expoexplorer
# Run with --user set to the owner of POSTER_ROOT so uploads and thumbnails can be written there.
USER 10001
EXPOSE 8000
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["web"]
