import json
from unittest import mock

from django.db import DatabaseError
from django.test import TestCase


class HealthCheckTests(TestCase):
    """/health/ is used by monitoring (through httpd) and by the container's podman probes (on localhost)."""

    def test_reports_ok_without_login_and_from_any_host(self):
        response = self.client.get('/health/', HTTP_HOST='127.0.0.1:8000')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {'health': 'OK'})

    def test_unhealthy_when_database_is_unreachable(self):
        with mock.patch('expoexplorer.health.connection') as connection:
            connection.cursor.side_effect = DatabaseError('connection refused')

            response = self.client.get('/health/', HTTP_HOST='127.0.0.1:8000')

        self.assertEqual(response.status_code, 503)
