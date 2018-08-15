import requests
from constance import config

"""
This application expects a solr schema with standard dynamic fields, plus a configured spatial recursive prefix tree 
field called 'location_wkt'. This field should have POINT or ENVELOPE WKT. Use empty SOLR_USER or SOLR_PASSWD if the
solr instance is not protected by auth.
"""


def post_to_schema(payload):
    url = config.SOLR_URL
    auth = None
    if len(config.SOLR_USER) > 0 and len(config.SOLR_PASSWD) > 0:
        auth = (config.SOLR_USER, config.SOLR_PASSWD)
    if auth is None:
        r = requests.post(url + '/schema', json=payload)
    else:
        r = requests.post(url + '/schema', json=payload, auth=auth)
    print(r.content)


def add_copy_fields():
    """
    fields to copy to _text_ for free text search.
    :return:
    """
    sources = ['*_ss', 'acad_year_s', 'title_s', 'course_s', 'semester_s']
    for s in sources:
        payload = {
            'add-copy-field': {
                'source': s,
                'dest': '_text_'
            }
        }
        post_to_schema(payload)


def add_srpt_wkt_bbox():
    payload = {
        'add-field-type': {
            'name': 'location_rpt_dateline',
            'class': 'solr.SpatialRecursivePrefixTreeFieldType',
            'spatialContextFactory': 'JTS',
            'datelineRule': 'ccwRect',
            'geo': 'true',
            'prefixTree': 'quad',
            'distErrPct': '0.025',
            'maxDistErr': '0.001',
            'distanceUnits': 'kilometers',
            'format': 'WKT'
        },
        'add-field': {
            'name': 'location_wkt',
            'type': 'location_rpt_dateline'
        }
    }
    post_to_schema(payload)