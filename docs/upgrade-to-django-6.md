# Upgrading the poster form to Django 6.1

This runbook moves an existing deployment (production is datalab-prod-03, served as
datalab-projects.it.tufts.edu) from the Django 4.2 app run by systemd to the Django 6.1 container
image. Run every command on the host unless it says otherwise. Allow about an hour of downtime for
the cutover; the database upgrade can be done on an earlier day.

## What changes

| | Before | After |
|---|---|---|
| App | gunicorn from `/usr/local/djangoapps/venv` (`projectform.service`) | `ghcr.io/tufts-technology-services/expoexplorer-metadata` image, `web` command |
| Thumbnail workers | `rqworker`, `rqworker2`, `rqworker3` services | the same image, `worker` command |
| PostgreSQL | 13 | 16 (Django 6.1 needs 15 or newer) |
| Static files | httpd `Alias /static/` | served by the app (WhiteNoise) |
| Admin roles | reset at every login from the Shibboleth AllowedUser list | given in the Django admin (Users); logins only add staff and `poster_user` |
| posterform migrations | generated on the host, never in git | committed in the repository |

These stay the same: the URLs (`/admin/`, `/posters/api/...`, `/health/`, `/media/`), the
`posters` database and its `posteradmin` login, Redis, `/gis-storage/expoexplorer-storage/posters/`,
the httpd Shibboleth configuration, and the `Shib-Remote-User` and `Shib-Mail` headers.

Behaviour that changes for users:

- First-time logins work. The old Shibboleth package failed every user's first login with a server
  error; the retry worked.
- Admin and editor roles are given in the Django admin under Users, including to accounts added
  before the person's first login ("Users and roles" in the README). Logging in no longer removes
  roles. The upgrade adds the AllowedUser list's roles to the accounts once and keeps roles given in
  the admin (see step 2).
- The RQ dashboard at `/admin/django-rq/` works again for superusers. It returned 404 on Django 4.2.

## Before the cutover

### 1. Check the Shibboleth headers can't be forged (do this now)

The app trusts the `Shib-Remote-User` request header, and so does the current production app. httpd
must replace that header on every request, including paths that don't require a Shibboleth
session. With no Shibboleth session (a private browser window, or curl), this must **not** return
200:

```sh
curl -s -o /dev/null -w '%{http_code}\n' -H 'Shib-Remote-User: <a superuser username>' \
    https://datalab-projects.it.tufts.edu/admin/
```

If it returns 200, fix `/etc/httpd/conf.d/projectform.conf` before anything else. Unset the client's
header early and set it from Shibboleth for every proxied path:

```apache
RequestHeader unset Shib-Remote-User early
RequestHeader unset Shib-Mail early
RequestHeader set Shib-Remote-User "expr=%{REMOTE_USER}"
```

The app also accepts `(null)` or an empty value as "no user".

### 2. Rehearse on a copy of the production database

CI rehearses the upgrade on every push (`scripts/rehearse_upgrade.sh`), using a database built the
way production's was. A rehearsal on a copy of the real database is still worth the hour. On any
machine with podman:

```sh
pg_dump -Fc -U posteradmin posters > posters-rehearsal.dump        # on the host
podman run -d --name pg16 -e POSTGRES_PASSWORD=rehearsal -e POSTGRES_DB=posters -p 5499:5432 postgres:16
podman exec -i pg16 pg_restore -U postgres --no-owner -d posters < posters-rehearsal.dump   # 16's own pg_restore
podman run --rm --network host \
    -e SECRET_KEY=rehearsal -e ALLOWED_HOSTS=localhost -e SHIB_LOGIN_URL=/login -e POSTER_ROOT=/tmp \
    -e DB_HOST=localhost -e DB_PORT=5499 -e DB_NAME=posters -e DB_USER=postgres -e DB_PASSWD=rehearsal \
    ghcr.io/tufts-technology-services/expoexplorer-metadata:<version> migrate
```

Read the output:

- `adopt_posterform_migrations` must end with `Recorded posterform 0001_initial as applied.` If it
  stops with "do not match", it lists each difference between the live tables and the committed
  migrations, and it has changed nothing. Send that list to whoever maintains the app before going
  further. Lines starting with `Warning:` (an index missing or named differently, an extra column)
  do not block the upgrade, but note them.
