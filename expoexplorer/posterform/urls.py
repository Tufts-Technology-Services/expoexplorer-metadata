from django.urls import re_path

from . import views

urlpatterns = [
    re_path(r'^api/geonames/name', views.GeonamesQuery.name_query, name='geonames_name_query'),
    re_path(r'^api/geonames/id/(?P<id>[-\w]+)', views.GeonamesQuery.id_query, name='geonames id_query'),
    re_path(r'^api/generatethumbs', views.ThumbnailView.generate_thumbnails, name='generate_thumbnails'),
    re_path(r'^api/export', views.csv_export, name='csv_export'),
    re_path(r'^api/metadata', views.poster_metadata, name='poster_metadata')
    #url(r'^api/test', views.test_attr, name='attr_test')
]
