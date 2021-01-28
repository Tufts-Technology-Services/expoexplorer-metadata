from django.conf.urls import url

from . import views

urlpatterns = [
    url(r'^api/geonames/name', views.GeonamesQuery.name_query, name='geonames_name_query'),
    url(r'^api/geonames/id/(?P<id>[-\w]+)', views.GeonamesQuery.id_query, name='geonames id_query'),
    url(r'^api/generatethumbs', views.ThumbnailView.generate_thumbnails, name='generate_thumbnails'),
    url(r'^api/reindex', views.reindex_posters, name='reindex_posters')
    #url(r'^api/test', views.test_attr, name='attr_test')
]
