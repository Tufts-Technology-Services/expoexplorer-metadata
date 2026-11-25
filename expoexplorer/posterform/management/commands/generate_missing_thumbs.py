from django.core.management.base import BaseCommand
from posterform.jobs import generate_missing_thumbnails
from posterform.models import Poster


class Command(BaseCommand):
    def handle(self, *args, **kwargs):
        posters = Poster.objects.all()
        print('...generating missing preview images')
        for f in posters:
            generate_missing_thumbnails(f.pk)
