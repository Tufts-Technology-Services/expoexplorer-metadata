from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
import uuid
import datetime

# Create your models here.


def current_year():
    return datetime.date.today().year


def max_value_current_year(value):
    return MaxValueValidator(current_year())(value)


class CourseCode(models.Model):
    code = models.CharField(max_length=20, unique=True)
    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)


class Course(models.Model):
    code = models.ForeignKey(CourseCode, on_delete=models.CASCADE)
    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class Topic(models.Model):
    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class SubTopic(models.Model):
    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class Method(models.Model):
    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class School(models.Model):
    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class Department(models.Model):
    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class Degree(models.Model):
    name = models.CharField(max_length=50, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.display)


class GeoNameId(models.Model):
    geoname_id = models.CharField(max_length=20, verbose_name='geoname id',
                                  validators=[
                                      RegexValidator(
                                          regex='^[0-9]*$',
                                          message='Must be all digits (valid Geoname Id)',
                                          code='invalid_geoname_id'
                                      ),
                                  ])
    display = models.CharField(max_length=200)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.display)


SEMESTER_CHOICES = (('Spring', 'Spring'),
                    ('Summer', 'Summer'),
                    ('Fall', 'Fall'))


class Poster(models.Model):
    def upload_path_handler(instance, filename):
        return "{id}".format(id=instance.s_drive_path)

    solr_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    first_name = models.CharField(max_length=200, verbose_name='First Name')
    last_name = models.CharField(max_length=200, verbose_name='Last Name')

    degree = models.ManyToManyField(Degree, verbose_name='degree')
    school = models.ManyToManyField(School, verbose_name='school name')
    department = models.ManyToManyField(Department, verbose_name='department(s)')

    course_name = models.ForeignKey(Course, on_delete=models.SET_NULL, verbose_name='GIS course')
    semester = models.CharField(max_length=20, choices=SEMESTER_CHOICES, verbose_name='semester')

    year = models.IntegerField(validators=[MinValueValidator(2007), max_value_current_year])

    title = models.CharField(max_length=200, verbose_name='title of GIS poster')

    topics = models.ManyToManyField(Topic, verbose_name='topic keyword(s)')
    subtopics = models.ManyToManyField(SubTopic, verbose_name='sub-topic keyword(s)')
    methods = models.ManyToManyField(Method, verbose_name='methods')

    geoname_ids = models.ManyToManyField(GeoNameId)

    # do we need this?
    s_drive_path = models.CharField(max_length=1000, default="pass")
    '''
    pdf file of poster is uploaded into pdf_poster. 
    the upload_path_handler determines where the file is stored (prepended by MEDIA_ROOT)
    '''

    pdf_poster = models.FileField(verbose_name='PDF of Poster', upload_to=upload_path_handler, max_length=500)

    thumbnail_name = models.CharField(max_length=200, default='pass')
    thumbnail_url = models.CharField(max_length=200, default='pass')

    # This is link to download the full-sized pdf (Currently from Wordpress)
    poster_url = models.URLField(max_length=200, null=True, blank=True)

    is_winner = models.BooleanField(verbose_name='poster winner', default=False)
    release_form = models.BooleanField(default=False)
    reviewed = models.BooleanField(default=False)
    ranking = models.IntegerField(default=1, validators=[MaxValueValidator(5), MinValueValidator(1)])  # REMOVE DEFAULT

    acad_year = models.IntegerField(validators=[MinValueValidator(2007), max_value_current_year], verbose_name='academic year')

    elist = models.BooleanField(default='True', verbose_name='stay on the Tufts Job elist?')

    created_by = models.ForeignKey(User, related_name='+', null=True, blank=True, on_delete=models.SET_NULL)
    created_date = models.DateTimeField(auto_now_add=True)

    last_modified_by = models.ForeignKey(User, related_name='+', null=True, blank=True, on_delete=models.SET_NULL)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):

        if self.reviewed is True:
            rev = "Reviewed"
        else:
            rev = "Not Reviewed"
        return self.FullPosterTitle + ", " + rev
