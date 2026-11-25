"""
One-time conversion of the Shibboleth AllowedUser access list into Django users and groups.

Until the Django 6 upgrade, a fork of django-shibboleth-remoteuser applied the access list in the
shibboleth_alloweduser tables at every login, so that people could be given roles before their
account existed. From now on admins give roles in the Users admin (an account can be added before
the person's first login). This copies the list onto the accounts, adding access only: groups and
superuser status given in the Users admin are kept, and listed as differences to review.
Accounts with a usable password (local, non-Shibboleth logins) and the "(null)" placeholder account
are left alone.

Databases without the shibboleth tables (new installations) are not changed. The old tables are
kept; see docs/upgrade-to-django-6.md for dropping them.
"""
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX, make_password
from django.db import connection, migrations

DEFAULT_GROUP = 'poster_user'
# What mod_shib sent for a missing username; old logins created an account with this name.
PLACEHOLDER_USERNAMES = {'', '(null)'}


def read_access_list():
    """Return {username: (is_staff, is_superuser, set of group names)}, or None if there is no list."""
    tables = set(connection.introspection.table_names())
    if not {'shibboleth_alloweduser', 'shibboleth_allowedgroup', 'shibboleth_alloweduser_groups'} <= tables:
        return None
    access_list = {}
    with connection.cursor() as cursor:
        cursor.execute('SELECT id, username, is_staff, is_superuser FROM shibboleth_alloweduser')
        ids = {}
        for row_id, username, is_staff, is_superuser in cursor.fetchall():
            ids[row_id] = username
            access_list[username] = (bool(is_staff), bool(is_superuser), set())
        cursor.execute('SELECT ug.alloweduser_id, g.name FROM shibboleth_alloweduser_groups ug '
                       'JOIN shibboleth_allowedgroup g ON g.id = ug.allowedgroup_id')
        for user_id, group_name in cursor.fetchall():
            access_list[ids[user_id]][2].add(group_name)
    return access_list


def convert_access_list(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    Group = apps.get_model('auth', 'Group')

    access_list = read_access_list()
    if access_list is None:
        print('\n  posterform: no AllowedUser access list to convert.')
        return

    shibboleth_users = {user.username: user for user in User.objects.filter(password__startswith=UNUSABLE_PASSWORD_PREFIX)}
    changes, differences = [], []
    for username in sorted(set(shibboleth_users) | set(access_list)):
        if username.strip() in PLACEHOLDER_USERNAMES:
            changes.append(f'{username}: skipped; a placeholder created by a failed login, not a person (delete it)')
            continue
        user = shibboleth_users.get(username)
        if user is None:
            user = User.objects.filter(username=username).first()
            if user is not None and not user.password.startswith(UNUSABLE_PASSWORD_PREFIX):
                changes.append(f'{username}: has a password, left alone although it is on the access list')
                continue
            if user is None:
                user = User.objects.create(username=username, password=make_password(None))
                changes.append(f'{username}: created from the access list')

        listed = access_list.get(username)
        wanted_staff, wanted_superuser, wanted_groups = listed if listed else (True, False, set())
        wanted_groups = wanted_groups | {DEFAULT_GROUP}

        is_staff, is_superuser = user.is_staff or wanted_staff, user.is_superuser or wanted_superuser
        if (user.is_staff, user.is_superuser) != (is_staff, is_superuser):
            changes.append(f'{username}: staff {user.is_staff} -> {is_staff}, superuser {user.is_superuser} -> {is_superuser}')
            user.is_staff, user.is_superuser = is_staff, is_superuser
            user.save(update_fields=['is_staff', 'is_superuser'])

        current_groups = set(user.groups.values_list('name', flat=True))
        missing_groups = wanted_groups - current_groups
        if missing_groups:
            changes.append(f'{username}: groups {sorted(current_groups)} -> {sorted(current_groups | missing_groups)}')
            user.groups.add(*[Group.objects.get_or_create(name=name)[0] for name in sorted(missing_groups)])

        extra_groups = current_groups - wanted_groups
        if extra_groups:
            differences.append(f"{username}: keeps {sorted(extra_groups)}, which the access list doesn't give")
        if listed and user.is_superuser and not wanted_superuser:
            differences.append(f"{username}: keeps superuser, which the access list doesn't give")

    print(f'\n  posterform: converted the AllowedUser access list ({len(access_list)} entries); '
          f'{len(changes) or "no"} changes')
    for change in changes:
        print(f'    {change}')
    if differences:
        print(f'  Access given in the Users admin and kept; review it there ({len(differences)}):')
        for difference in differences:
            print(f'    {difference}')


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('posterform', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(convert_access_list, migrations.RunPython.noop),
    ]
