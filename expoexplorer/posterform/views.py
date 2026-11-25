import json
import csv
from datetime import datetime
from django.contrib.auth.decorators import user_passes_test
from django.http.response import HttpResponse, JsonResponse
from constance import config

from .model_to_doc_processor import PosterModelDocProcessor
from .model_to_solr_processor import PosterModelProcessor
from .model_to_csv_processor import PosterModelToCSVProcessor
from .index_solr import SolrIndexer
from .convert_solr import SolrConverter
from .generate_thumbs import ThumbGenerator
from .models import Poster
from .geonames_client import GeoNamesClient

import os
# Create your views here.

'''
def test_attr(request):
    test = []
    for k in os.environ:
        test.append(k)
    return JsonResponse({'env_vars': test, 'remote_user': request.META['REMOTE_USER']})
'''

@user_passes_test(lambda u: u.is_superuser)
def reindex_posters(request):
    proc = PosterModelProcessor()
    si = SolrIndexer(config.SOLR_URL, proc)
    # posters will be paged, so order by is needed
    # posters = Poster.objects.filter(reviewed=True).order_by('id')
    posters = Poster.objects.all().order_by('id')
    si.clear_collection()
    si.add_models(posters)
    return HttpResponse("Posters reindexed")


@user_passes_test(lambda u: u.is_superuser)
def csv_export(request):
    acad_year = request.GET.get('acad_year', '')
    start_date = request.GET.get('updated_since', '01-01-1999')
    projects = None
  
    if len(acad_year) == 0:
        projects = Poster.objects.filter(last_modified__date__gte=datetime.strptime(start_date, '%m-%d-%Y')).order_by('id').prefetch_related()
    else:
        projects = Poster.objects.filter(last_modified__date__gte=datetime.strptime(start_date, '%m-%d-%Y'), acad_year=acad_year).order_by('id').prefetch_related()

    sc = SolrConverter(PosterModelToCSVProcessor())
    data = sc.convert(projects)
    field_names = data[0].keys()
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename=gis_projects.csv'
    writer = csv.writer(response)

    writer.writerow(field_names)
    for obj in data:
        row = [obj[field] for field in field_names]
        if row:
            writer.writerow(row)

    return response


#@user_passes_test(lambda u: u.is_superuser)
def poster_metadata(request):
    #posters = Poster.objects.all().order_by('id').prefetch_related('geoname_ids')
    posters = Poster.objects.all().order_by('id').prefetch_related()
    sc = SolrConverter(PosterModelDocProcessor())
    return HttpResponse(json.dumps(sc.convert(posters)), content_type='application/json')
 

class ThumbnailView:
    @user_passes_test(lambda u: u.is_superuser)
    def generate_thumbnails(request):
        posters = Poster.objects.all()
        for p in posters:
            try:
                tg = ThumbGenerator()
                tg.generate(p, overwrite=False)
            except Exception as e:
                print(e)
                print('failed to generate {}'.format(str(p.id)))
        return HttpResponse()


class GeonamesQuery:

    def name_query(request):
        """
        queries geonames for given location name;
        :return:
        """
        #initial variables
        name = request.GET.get('term', '')

        fc = request.GET.get('feature_class', '')

        username = config.GEONAMES_API_KEY  # make a geonames username

        gn = GeoNamesClient(token=username)

        # run query, read output, and parse json response

        json_resp = gn.search_name(name, feature_classes=fc.split(','))
        place_list = []

        # check to make sure there is a response to avoid keyerror
        if json_resp.get('totalResultsCount') < 1:
            raise Exception('no results')

        for place in json_resp.get('geonames'):
            display = GeoNamesClient.get_display(place)
            country = place.get('countryCode', '')
            place_list.append({'id': place['geonameId'], 'value': place['geonameId'], 'text': display,
                               'country': country})

        response = {'results': place_list}
        return HttpResponse(json.dumps(response), content_type='application/json')

    def id_query(request, id):
        """
        queries geonames for given geonames id
        :param id:
        :return:
        """
        #initial variables
        # id = request.GET.get('id', '')
        username = config.GEONAMES_API_KEY  # make a geonames username

        gn = GeoNamesClient(token=username)
        json_resp = gn.get_entry(id, 'medium')

        # run query, read output, and parse json response

        # check to make sure there is a response to avoid keyerror
        if 'status' in json_resp:
            display = json_resp['status']['message']
        else:
            display = GeoNamesClient.get_display(json_resp)

        response = {'id': id, 'label': display}

        return HttpResponse(json.dumps(response), content_type='application/json')
