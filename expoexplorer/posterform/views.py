import json

from django.contrib.auth.decorators import user_passes_test
from django.http.response import HttpResponse, JsonResponse
from constance import config

from .model_to_solr_processor import PosterModelProcessor
from .index_solr import SolrIndexer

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


class ThumbnailView:
    @user_passes_test(lambda u: u.is_superuser)
    def generate_thumbnails(reguest):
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
