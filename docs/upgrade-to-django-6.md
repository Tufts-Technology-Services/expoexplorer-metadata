# Upgrading the poster form to Django 6.1

This runbook moves an existing deployment (production is datalab-prod-03, served as
datalab-projects.it.tufts.edu) from the Django 4.2 app run by systemd to the Django 6.1 container
image. Run every command on the host unless it says otherwise. Allow about an hour of downtime for
the cutover; the database upgrade can be done on an earlier day.

## What changes

| | Before | After |
|---|---|---|
| App | gunicorn from `/usr/local/djangoapps/venv` (`projectform.service`) | `ghcr.io/tufts-technology-services/expoexplorer-metadata` image, `web` command, a rootless podman user service of the media owner (rt-ansible) |
| Thumbnail workers | `rqworker`, `rqworker2`, `rqworker3` services | the same image, `worker` command, three user services |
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

Run the host commands of steps 3, 4 and the rollback in a root shell (`sudo -i`); the podman
commands of steps 5 to 7 run as the media owner instead. The dumps go to `/root`, and a `> /root/...`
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

### Prepare the new app (any day before the cutover)

The new app is deployed with the rt-ansible playbook `datalab-projects.it.tufts.edu/posterform.yml`
(its README lists the variables). Fill in the inventory values and the vault, copying `SECRET_KEY`,
`ALLOWED_HOSTS`, the database settings, `SHIB_LOGIN_URL` and `POSTER_ROOT` from the old env file
(`/usr/local/djangoapps/expoexplorer-django/expoexplorer/posterform.env`; its `CSRF_TRUSTED` becomes
`CSRF_TRUSTED_ORIGINS`). Then run the playbook once without `posterform_start`. It installs podman,
sets up rootless podman for the media owner, writes `/usr/local/posterform/posterform.env`
(mode 0600) and the quadlets, and pulls the image, but starts nothing, so the old app keeps running.

Then check the thumbnail tools on real posters. rt-ansible's `poster_form_thumbnail_test.sh` makes
thumbnails of a sample of posters with the new image, as the media owner, and compares them with
the old app's. The image has GraphicsMagick with Ghostscript 10, where the host had Ghostscript
9.54, and Ghostscript 10 has a new PDF interpreter. Look at any poster that fails or renders
differently before the cutover.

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

The containers run rootless, as the account that owns `/gis-storage/expoexplorer-storage/posters/`
(the "media owner"; `stat -c %U /gis-storage/expoexplorer-storage/posters`). `--userns keep-id`
maps the image's user (uid 10001) to that account, so uploads and thumbnails keep their owner and
nothing under `/gis-storage` is relabelled or chowned. rt-ansible set the account up and wrote the env
file (see "Prepare the new app" above).

Run the one-off commands as the media owner:

```sh
sudo -u <media owner> bash -l                             # works even if the account has no login shell
cd ~ && export XDG_RUNTIME_DIR=/run/user/$(id -u)                 # rootless podman needs it; sudo doesn't set it
IMAGE=ghcr.io/tufts-technology-services/expoexplorer-metadata:v3.0.3
RUN_OPTS=(--network host --userns keep-id:uid=10001,gid=10001 --security-opt label=disable
  -v /usr/local/posterform/posterform.env:/app/expoexplorer/posterform.env:ro
  -v /var/run/postgresql:/var/run/postgresql
  -v /gis-storage/expoexplorer-storage/posters:/gis-storage/expoexplorer-storage/posters)
podman run --rm "${RUN_OPTS[@]}" "$IMAGE" migrate 2>&1 | tee ~/migrate-django6.log
```

`--security-opt label=disable` lets the containers use the PostgreSQL socket and the poster storage
under SELinux without relabelling them. Don't use `:Z` or `:z` on those volumes: relabelling would
take httpd's access to `/media/` away.

Check the output as in step 2. If `adopt_posterform_migrations` stops with "do not match", nothing
has changed: start the old services again (as root, `systemctl enable --now projectform rqworker
rqworker2 rqworker3`) and investigate. Keep `~/migrate-django6.log`: its "Access given in the Users
admin and kept" list is what to review after the cutover. It holds usernames; delete it afterwards.

Delete the `(null)` account left by failed logins (the command prints what it deleted):

