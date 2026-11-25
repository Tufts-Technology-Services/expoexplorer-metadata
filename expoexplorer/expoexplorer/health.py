from django.db import DatabaseError, connection
from django.http import JsonResponse

HEALTH_CHECK_PATH = '/health/'


class HealthCheckMiddleware:
    """
    Answers /health/ (httpd limits it to campus addresses) and the container's probes. It runs first
    so that the check needs no login and is not subject to ALLOWED_HOSTS: podman probes the container
    on localhost.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info != HEALTH_CHECK_PATH:
            return self.get_response(request)
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
        except DatabaseError:
            return JsonResponse({'health': 'database unavailable'}, status=503)
        return JsonResponse({'health': 'OK'})
