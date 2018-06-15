from django.contrib import admin
from .models import Course, CourseCode, Method, Topic, SubTopic, Department, School, Degree, Poster
# Register your models here.

admin.site.register(CourseCode)
admin.site.register(Course)
admin.site.register(Method)
admin.site.register(Topic)
admin.site.register(SubTopic)
admin.site.register(Department)
admin.site.register(School)
admin.site.register(Degree)
admin.site.register(Poster)