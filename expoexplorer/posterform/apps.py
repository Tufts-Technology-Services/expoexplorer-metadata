from django.apps import AppConfig


class PosterformConfig(AppConfig):
    name = 'posterform'

    def ready(self):
        import posterform.signals


