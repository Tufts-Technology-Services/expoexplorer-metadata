"""Helpers that create the database records the tests need."""
from django.contrib.auth.models import Group, Permission, User

from posterform.models import (Course, CourseCode, Degree, Department, GeoNameId, Method, Poster, School,
                               StudentInfo, SubTopic, Topic)


def create_lookup_records():
    """Create one active record for each lookup table and return them by name."""
    course = Course.objects.create(name='Introduction to GIS', short_name='Intro GIS')
    CourseCode.objects.create(code='UEP-232', course=course)
    return {
        'course': course,
        'topic': Topic.objects.create(name='Environment'),
        'subtopic': SubTopic.objects.create(name='Water Quality'),
        'method': Method.objects.create(name='Spatial Analysis'),
        'school': School.objects.create(name='School of Arts and Sciences'),
        'department': Department.objects.create(name='Urban and Environmental Policy'),
        'degree': Degree.objects.create(name='MA'),
        'geoname': GeoNameId.objects.create(id='4930956', display='Boston, Massachusetts, United States',
                                            feature_class='P', feature_code='PPLA', country_code='US',
                                            country_name='United States', toponym='Boston',
                                            location_wkt='POINT(-71.05977 42.35843)'),
    }


def create_poster_record(lookups, **overrides):
    """Create a poster that uses the given lookup records; keyword arguments override field values."""
    values = {
        'course': lookups['course'],
        'semester': 'Fall',
        'acad_year': '2023-2024',
        'title': 'Mapping Water Quality in Boston Harbor',
        'pdf_poster': 'pdf/placeholder.pdf',
        'created_by': 'student1',
    }
    values.update(overrides)
    poster = Poster.objects.create(**values)
    poster.topics.add(lookups['topic'])
    poster.subtopics.add(lookups['subtopic'])
    poster.methods.add(lookups['method'])
    poster.geoname_ids.add(lookups['geoname'])
    return poster


def create_student_record(poster, lookups, first_name='Ada', last_name='Lovelace'):
    student = StudentInfo.objects.create(first_name=first_name, last_name=last_name, poster=poster)
    student.degree.add(lookups['degree'])
    student.school.add(lookups['school'])
    student.department.add(lookups['department'])
    return student


def create_group_with_poster_permissions(name):
    group, _ = Group.objects.get_or_create(name=name)
    codenames = [f'{action}_{model}' for action in ('add', 'change', 'view') for model in ('poster', 'studentinfo')]
    group.permissions.set(Permission.objects.filter(content_type__app_label='posterform', codename__in=codenames))
    return group


def create_staff_user(username, group_name):
    user = User.objects.create_user(username=username, password='unused', is_staff=True)
    user.groups.add(create_group_with_poster_permissions(group_name))
    return user


def create_superuser(username='admin1'):
    return User.objects.create_superuser(username=username, email='admin@example.com', password='unused')