- `posterform.0002_convert_shibboleth_access_list` only adds access. It prints every account it
  changes: Shibboleth accounts that weren't staff become staff in `poster_user`, and people on the
  AllowedUser list get its groups and superuser status. Check that the admins and editors you expect
  are there. Under "Access given in the Users admin and kept" it lists accounts with more access
  than the list gives (editors added in the admin, for example). Nothing is removed from them; after
  the cutover, review them under Users and take away what is no longer needed.
- `(null): skipped` is an account left behind by failed logins under the old Shibboleth package.
  It's deleted in step 5.

Drop the rehearsal database (and the dump, which holds student names) when you're done.

### 3. Upgrade PostgreSQL 13 to 16

The current Django 4.2 app works on PostgreSQL 16, so this can happen days before the app cutover.
The CI rehearsal checks this by running the production code from 2024 against a copy of the
database on PostgreSQL 16 (`scripts/rehearsal/check_2024_on_new_server.py`). On the host the app's
psycopg2-binary 2.8.6 carries its own libpq (11.5), so replacing the PostgreSQL packages doesn't
touch the app's database driver.
The `pg16_upgrade.sh` script in rt-ansible (`datalab-projects.it.tufts.edu/resources/`) carries out
this step, including the checks below, and `pg16_rollback.sh` undoes it.
Check that nothing else on the host uses PostgreSQL 13 (`sudo -u postgres psql -l` should list only
`posters` and the defaults).

Run steps 3 to 7 in a root shell (`sudo -i`). The dumps go to `/root`, and a `> /root/...`
redirection in a normal user's shell is refused even with `sudo` in front of the command. The
`postgres` user can't read `/root` either, so the dumps are fed to `psql` and `pg_restore` with `<`.

```sh
sudo -u postgres psql -Atc 'SHOW unix_socket_directories'               # note it for postgresql.conf below
sudo systemctl stop projectform rqworker rqworker2 rqworker3
sudo -u postgres pg_dumpall --globals-only > /root/pg13-globals.sql    # roles, incl. posteradmin's md5 password
sudo -u postgres pg_dump -Fc posters > /root/posters-pg13.dump
sudo cp -a /var/lib/pgsql/data/pg_hba.conf /var/lib/pgsql/data/postgresql.conf /root/
sudo systemctl stop postgresql
sudo mv /var/lib/pgsql/data /var/lib/pgsql/data-13                      # keep it until the upgrade is done
sudo dnf module reset -y postgresql && sudo dnf module enable -y postgresql:16
sudo dnf distro-sync -y 'postgresql*'
sudo PGSETUP_INITDB_OPTIONS='--encoding=UTF8 --locale=en_US.UTF-8' postgresql-setup --initdb
```

Give initdb the locale explicitly: without it, initdb takes the locale from your session, which may
not be the `en_US.UTF-8` of the old cluster, and text would sort differently.

Copy your changes from the saved `pg_hba.conf` and `postgresql.conf` into the new files (at least
the `posteradmin` md5 line in `pg_hba.conf`). In `postgresql.conf`:

- Set `password_encryption = md5` so the restored md5 password keeps working.
- Set `unix_socket_directories` to the value you noted. The old app's settings give no database
  host, so its psycopg2-binary looks for the socket in the directory built into its own libpq.

Then:

```sh
sudo systemctl start postgresql
sudo -u postgres psql < /root/pg13-globals.sql
sudo -u postgres createdb -O posteradmin posters
sudo -u postgres pg_restore -d posters < /root/posters-pg13.dump
sudo -u postgres psql -c 'select version()'                              # PostgreSQL 16.x
sudo systemctl start projectform rqworker rqworker2 rqworker3
```

Check the current app still works (log in, open a poster, and
`curl -s -L --max-time 300 http://datalab-prod-03.it.tufts.edu/posters/api/metadata | head -c 200`).
The metadata checks go through httpd under the host's name, as ExpoExplorer does: the app's
`ALLOWED_HOSTS` doesn't include `127.0.0.1` (a request to `127.0.0.1:8000` gets 400), and building
the JSON takes about 20 seconds.

