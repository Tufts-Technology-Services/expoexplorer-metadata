from django.core.management.base import BaseCommand
from posterform.jobs import process_thumbnails
from posterform.models import Poster


class Command(BaseCommand):
    def handle(self, *args, **kwargs):
        failed = Poster.objects.filter(thumbnail_status='failed')
        print('...re-processing {} preview images'.format(len(failed)))
        for f in failed:
            process_thumbnails.delay(f)        
