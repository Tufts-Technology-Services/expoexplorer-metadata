from django_rq import job
from .generate_thumbs import ThumbGenerator
from .models import Poster
from .model_to_solr_processor import PosterModelProcessor
from .index_solr import SolrIndexer
from constance import config
import logging


@job('reindex')
def reindex_all():
    logger = logging.getLogger('django.jobs.reindex_all')
    try:
        proc = PosterModelProcessor()
        si = SolrIndexer(config.SOLR_URL, proc)
        # posters will be paged, so order by is needed                                                                                                                    
        posters = Poster.objects.filter(reviewed=True, release_form=True).order_by('id')                                                                                
        # posters = Poster.objects.filter(release_form=True).order_by('id')                                                                                                    
        si.clear_collection()
        si.add_models(posters)
    except Exception as e:
        logger.error(str(e))
        raise e


@job('thumbnail')
def process_thumbnails(model):
    logger = logging.getLogger('django.jobs.process_thumbnails')
    try:
        #model.thumbnail_status = 'processing'
        Poster.objects.filter(pk=model.id).update(thumbnail_status='processing')

        tg = ThumbGenerator()
        m = tg.generate(model)

        Poster.objects.filter(pk=model.id).update(thumbnail_status='complete')
        return m
    except Exception as e:
        print(e)
        logger.error(str(e))
        Poster.objects.filter(pk=model.id).update(thumbnail_status='failed')
        raise e


@job('missing_thumbnails')
def generate_missing_thumbnails(model):
    logger = logging.getLogger('django.jobs.missing_thumbnails')
    try:
        tg = ThumbGenerator()
        msg = tg.generate(model, overwrite=False)
        
        if len(msg) > 0:
            Poster.objects.filter(pk=model.id).update(thumbnail_status='complete')
        return msg

    except Exception as e:
        print(e)
        Poster.objects.filter(pk=model.id).update(thumbnail_status='failed')
        logger.error(str(e))
        raise e
