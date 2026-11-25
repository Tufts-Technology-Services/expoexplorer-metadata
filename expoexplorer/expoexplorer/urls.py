"""
URL configuration. The app is served at the site root of datalab-projects.it.tufts.edu.

https://docs.djangoproject.com/en/6.1/topics/http/urls/
"""
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic.base import RedirectView

urlpatterns = [
    path('grappelli/', include('grappelli.urls')),  # grappelli URLS
    # Before admin/: since Django 3.2 the admin's catch-all view would 404 these URLs.
    # RequireSuperuserMiddleware limits them to superusers.
    path('admin/django-rq/', include('django_rq.urls')),
    path('admin/', admin.site.urls),
    path('posters/', include('posterform.urls')),
    re_path(r'^$', RedirectView.as_view(url='/admin/posterform/poster', permanent=False), name='index')
]
