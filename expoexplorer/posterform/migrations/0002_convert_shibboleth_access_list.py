"""
One-time conversion of the Shibboleth AllowedUser access list into Django users and groups.

Until the Django 6 upgrade, a fork of django-shibboleth-remoteuser applied the access list in the
shibboleth_alloweduser tables at every login: users became staff, listed users got the list's
staff/superuser flags, and everyone's groups were reset to poster_user plus their listed groups.
This applies those rules one last time so that roles carry over; from now on they are managed in the
Django admin. Accounts with a usable password (local, non-Shibboleth logins) are left alone.

Databases without the shibboleth tables (new installations) are not changed. The old tables are
kept; see docs/upgrade-to-django-6.md for dropping them.
"""
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX, make_password
from django.db import connection, migrations

DEFAULT_GROUP = 'poster_user'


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
    changes = []
    for username in sorted(set(shibboleth_users) | set(access_list)):
        user = shibboleth_users.get(username)
        if user is None:
            user = User.objects.filter(username=username).first()
            if user is not None and not user.password.startswith(UNUSABLE_PASSWORD_PREFIX):
                changes.append(f'{username}: has a password, left alone although it is on the access list')
                continue
            if user is None:
                user = User.objects.create(username=username, password=make_password(None))
                changes.append(f'{username}: created from the access list')

        is_staff, is_superuser = True, user.is_superuser
        groups = {DEFAULT_GROUP}
        if username in access_list:
            is_staff, is_superuser, listed_groups = access_list[username]
            groups |= listed_groups

        if (user.is_staff, user.is_superuser) != (is_staff, is_superuser):
            changes.append(f'{username}: staff {user.is_staff} -> {is_staff}, superuser {user.is_superuser} -> {is_superuser}')
            user.is_staff, user.is_superuser = is_staff, is_superuser
            user.save(update_fields=['is_staff', 'is_superuser'])

        current_groups = set(user.groups.values_list('name', flat=True))
        if current_groups != groups:
            changes.append(f'{username}: groups {sorted(current_groups)} -> {sorted(groups)}')
            user.groups.set([Group.objects.get_or_create(name=name)[0] for name in sorted(groups)])

    print(f'\n  posterform: converted the AllowedUser access list ({len(access_list)} entries); '
          f'{len(changes) or "no"} changes')
    for change in changes:
        print(f'    {change}')


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('posterform', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(convert_access_list, migrations.RunPython.noop),
    ]
