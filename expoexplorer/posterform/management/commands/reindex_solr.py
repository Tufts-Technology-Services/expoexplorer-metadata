from django.core.management.base import BaseCommand
from posterform.jobs import reindex_all


class Command(BaseCommand):
    def handle(self, *args, **kwargs):
        print('...re-indexing posters')
        reindex_all()        
