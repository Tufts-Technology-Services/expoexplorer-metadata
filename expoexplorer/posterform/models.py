from django.core.exceptions import ValidationError
from django.db import models
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator, FileExtensionValidator
import uuid
from constance import config
from .storage import OverwriteStorage
from datetime import date
import os

# Create your models here.

storage = OverwriteStorage(settings.MEDIA_ROOT)


class Course(models.Model):
    class Meta:
        indexes = [models.Index(fields=['name'])]
        ordering = ['name']

    name = models.CharField(max_length=500, unique=True)
    short_name = models.CharField(max_length=50, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class CourseCode(models.Model):
    class Meta:
        indexes = [models.Index(fields=['code'])]

    code = models.CharField(max_length=20, null=True, unique=True)
    course = models.ForeignKey(Course, null=True, on_delete=models.SET_NULL)
    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.code)


class Topic(models.Model):
    class Meta:
        indexes = [models.Index(fields=['name'])]
        ordering = ['name']

    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class SubTopic(models.Model):
    class Meta:
        indexes = [models.Index(fields=['name'])]
        ordering = ['name']

    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class Method(models.Model):
    class Meta:
        indexes = [models.Index(fields=['name'])]
        ordering = ['name']

    name = models.CharField(max_length=200, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class School(models.Model):
    class Meta:
        indexes = [models.Index(fields=['name'])]
        ordering = ['name']

    name = models.CharField(max_length=500, unique=True)

    active = models.BooleanField(default=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.name)


class Department(models.Model):
    class Meta:
        indexes = [models.Index(fields=['name'])]
        ordering = ['name']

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
        return str(self.name)


class GeoNameId(models.Model):
    id = models.CharField(unique=True, primary_key=True, max_length=20, verbose_name='geonames id',
                                  validators=[
                                      RegexValidator(
                                          regex='^[0-9]*$',
                                          message='Must be all digits (valid Geoname Id)',
                                          code='invalid_geoname_id'
                                      ),
                                  ])
    display = models.CharField(max_length=300)
    feature_class = models.CharField(max_length=2, null=True, blank=True)
    feature_code = models.CharField(max_length=5, null=True, blank=True)

    country_code = models.CharField(max_length=2, null=True, blank=True)
    country_name = models.CharField(max_length=100, null=True, blank=True)
    toponym = models.CharField(max_length=100, null=True, blank=True)
    location_wkt = models.TextField(null=True, blank=True)
    last_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.display)


SEMESTER_CHOICES = (('Spring', 'Spring'),
                    ('Summer', 'Summer'),
                    ('Fall', 'Fall'))


def validate_acad_year(value):
    if '-' not in value:
        raise ValidationError(
            '{0} does not contain a dash'.format(value)
        )
    year_list = value.split('-')
    start_yr = config.EARLIEST_VALID_YEAR
    today = date.today()
    end_year = today.year
    # if it's the fall, the academic year value contains next year
    if today.month > 8:
        end_year += 1
    for y in year_list:
        if not y.isdigit() or int(y) >= end_year + 1 or int(y) < start_yr:
            raise ValidationError(
                '{0} is not a valid year, or out of range'.format(y)
            )


class Poster(models.Model):
    def upload_path_handler(instance, filename):
        extension = os.path.splitext(filename)[1]
        if extension.lower() == '.pdf':
            return "pdf/{id}.pdf".format(id=instance.id)
        else:
            return "previews/{id}{ext}".format(id=instance.id, ext=extension.lower())

    id = models.UUIDField(default=uuid.uuid4, primary_key=True, unique=True, editable=False)

    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, verbose_name='GIS course')
    semester = models.CharField(max_length=20, choices=SEMESTER_CHOICES, verbose_name='semester')

    acad_year = models.CharField(max_length=9, validators=[validate_acad_year],
                                 verbose_name='academic year')
    title = models.CharField(max_length=500, verbose_name='title of GIS project')

    topics = models.ManyToManyField(Topic, verbose_name='topic keyword(s)')
    subtopics = models.ManyToManyField(SubTopic, verbose_name='sub-topic keyword(s)')
    methods = models.ManyToManyField(Method, verbose_name='methods')

    geoname_ids = models.ManyToManyField(GeoNameId, blank=True, verbose_name='geonames')

    '''
    pdf file of poster is uploaded into pdf_poster. 
    the upload_path_handler determines where the file is stored (prepended by MEDIA_ROOT)
    '''

    pdf_poster = models.FileField(verbose_name='poster PDF or project screenshot',
                                  validators=[FileExtensionValidator(['pdf', 'png', 'jpg', 'gif', 'tif', 'jpeg'])],
                                  upload_to=upload_path_handler, storage=storage)

    thumbnail_status = models.CharField(max_length=10, blank=True, default='unset')

    is_web_project = models.BooleanField(default=False)
    web_project_url = models.URLField(max_length=500, null=True, blank=True)

    release_form = models.BooleanField(default=True, verbose_name='I agree')
    enter_expo = models.BooleanField(verbose_name='Include my project in the GIS Expo event', default=True)
    is_winner = models.BooleanField(verbose_name='poster winner', default=False)

    reviewed = models.BooleanField(default=False)
    printed = models.BooleanField(verbose_name="My poster is printed", default=False)

    # how the poster should be boosted in the rankings
    ranking = models.IntegerField(default=3, validators=[MaxValueValidator(5), MinValueValidator(1)])

    # created_by = models.ForeignKey(User, related_name='+', null=True, blank=True, on_delete=models.SET_NULL)
    created_by = models.CharField(max_length=10, null=True, blank=True)
    created_date = models.DateTimeField(auto_now_add=True)

    #last_modified_by = models.ForeignKey(User, related_name='+', null=True, blank=True, on_delete=models.SET_NULL)
    last_modified_by = models.CharField(max_length=10, null=True, blank=True)
    last_modified = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=['title'])]

    def __str__(self):
        return self.title + ': ' + self.semester + ' ' + str(self.acad_year)


class StudentInfo(models.Model):
    class Meta:
        verbose_name_plural = "student info"
        indexes = [models.Index(fields=['last_name'])]

    first_name = models.CharField(max_length=200, verbose_name='first name')
    last_name = models.CharField(max_length=200, verbose_name='last name')

    degree = models.ManyToManyField(Degree, verbose_name='degree')
    school = models.ManyToManyField(School, verbose_name='school name')
    department = models.ManyToManyField(Department, verbose_name='department(s)')

    elist = models.BooleanField(default='True', verbose_name='Would you like to stay on the Tufts GIS Job elist?')

    poster = models.ForeignKey(Poster, on_delete=models.CASCADE)

    def __str__(self):
        return self.last_name + ', ' + self.first_name
