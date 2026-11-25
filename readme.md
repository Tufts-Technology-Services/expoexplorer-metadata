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

If the image push fails with `permission_denied: read_package`, a package administrator should
check the `expoexplorer-metadata` container package's **Package settings → Manage Actions access**
and grant this repository **Write** access. The workflow already requests `packages: write`;
that token permission alone does not grant access to an existing package. See
[GitHub's package access instructions](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility#ensuring-workflow-access-to-your-package).
After correcting access, rerun the failed tag workflow. It also publishes `latest`, so check that
the tag is still the intended latest release before rerunning.

Always deploy with `migrate` before starting `web`. It first runs `adopt_posterform_migrations`,
which moves databases from before the Django 6 upgrade onto the committed migrations.

Upgrading an existing deployment from the Django 4.2 app: [docs/upgrade-to-django-6.md](docs/upgrade-to-django-6.md).
`scripts/rehearse_upgrade.sh` rehearses that upgrade against a production-shaped database.

## Users and roles

People log in with Tufts Shibboleth. Their account is created at their first login, and every login
makes it staff in the `poster_user` group: a student can submit posters and edit their own until
they're reviewed. The `poster_editor` and `poster_admin` groups give wider access to all posters.
Superusers can also change the Constance settings and use the RQ dashboard at `/admin/django-rq/`.

Roles are given and taken away in the admin under **Users**; logging in never removes any. To give
someone a role before their first login, add their account ahead of time:

1. **Users → Add user**. Username: their Tufts username (for example `jdoe01`). Set
   **Password-based authentication** to **Disabled**, and save.
2. On the next page, add them to `poster_editor` or `poster_admin`, and save.

At their first login they keep that group and also get staff and `poster_user`.

## Backups

```sh
python manage.py dumpdata posterform --exclude posterform.course --exclude posterform.coursecode \
    --exclude posterform.method --exclude posterform.topic --exclude posterform.subtopic \
    --exclude posterform.department --exclude posterform.school --exclude posterform.degree \
    --exclude posterform.geonameid > posters.json
python manage.py dumpdata auth.group > groups.json
```
