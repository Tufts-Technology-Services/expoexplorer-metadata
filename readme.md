# ExpoExplorer poster metadata

The Django admin app in which students submit their GIS Expo posters and project metadata, and
staff review them. It's served at https://datalab-projects.it.tufts.edu/ behind httpd, which handles
the Shibboleth login. [ExpoExplorer](https://github.com/Tufts-Technology-Services/expoexplorer) reads
`/posters/api/metadata` every hour to build its search index.

Django 6.1 on Python 3.12+, PostgreSQL 15+ and Redis 5+ (django-rq workers make the thumbnails with
GraphicsMagick and Ghostscript).

## Development

```sh
uv sync
cp expoexplorer/posterform.env.example expoexplorer/posterform.env   # then edit
cd expoexplorer
uv run python manage.py test posterform --settings=expoexplorer.settings_test   # SQLite unless DB_HOST is set
```

## Deployment

CI builds the container image and publishes it to ghcr.io for `v*.*.*` tags. The image runs the
app (`web`), a thumbnail worker (`worker`) or the database migrations (`migrate`); see
`Dockerfile` and `docker-entrypoint.sh`.

Always deploy with `migrate` before starting `web`. It first runs `adopt_posterform_migrations`,
which moves databases from before the Django 6 upgrade onto the committed migrations.

Upgrading an existing deployment from the Django 4.2 app: [docs/upgrade-to-django-6.md](docs/upgrade-to-django-6.md).
`scripts/rehearse_upgrade.sh` rehearses that upgrade against a production-shaped database.

## Backups

```sh
python manage.py dumpdata posterform --exclude posterform.course --exclude posterform.coursecode \
    --exclude posterform.method --exclude posterform.topic --exclude posterform.subtopic \
    --exclude posterform.department --exclude posterform.school --exclude posterform.degree \
    --exclude posterform.geonameid > posters.json
python manage.py dumpdata auth.group > groups.json
```
