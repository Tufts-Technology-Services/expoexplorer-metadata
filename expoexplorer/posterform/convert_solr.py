from django.core.paginator import Paginator
from django.db import models
from constance import config


class SolrConverter:
    def __init__(self, model_processor, page_size=50):
        self.page_size = page_size
        if model_processor is None:
            raise Exception('model_processor with method to_solr required')
        self.model_processor = model_processor

    def convert(self, models):
        return [self.model_to_doc(i) for i in models]

    def model_to_doc(self, model):
        doc = self.model_processor.to_solr(model)
        return doc

