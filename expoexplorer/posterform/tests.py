from django.test import TestCase

# Create your tests here.
from .index_solr import SolrIndexer
from .model_to_solr_processor import PosterModelProcessor
from .models import Poster


def test_solr_export():
    p = Poster.objects.all()[0]
    mp = PosterModelProcessor()
    solr_doc = mp.to_solr(p)
    print(solr_doc)


def test_index_one():
    p = Poster.objects.all()[0]
    mp = PosterModelProcessor()
    si = SolrIndexer(solr_url='http://localhost:8983/solr/posters', model_processor=mp)
    si.add_models(p)


def test_index_all():
    p = Poster.objects.all()
    mp = PosterModelProcessor()
    si = SolrIndexer(solr_url='http://localhost:8983/solr/posters', model_processor=mp)
    si.add_models(p)
