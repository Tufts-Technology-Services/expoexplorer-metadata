from django import forms
from django.contrib import admin
from django.contrib.auth.models import Group

from .forms import PosterForm, StudentInfoForm
from .export import ExportCsvMixin
from .models import CourseCode, Course, Method, Topic, SubTopic, Department, School, Degree, Poster, StudentInfo
from django.utils.safestring import mark_safe
from django.conf import settings
import time
from .jobs import process_thumbnails


# Register your models here.


@admin.register(StudentInfo)
class StudentInfoAdmin(admin.ModelAdmin):

    def is_admin(self, request):
        """
        returns true if user is in the 'poster_admin' group or is a superuser
        :param request:
        :return:
        """
        query_set = Group.objects.filter(user=request.user)
        admin = False
        for g in query_set:
            if g.name == 'poster_admin':
                admin = True
        return admin or request.user.is_superuser

    def get_queryset(self, request):
        """
        if the user is not an admin, the queryset they have access to via the admin interface is
        limited to records they created. After the metadata is reviewed the student is no longer able to access.
        :param request:
        :return:
        """
        qs = super(StudentInfoAdmin, self).get_queryset(request)

        if self.is_admin(request):
            return qs
        posters = Poster.objects.filter(created_by=request.user.username, reviewed=False)
        return qs.filter(poster__in=posters)


@admin.register(Degree)
class DegreeAdmin(admin.ModelAdmin):
    list_display = ('name', 'active',)
    list_filter = ('active',)


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ('name', 'active',)
    list_filter = ('active',)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'active',)
    list_filter = ('active',)


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ('name', 'active',)
    list_filter = ('active',)


@admin.register(SubTopic)
class SubTopicAdmin(admin.ModelAdmin):
    list_display = ('name', 'active',)
    list_filter = ('active',)


@admin.register(Method)
class MethodAdmin(admin.ModelAdmin):
    list_display = ('name', 'active',)
    list_filter = ('active',)


class CourseCodeInline(admin.StackedInline):
    model = CourseCode


class StudentInfoInline(admin.StackedInline):
    model = StudentInfo
    form = StudentInfoForm
    filter_horizontal = ['department']

    def get_extra(self, request, obj=None, **kwargs):
        extra = 1
        if obj:
            if obj.studentinfo_set is None or obj.studentinfo_set.count() > 0:
                extra = 0
        return extra

    verbose_name = 'Student'
    verbose_name_plural = 'Students'
    inline_classes = ('grp-collapse grp-open',)


@admin.register(Course)
class CourseNameAdmin(admin.ModelAdmin):
    def code_display(self, obj):
        codes = CourseCode.objects.filter(course=obj, active=True)
        if len(codes) == 0:
            return ''
        return ", ".join([
            code.code for code in codes
        ])

    code_display.short_description = "Course Codes"

    inlines = [CourseCodeInline]
    list_display = ('code_display', 'name',)


def course_display(obj):
    if obj is None:
        return ''
    codes = CourseCode.objects.filter(course=obj, active=True)
    codes_display = ''
    if len(codes) > 0:
        codes_display = ", ".join([
            code.code for code in codes
        ])
    if len(codes_display) > 0:
        codes_display = codes_display + ': '
    return "{0}{1}".format(codes_display, obj.name)


class CoursesChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return course_display(obj)


