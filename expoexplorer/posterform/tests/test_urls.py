import json
from unittest import mock

from django.http import HttpResponse
from django.test import TestCase

from .records import create_staff_user, create_superuser


class IndexTests(TestCase):
    def test_root_redirects_to_poster_admin(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/admin/posterform/poster')


class RqDashboardTests(TestCase):
    def test_anonymous_user_is_sent_to_shibboleth_login(self):
        response = self.client.get('/admin/django-rq/')

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/Shibboleth.sso/Login?target=/admin/django-rq/')

    def test_staff_user_is_forbidden(self):
        self.client.force_login(create_staff_user('staff1', 'poster_admin'))

        response = self.client.get('/admin/django-rq/')

        self.assertEqual(response.status_code, 403)

    @mock.patch('django_rq.stats_views.render', return_value=HttpResponse('dashboard'))
    @mock.patch('django_rq.stats_views.get_cron_schedulers', return_value=[])
    @mock.patch('django_rq.stats_views.get_scheduler_statistics', return_value={})
    @mock.patch('django_rq.stats_views.get_statistics', return_value={})  # the real one connects to Redis
    def test_superuser_can_view_dashboard(self, *_mocks):
        self.client.force_login(create_superuser())

        response = self.client.get('/admin/django-rq/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'dashboard')


class RqAdminIntegrationTests(TestCase):
    """django-rq 4 can register its dashboard inside the admin, where any staff user (every student) could reach it."""

    def test_dashboard_is_not_registered_in_admin(self):
        self.client.force_login(create_staff_user('student1', 'poster_user'))

        response = self.client.get('/admin/django_rq/dashboard/')

        self.assertEqual(response.status_code, 404)


class GeonamesApiTests(TestCase):
    @mock.patch('posterform.views.GeoNamesClient.search_name')
    def test_name_query_returns_select2_results(self, search_name):
        search_name.return_value = {
            'totalResultsCount': 1,
            'geonames': [{'geonameId': 4930956, 'name': 'Boston', 'adminCode1': 'MA', 'countryCode': 'US',
                          'fcl': 'P'}],
        }

        response = self.client.get('/posters/api/geonames/name', {'term': 'Boston', 'feature_class': 'A,P'})

        self.assertEqual(response.status_code, 200)
        search_name.assert_called_once_with('Boston', feature_classes=['A', 'P'])
        [result] = json.loads(response.content)['results']
        self.assertEqual(result['id'], 4930956)
        self.assertEqual(result['country'], 'US')
        self.assertEqual(result['text'], 'Boston, MA (US city)')

    @mock.patch('posterform.views.GeoNamesClient.get_entry')
    def test_id_query_returns_label(self, get_entry):
        get_entry.return_value = {'geonameId': 4930956, 'name': 'Boston', 'adminCode1': 'MA', 'countryCode': 'US',
                                  'fcl': 'P'}

        response = self.client.get('/posters/api/geonames/id/4930956')

        self.assertEqual(response.status_code, 200)
        body = json.loads(response.content)
        self.assertEqual(body['id'], '4930956')
        self.assertEqual(body['label'], 'Boston, MA (US city)')
