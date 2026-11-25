from django.core.paginator import Paginator
from django.db import models
import json
import os


class SolrArchiver:
    def __init__(self, model_processor, path='models/'):
        if model_processor is None:
            raise Exception('model_processor with method to_solr required')
        self.path = path
        self.model_processor = model_processor

    def model_to_doc(self, model):
        return self.model_processor.to_solr(model)

    def write_models(self, obj):
        if issubclass(type(obj), models.Model):
            # argument is a single Model instance
            self.write_models([obj])
        elif issubclass(type(obj), models.query.QuerySet):
            # argument is a QuerySet
            p = Paginator(obj.order_by('id'), per_page=50)
            for i in p.page_range:
                page = p.page(i)
                docs = []
                for k in page.object_list:
                    doc = self.model_to_doc(k)
                    doc['acad_year_sort_dt'] = ''
                    doc['semester_sort_dt'] = ''
                    if doc is not None:
                        with open(os.path.join(self.path, f"{doc['id']}.json"), 'w') as f:
                            json.dump(doc, f, indent=4)
        else:
            raise Exception('this function requires a django Model or QuerySet')