```sh
podman run --rm "${RUN_OPTS[@]}" "$IMAGE" manage shell -c \
  "from django.contrib.auth.models import User; print(User.objects.filter(username='(null)').delete())"
```

### 6. Start the new app

From the rt-ansible checkout (not on the host):

```sh
ansible-playbook -i inventory/prod_apps.ini datalab-projects.it.tufts.edu/posterform.yml \
  --ask-vault-pass -e posterform_start=true
```

This starts the media owner's user services `posterform-web` and `posterform-worker1` to `3`
(podman quadlets in `~/.config/containers/systemd/`). `web` runs gunicorn with
`GUNICORN_BIND=127.0.0.1:8000` in its container environment: with host networking, gunicorn
otherwise listens on every interface, and anyone who reaches port 8000 directly can send a forged
`Shib-Remote-User` header. Its health check runs `curl -fsS http://127.0.0.1:8000/health/` every 30
seconds after a 5-minute start period, and podman restarts it if the check keeps failing. The
workers take jobs from the `thumbnail` and `reindex` queues.

Without rt-ansible, the same containers by hand, as the media owner with `RUN_OPTS` from step 5
(they won't come back after a reboot):

```sh
podman run -d --name posterform-web "${RUN_OPTS[@]}" -e GUNICORN_BIND=127.0.0.1:8000 \
    --health-cmd 'curl -fsS http://127.0.0.1:8000/health/' --health-interval 30s "$IMAGE" web
for n in 1 2 3; do podman run -d --name posterform-worker$n "${RUN_OPTS[@]}" "$IMAGE" worker; done
```

As root, in `/etc/httpd/conf.d/projectform.conf`, remove the `Alias /static/` (and its
`<Directory>` block), so `/static/` is proxied to the app like everything else. Keep the `/media/`
alias. Then `apachectl configtest && systemctl reload httpd`.

### 7. Check it

Wait more than five minutes before trusting the health checks: podman only acts on a failing check
after the start period. As the media owner (with `XDG_RUNTIME_DIR` set as in step 5):

```sh
systemctl --user --no-pager status posterform-web posterform-worker1 posterform-worker2 posterform-worker3
podman ps                                                    # web shows (healthy)
podman healthcheck run posterform-web && echo healthy
curl -s http://127.0.0.1:8000/health/                        # {"health": "OK"}
ss -ltn | grep ':8000 '                                      # only 127.0.0.1:8000, never 0.0.0.0 or *
```

The logs are in the media owner's journal: `journalctl --user -u posterform-web` (or
`podman logs posterform-worker1`).

As root, compare the metadata with the copy from step 4:

```sh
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
  a PDF. Within a minute the thumbnail appears (`journalctl --user -u posterform-worker1` shows the
  job).
- Log in as an admin. All posters, the filters, and Constance's settings show (check `SOLR_URL` and
  `BASE_MEDIA_URL` kept their values). `/admin/django-rq/` shows the queues.
- Review the accounts listed as kept in `~/migrate-django6.log` (step 5) under Users.
- Within the hour, check that ExpoExplorer's index refresh still succeeds (it reads
  `http://datalab-prod-03.it.tufts.edu/posters/api/metadata`).

## Rolling back

The migrated database is not usable by the old app (Constance values are stored differently and the
migration records changed). To go back, first as the media owner, stop the new app and remove its
quadlets so it doesn't start again at boot:

```sh
systemctl --user stop posterform-web posterform-worker1 posterform-worker2 posterform-worker3
rm ~/.config/containers/systemd/posterform-*.container && systemctl --user daemon-reload
```

Then as root:

```sh
sudo -u postgres dropdb posters && sudo -u postgres createdb -O posteradmin posters
sudo -u postgres pg_restore -d posters < /root/posters-before-django6.dump
systemctl enable --now projectform rqworker rqworker2 rqworker3
```

Restore the httpd `Alias /static/` too. Uploads made after the cutover remain on disk, but their
database records are lost with the restore. Don't run the rt-ansible playbook again until the new
app is fixed: it would put the quadlets back, and they start at the next boot. The old app runs on PostgreSQL 16, so the
database upgrade (step 3) doesn't need to be undone. If it must be, rt-ansible's `pg16_rollback.sh`
puts PostgreSQL 13 back.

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
