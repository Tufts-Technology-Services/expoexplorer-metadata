"""Data as the 2019-2023 production app (Django 2.1) stored it. Run with manage.py shell."""
from constance import config
from django.contrib.auth.models import Group, User
from django.core.management import call_command

from posterform.models import Course, Degree, Department, GeoNameId, Method, Poster, School, StudentInfo, SubTopic, Topic

call_command('loaddata', 'lookups', verbosity=0)

# Constance values are pickled into the old constance_config table by the database backend.
config.SOLR_URL = 'http://solr.example.edu:8983/solr/posters'
config.SOLR_PASSWD = 'rehearsal-secret'
config.EARLIEST_VALID_YEAR = 2008
config.BASE_MEDIA_URL = 'https://datalab-projects.it.tufts.edu/media/'

poster_user = Group.objects.create(name='poster_user')
for name in ('poster_admin', 'poster_editor'):
    Group.objects.create(name=name)


def shibboleth_user(username, groups=(), **flags):
    user = User.objects.create(username=username, is_staff=True, **flags)
    user.set_unusable_password()
    user.save()
    user.groups.set(Group.objects.filter(name__in=groups))
    return user


shibboleth_user('student1', ['poster_user', 'poster_admin'])   # given in the admin; the conversion keeps it
placeholder = User.objects.create(username='(null)')             # left behind by failed logins
placeholder.set_unusable_password()
placeholder.save()
shibboleth_user('admin01', ['poster_user', 'poster_admin'], is_superuser=True)
shibboleth_user('editor01', ['poster_user'])
local = User.objects.create_superuser('localadm', 'localadm@example.edu', 'rehearsal-password')

course = Course.objects.order_by('id').first()
topics, subtopics = Topic.objects.order_by('id')[:2], SubTopic.objects.order_by('id')[:2]
methods, geonames = Method.objects.order_by('id')[:1], GeoNameId.objects.order_by('id')[:2]
for number, (semester, acad_year, released, web) in enumerate([
        ('Fall', '2019-2020', True, False), ('Spring', '2020-2021', True, True), ('Summer', '2021-2022', False, False)]):
    poster = Poster.objects.create(
        course=course, semester=semester, acad_year=acad_year, title=f'Rehearsal poster {number}',
        pdf_poster=f'pdf/rehearsal-{number}.pdf', release_form=released, is_web_project=web,
        web_project_url='https://storymaps.example.com/p' if web else None, created_by='student1', ranking=number + 2)
    poster.topics.set(topics)
    poster.subtopics.set(subtopics)
    poster.methods.set(methods)
    poster.geoname_ids.set(geonames)
    student = StudentInfo.objects.create(first_name='Ada', last_name=f'Lovelace{number}', poster=poster)
    student.degree.set(Degree.objects.all()[:1])
    student.school.set(School.objects.all()[:1])
    student.department.set(Department.objects.all()[:2])
print('seeded 2019 data')