## The cutover

### 4. Stop the old app and take backups

```sh
curl -s -L --max-time 300 http://datalab-prod-03.it.tufts.edu/posters/api/metadata > /root/metadata-before-django6.json   # for step 7
redis-cli llen rq:queue:thumbnail          # wait until this is 0, so no thumbnail jobs are lost
sudo systemctl disable --now projectform rqworker rqworker2 rqworker3
sudo -u postgres pg_dump -Fc posters > /root/posters-before-django6.dump
sudo tar czf /root/expoexplorer-django-before-django6.tgz -C /usr/local/djangoapps expoexplorer-django config
```

Thumbnail jobs still queued in Redis were saved by the old rq and can't be read by the new one.
That's why the queue has to be empty first.

### 5. Migrate the database

Use the existing env file (`/usr/local/djangoapps/expoexplorer-django/expoexplorer/posterform.env`).
Add these lines to it; everything else (SECRET_KEY, ALLOWED_HOSTS, CSRF_TRUSTED, DB_NAME, DB_USER,
DB_PASSWD, SHIB_LOGIN_URL, POSTER_ROOT) carries over:

```sh
DB_HOST=/var/run/postgresql
REDIS_URL=redis://localhost:6379/0
```

Don't put `GUNICORN_*` settings in the env file. gunicorn starts before Django reads the file, so
they would be ignored, and the container refuses to start if it finds one. `GUNICORN_BIND` is passed
with `-e` when `web` starts (step 6).

`LOG_PATH` is optional now: the app logs to the container log (`journalctl` or `podman logs`). Mount
the env file into the container rather than passing it with `--env-file`: the app reads it with
python-dotenv, which handles quoted values the way the old app did. podman's `--env-file` does not.

Run the containers as the user that owns `/gis-storage/expoexplorer-storage/posters/`
(`stat -c '%u:%g' /gis-storage/expoexplorer-storage/posters`), so uploads and thumbnails keep
working. Set the image and options once:

```sh
IMAGE=ghcr.io/tufts-technology-services/expoexplorer-metadata:<version>
RUN_OPTS=(--network host --user "$(stat -c '%u:%g' /gis-storage/expoexplorer-storage/posters)"
  --security-opt label=disable
  -v /usr/local/djangoapps/expoexplorer-django/expoexplorer/posterform.env:/app/expoexplorer/posterform.env:ro
  -v /var/run/postgresql:/var/run/postgresql
  -v /gis-storage/expoexplorer-storage/posters:/gis-storage/expoexplorer-storage/posters)
sudo podman run --rm "${RUN_OPTS[@]}" "$IMAGE" migrate
```

`--security-opt label=disable` lets the containers use the PostgreSQL socket and the poster storage
under SELinux without relabelling them. Don't use `:Z` or `:z` on those volumes: relabelling would
take httpd's access to `/media/` away.

Check the output as in step 2. If `adopt_posterform_migrations` stops with "do not match", nothing
has changed: start the old services again (`sudo systemctl enable --now projectform rqworker
rqworker2 rqworker3`) and investigate. Save the output: its "Access given in the Users admin and
kept" list is what to review after the cutover.

Delete the `(null)` account left by failed logins (the command prints what it deleted):

```sh
sudo podman run --rm "${RUN_OPTS[@]}" "$IMAGE" manage shell -c \
  "from django.contrib.auth.models import User; print(User.objects.filter(username='(null)').delete())"
```

### 6. Start the new app

In rt-ansible terms these are two deployments of the same image with the options above: `web`, with
liveness and readiness probes running `curl -fsS http://127.0.0.1:8000/health/`, and `worker`, which
needs no port. Run three `worker` replicas to match the old three rqworker services. `web` must get
`GUNICORN_BIND=127.0.0.1:8000` as container environment. With host networking, gunicorn otherwise
listens on every interface, and anyone who reaches port 8000 directly can send a forged
`Shib-Remote-User` header. By hand:

