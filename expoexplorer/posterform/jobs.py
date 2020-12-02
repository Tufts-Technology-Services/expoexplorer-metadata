from django_rq import job
from .generate_thumbs import ThumbGenerator
from .models import Poster
from .model_to_solr_processor import PosterModelProcessor
from .index_solr import SolrIndexer
from constance import config


@job('reindex')
def reindex_all():
    proc = PosterModelProcessor()
    si = SolrIndexer(config.SOLR_URL, proc)
    # posters will be paged, so order by is needed                                                                                                                    
    posters = Poster.objects.filter(reviewed=True, release_form=True).order_by('id')                                                                                
    # posters = Poster.objects.filter(release_form=True).order_by('id')                                                                                                    
    si.clear_collection()
    si.add_models(posters)


@job('thumbnail')
def process_thumbnails(model):

    try:
        model.thumbnail_status = 'processing'
        model.save()

        tg = ThumbGenerator()
        tg.generate(model)

        model.thumbnail_status = 'complete'
        model.save()

    except Exception as e:
        print(e)
        model.thumbnail_status = 'failed'
        model.save()