@admin.register(Poster)
class PosterAdmin(admin.ModelAdmin, ExportCsvMixin):
    form = PosterForm
    inlines = [StudentInfoInline]

    list_display_links = ('list_thumbnail', 'title')
    list_max_show_all = 300
    list_per_page = 50

    def is_admin(self, request):
        """
        returns true if user is in the 'poster_admin' group or is a superuser
        :param request:
        :return:
        """
        query_set = Group.objects.filter(user=request.user)
        admin = False
        admin_roles = ['poster_admin', 'poster_editor']
        for g in query_set:
            if g.name in admin_roles:
                admin = True
        return admin or request.user.is_superuser

    def get_role(self, request):
        groups = Group.objects.filter(user=request.user)
        role = 'viewer'
        if request.user.is_superuser:
            return 'admin'
        for g in groups:
            if g.name.endswith('_admin'):
                return 'admin'
            elif g.name.endswith('_editor'):
                role = 'editor'
        return role

    def get_queryset(self, request):
        """
        if the user is not an admin, the queryset they have access to via the admin interface is
        limited to records they created. After the metadata is reviewed the student is no longer able to access.
        :param request:
        :return:
        """
        qs = super(PosterAdmin, self).get_queryset(request)

        if self.is_admin(request):
            return qs
        return qs.filter(created_by=request.user, reviewed=False)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # custom label for course field
        if db_field.name == 'course':
            return CoursesChoiceField(queryset=Course.objects.all())
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def created(self, obj):
        """
        label to display created by and date
        :param obj:
        :return:
        """

        def get_by(obj):
            cb = None
            if obj.created_by:
                cb = obj.created_by
            return cb or ''

        def get_date(obj):
            if obj.created_date:
                return 'on {}'.format(str(obj.created_date))
            else:
                return ''

        return mark_safe('<span>' + get_by(obj) + ' ' + get_date(obj) + '</span>')

    def modified(self, obj):
        """
        label to display modified by and date
        :param obj:
        :return:
        """

        def get_by(obj):
            lm = None
            if obj.last_modified_by:
                lm = obj.last_modified_by
            return lm or ''

        def get_date(obj):
            if obj.last_modified:
                return 'on {}'.format(str(obj.last_modified))
            else:
                return ''

        return mark_safe('<span>' + get_by(obj) + ' ' + get_date(obj) + '</span>')

    def cache_buster(self):
        """
        return a hash to append to an image url to break browser caching. uses epoch milliseconds. tried to use
        last_modified, so some caching could be used, but would get into a bad state if the list view was requested
        before thumbnail creation completely finished. (shouldn't happen, but it did)
        :param obj:
        :return:
        """
        return '#' + str(time.time())

    def show_thumbnail(self, obj):
        """
        if a pdf has been uploaded, show a thumbnail preview
        :param obj:
        :return:
        """
        if obj.pk and obj.pdf_poster:
            if obj.thumbnail_status == 'complete':
                url = settings.MEDIA_URL + 'thumbs/1500/' + str(obj.id) + '.png' + self.cache_buster()
                pdf_url = settings.MEDIA_URL + 'pdf/' + str(obj.id) + '.pdf'
                img = '<img src="' + url + '" style="max-width: 500px;max-height: 500px;"/>'
                return mark_safe('<a href="' + pdf_url + '">' + img + '</a>')

            elif obj.thumbnail_status == 'processing':
                url = settings.STATIC_URL + 'img/processing.gif'
                return mark_safe('<img src="' + url + '"/>')
            elif obj.thumbnail_status == 'failed':
                return mark_safe('<span>thumbnail processing failed!</span>')
            elif obj.thumbnail_status == 'unset':
                return mark_safe('<span>thumbnail not processed</span>')

        else:
            if obj.is_web_project:
                return mark_safe('<span>no project screen capture uploaded</span>')
            else:
                return mark_safe('<span>no pdf uploaded</span>')

    show_thumbnail.short_description = 'thumbnail'

    def list_thumbnail(self, obj):
        """
        if a pdf or preview image has been uploaded, show a thumbnail preview in the list view

        :param obj:
        :return:
        """
        if obj.pk and obj.pdf_poster:
            if obj.thumbnail_status == 'complete':
                url = settings.MEDIA_URL + 'thumbs/300/' + str(obj.id) + '.png' + self.cache_buster()
                return mark_safe('<img src="' + url + '"/>')
            elif obj.thumbnail_status == 'processing':
                url = settings.STATIC_URL + 'img/processing.gif'
                return mark_safe('<img src="' + url + '"/>')
            elif obj.thumbnail_status == 'failed':
                return mark_safe('<span>thumbnail processing failed!</span>')
            elif obj.thumbnail_status == 'unset':
                return mark_safe('<span>thumbnail not processed</span>')
        else:
            if obj.is_web_project:
                return mark_safe('<span>no project screen capture uploaded</span>')
            else:
                return mark_safe('<span>no pdf uploaded</span>')

    list_thumbnail.short_description = 'thumbnail'

    def course_display_list(self, obj):
        """
        custom course name display for the list view
        :param obj:
        :return:
        """

        return course_display(obj.course)

    course_display_list.admin_order_field = 'course'
    course_display_list.short_description = 'course'

    def topics_display(self, obj):
        topic_list = []
        for i in obj.topics.all():
            topic_list.append(i.name)
        return '; '.join(topic_list)

    topics_display.short_description = 'topics'

    def subtopics_display(self, obj):
        topic_list = []
        for i in obj.subtopics.all():
            topic_list.append(i.name)
        return '; '.join(topic_list)

    subtopics_display.short_description = 'subtopics'

    def methods_display(self, obj):
        topic_list = []
        for i in obj.methods.all():
            topic_list.append(i.name)
        return '; '.join(topic_list)

    methods_display.short_description = 'methods'

    def empty_str(self, s):
        if s is None or len(s.strip()) == 0:
            return ''
        else:
            return s

    def semester_display(self, obj):
        sem = self.empty_str(obj.semester)
        acad = self.empty_str(obj.acad_year)
        return sem + ' ' + acad

    semester_display.short_description = 'semester'
    # django 2.1 allows expressions in the admin_order_field, but grapelli doesn't yet support 2.1
    semester_display.admin_order_field = 'acad_year'

    students = {'obj': None, 'vals': None}

    def get_students(self, obj):
        """
        keep the student info lookup in memory, so we don't have to query more than once

        :param obj:
        :return:
        """
        if self.students['obj'] is None or self.students['obj'] != obj:
            self.students['obj'] = obj
            self.students['vals'] = StudentInfo.objects.filter(poster=obj)
        return self.students['vals']

    def name_display(self, obj):
        """
        display student names (list view)
        :param obj:
        :return:
        """
        s = self.get_students(obj)
        if s is None:
            return ''
        name_display = "; ".join([
            s.last_name + ', ' + s.first_name for s in s
        ])
        return name_display

    name_display.short_description = 'name(s)'

    def get_schools_for_student(self, s):
        """
        collate student schools
        :param s:
        :return:
        """
        schools = []
        for d in s.school.all():
            schools.append(str(d))
        return schools

    def schools_display(self, obj):
        """
        display student schools (list view)
        :param obj:
        :return:
        """
        s = self.get_students(obj)
        if s is None:
            return ''
        display = "; ".join([
            ','.join(self.get_schools_for_student(s)) for s in s
        ])
        return display

    schools_display.short_description = 'schools'

    def get_depts_for_student(self, s):
        """
        collate student departments
        :param s:
        :return:
        """
        depts = []
        for d in s.department.all():
            depts.append(str(d))
        return depts

    def departments_display(self, obj):
        """
        display student departments (list view)
        :param obj:
        :return:
        """
        s = self.get_students(obj)
        if s is None:
            return ''
        display = "; ".join([
            ','.join(self.get_depts_for_student(s)) for s in s
        ])
        return display

    departments_display.short_description = 'departments'

    readonly_fields = ['created', 'modified', 'show_thumbnail']

    search_fields = ['title', 'course__name', 'studentinfo__last_name', 'studentinfo__department__name']

    list_filter = ('course', 'topics', 'subtopics', 'methods', 'is_winner', 'reviewed',
                   'semester', 'acad_year', 'studentinfo__school', 'studentinfo__department',
                   'studentinfo__degree', 'release_form', 'studentinfo__elist', 'printed')

    def get_list_filter(self, request):
        if self.is_admin(request):
            list_filter = self.list_filter
        else:
            list_filter = ()
        return list_filter

    def get_list_display(self, request):
        if self.is_admin(request):
            list_display = ['list_thumbnail', 'title', 'name_display', 'semester_display', 'course_display_list',
                            'schools_display', 'departments_display',
                            'topics_display', 'subtopics_display', 'methods_display',
                            'reviewed', 'release_form', 'is_winner']
        else:
            list_display = ['list_thumbnail', 'title', 'name_display', 'semester_display', 'course_display_list',
                            'schools_display', 'departments_display',
                            'topics_display', 'subtopics_display', 'methods_display',
                            'release_form']
        return list_display

    filter_horizontal = ['subtopics']

    def get_fieldsets(self, request, *args, **kwargs):
        """
        creates different fieldsets based on whether the user is an admin
        :param request:
        :param args:
        :param kwargs:
        :return:
        """
        fieldsets = {
            'admin': (
                ('Students', {'classes': ('placeholder studentinfo_set-group',), 'fields': ()}),
                ('Course', {'fields': ('course', 'semester', 'acad_year')}),
                ('Project', {'fields': ('is_web_project', 'web_project_url', 'pdf_poster', 'show_thumbnail', 'title',
                                        'topics', 'subtopics', 'methods', 'geoname_ids')}),
                ('Info', {'fields': ('release_form', 'printed', 'ranking', 'is_winner', 'reviewed',
                                     'created', 'modified')})
            ),
            'editor': (
                ('Info', {'fields': ('show_thumbnail', 'release_form', 'printed', 'created', 'modified')}),
                ('Students', {'classes': ('placeholder studentinfo_set-group',), 'fields': ()}),
                ('Course', {'fields': ('course', 'semester', 'acad_year')}),
                ('Project', {'fields': ('is_web_project', 'web_project_url', 'pdf_poster', 'show_thumbnail', 'title',
                                        'topics', 'subtopics', 'methods', 'geoname_ids')})

            ),
            'viewer': (
                ('Students', {'classes': ('placeholder studentinfo_set-group',), 'fields': ()}),
                ('Course', {'fields': ('course', 'semester', 'acad_year')}),
                ('Project', {'fields': ('is_web_project', 'web_project_url', 'pdf_poster', 'show_thumbnail', 'title',
                                        'topics', 'subtopics', 'methods', 'geoname_ids')}),
                ('Release Form', {'fields': ('release_form',)})
            )
        }
        return fieldsets[self.get_role(request)]

    actions = ['export_as_csv']

    def save_model(self, request, obj, form, change):
        """
        override the save_model function to update 'created_by', 'last_modified_by', and generate thumbnails if pdf is
        in request.FILES
        :param request:
        :param obj:
        :param form:
        :param change:
        :return:
        """
        if not obj.pk:
            # Only set created_by during the first save.
            obj.created_by = request.user.username
        obj.last_modified_by = request.user.username
        super().save_model(request, obj, form, change)
        # we only want to generate thumbnails if a new pdf or screen caputure has been uploaded
        if 'pdf_poster' in request.FILES:
            # print('generating thumbnails')
            # generate thumbnails asynchronously
            process_thumbnails.delay(Poster.objects.get(pk=obj.pk))
