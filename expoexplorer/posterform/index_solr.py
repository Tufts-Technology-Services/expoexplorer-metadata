import pysolr
from django.core.paginator import Paginator
from django.db import models
from constance import config


class SolrIndexer:
    def __init__(self, solr_url, model_processor, page_size=50):
        auth = None
        if len(config.SOLR_USER) > 0 and len(config.SOLR_PASSWD) > 0:
            auth = (config.SOLR_USER, config.SOLR_PASSWD)
        if auth is None:
            self.solr = pysolr.Solr(solr_url)
        else:
            self.solr = pysolr.Solr(solr_url, auth=auth)
        self.page_size = page_size
        if model_processor is None:
            raise Exception('model_processor with method to_solr required')
        self.model_processor = model_processor

    def model_to_doc(self, model):
        return self.model_processor.to_solr(model)

    def add_models(self, obj):
        if issubclass(type(obj), models.Model):
            # argument is a single Model instance
            self.add_docs([self.model_to_doc(obj)])
        elif issubclass(type(obj), models.query.QuerySet):
            # argument is a QuerySet
            p = Paginator(obj.order_by('id'), per_page=self.page_size)
            for i in p.page_range:
                page = p.page(i)
                docs = []
                for k in page.object_list:
                    doc = self.model_to_doc(k)
                    if doc is not None:
                        docs.append(doc)
                self.add_docs(docs)
        else:
            raise Exception('this function requires a django Model or QuerySet')

    def remove_models(self, obj):
        doc_ids = []
        if issubclass(type(obj), models.Model):
            doc_ids.append(obj.id)
        elif issubclass(type(obj), models.query.QuerySet):
            for i in obj:
                doc_ids.append(i.id)
        else:
            raise Exception('this function requires a django Model or QuerySet')

        self.remove_docs(doc_ids)

    def add_docs(self, docs):
        # the add method has commit=True by default
        if len(docs) > 0:
            self.solr.add(docs)

    def remove_docs(self, doc_ids):
        self.solr.delete(id=doc_ids)

    def clear_collection(self):
        self.solr.delete(q='*:*')