```sh
sudo podman run -d --name posterform-web "${RUN_OPTS[@]}" -e GUNICORN_BIND=127.0.0.1:8000 \
    --health-cmd 'curl -fsS http://127.0.0.1:8000/health/' --health-interval 30s "$IMAGE" web
for n in 1 2 3; do sudo podman run -d --name posterform-worker$n "${RUN_OPTS[@]}" "$IMAGE" worker; done
```

In `/etc/httpd/conf.d/projectform.conf`, remove the `Alias /static/` (and its `<Directory>` block),
so `/static/` is proxied to the app like everything else. Keep the `/media/` alias. Then
`sudo apachectl configtest && sudo systemctl reload httpd`.

### 7. Check it

Wait more than five minutes before trusting the probes; podman only acts on a failing probe after
the start-up period.

```sh
curl -s http://127.0.0.1:8000/health/                        # {"health": "OK"}
sudo podman healthcheck run posterform-web && echo healthy
ss -ltn | grep ':8000 '                                      # only 127.0.0.1:8000, never 0.0.0.0 or *
curl -s -L --max-time 300 http://datalab-prod-03.it.tufts.edu/posters/api/metadata > /tmp/metadata-after.json
python3 - <<'EOF'
import json
def load(path):
    # Child ids are random per request, and list order varies between requests; ignore both.
    docs = json.load(open(path))
    for doc in filter(None, docs):
        for child in doc.get('_childDocuments_', []):
            child.pop('id', None)
        doc['_childDocuments_'] = sorted(doc.get('_childDocuments_', []), key=lambda c: json.dumps(c, sort_keys=True))
        for key, value in doc.items():
            if key.endswith('_ss'):
                doc[key] = sorted(value)
    return docs
print('metadata unchanged' if load('/root/metadata-before-django6.json') == load('/tmp/metadata-after.json') else 'METADATA DIFFERS')
EOF
```

Then, in a browser:

- Log in as a student who has never logged in before. The admin loads, and you can add a poster with
  a PDF. Within a minute the thumbnail appears (`sudo podman logs posterform-worker1` shows the job).
- Log in as an admin. All posters, the filters, and Constance's settings show (check `SOLR_URL` and
  `BASE_MEDIA_URL` kept their values). `/admin/django-rq/` shows the queues.
- Within the hour, check that ExpoExplorer's index refresh still succeeds (it reads
  `http://datalab-prod-03.it.tufts.edu/posters/api/metadata`).

## Rolling back

The migrated database is not usable by the old app (Constance values are stored differently and the
migration records changed). To go back:

```sh
sudo podman rm -f posterform-web posterform-worker1 posterform-worker2 posterform-worker3
sudo -u postgres dropdb posters && sudo -u postgres createdb -O posteradmin posters
sudo -u postgres pg_restore -d posters < /root/posters-before-django6.dump
sudo systemctl enable --now projectform rqworker rqworker2 rqworker3
```

Restore the httpd `Alias /static/` too. Uploads made after the cutover remain on disk, but their
database records are lost with the restore. The old app runs on PostgreSQL 16, so the database
upgrade (step 3) doesn't need to be undone. If it must be, `/var/lib/pgsql/data-13` and
`/root/posters-pg13.dump` are still there.

## Afterwards

Once the new app has run for a while:

- Remove what the old Shibboleth package left in the database, after keeping a dump:
  `DROP TABLE shibboleth_alloweduser_groups, shibboleth_alloweduser, shibboleth_allowedgroup;`,
  `DELETE FROM django_migrations WHERE app IN ('shibboleth', 'database');`, and then
  `podman run --rm ... "$IMAGE" manage remove_stale_contenttypes`.
- Remove `/usr/local/djangoapps/venv`, the old systemd unit files, `/var/lib/pgsql/data-13` and the
  dumps in `/root` (they contain student names).
- The host checkout `/usr/local/djangoapps/expoexplorer-django` is no longer used. Its uncommitted
  code is now in the repository; its data files (`db.sqlite3`, `dump.json`, `models/`) are not.

## Other deployments

The same steps apply to any other copy of the app, for example a dev server. Each had its own
locally generated migrations. `adopt_posterform_migrations` (run by `migrate`) accepts any history
whose tables match the committed migrations, and lists the differences when they don't.
