from .geonames_client import GeoNamesClient
from .models import GeoNameId
from constance import config
import requests


def get_year(acad_year, semester):
    if semester.lower() == 'fall':
        return acad_year[:4]
    else:
        # handle spring and summer
        return acad_year[5:]


def get_academic_year(semester, year):
    """
    takes in a semester as a string and a year and returns the school-year
    range as a string. for use in constructing path information, etc.

    :param semester:
    :param year:
    :return:
    """
    if semester.lower() == 'fall':
        next_year = int(year) + 1
        return str(year) + '-' + str(next_year)
    else:
        # handle spring and summer
        prev_year = int(year) - 1
        return str(prev_year) + '-' + str(year)


def yes_no_to_bool(val):
    return val.lower().strip() == 'yes'


def split_name(name):
    if ',' in name:
        name_list = name.split(',')
        return {'last_name': name_list[0].strip(), 'first_name': name_list[1].strip()}
    elif ' ' in name:
        # different cases: Van, de, De, "John R Hoopes IV", "Johan Van De Ven", "Samuel` Bollier"
        # remove extra whitespace
        if name == 'John R Hoopes IV':
            return {'last_name': 'Hoopes', 'first_name': 'John R.'}
        if name == 'Johan Van De Ven':
            return {'last_name': 'Van De Ven', 'first_name': 'Johan'}
        if name == 'Samuel` Bollier':
            return {'last_name': 'Bollier', 'first_name': 'Samuel'}
        name_list = name.split(' ')
        first = name_list.pop(0)
        last = None
        if len(name_list) > 1:
            # handle last, etc.
            last = name_list.pop()
            if last.replace('.', '').upper() in ['I', 'II', 'III', 'IV', 'JR', 'SR']:
                # ignore suffixes for our purposes
                last = name_list.pop()
            if len(name_list) > 0:
                # handle middle, etc.
                middle = name_list.pop()
                if middle in ['Van', 'de', 'da', 'di', 'De', 'Di', 'De', 'Von']:
                    # should go with last name (lower case van and von should go with first name, per MLA)
                    last = middle + ' ' + last
                else:
                    # should go with first name
                    if len(name_list) > 0:
                        first = first + ' ' + ' '.join(name_list) + ' ' + middle
                    else:
                        first = first + ' ' + middle

        else:
            # remainder must be last name
            last = name_list.pop()
        first = first.replace('  ', ' ').strip()
        last = last.replace('  ', ' ').strip()
        return {'last_name': last, 'first_name': first}
    else:
        print('name has no spaces: {}'.format(name))
        return None


def download_from_url(url, target_path):
    response = requests.get(url, stream=True)
    handle = open(target_path, "wb")
    for chunk in response.iter_content(chunk_size=512):
        if chunk:  # filter out keep-alive new chunks
            handle.write(chunk)


def geonames_to_wkt(gn_entry):
    wkt = ''
    # precision for coordinates
    p = 6
    geom_type = ''
    if 'bbox' in gn_entry:
        geom_type = 'bbox'
        bb = gn_entry['bbox']
        e = round(bb['east'], p)
        s = round(bb['south'], p)
        w = round(bb['west'], p)
        n = round(bb['north'], p)
        wkt = 'ENVELOPE({0}, {1}, {2}, {3})'.format(w, e, n, s)
    else:
        geom_type = 'point'
        wkt = 'POINT({0} {1})'.format(round(float(gn_entry['lng']), p), round(float(gn_entry['lat']), p))
    return wkt, geom_type


def add_geoname_record(gn_id):
    # print('adding new gn')
    # this is a new geonames id for the system, so we need to do a lookup and add a record
    username = config.GEONAMES_API_KEY  # make a geonames username
    gn = GeoNamesClient(token=username, pause=0.5)
    json_resp = gn.get_entry(gn_id, 'medium', retry_attempts=2)
    # run query, read output, and parse json response

    # check to make sure there is a response to avoid keyerror
    if 'status' not in json_resp:
        obj, created = GeoNameId.objects.get_or_create(id=gn_id)
        obj.display = GeoNamesClient.get_display(json_resp)
        obj.feature_class = json_resp.get('fcl', '')
        obj.feature_code = json_resp.get('fcode', '')
        obj.country_code = json_resp.get('countryCode', '')
        obj.country_name = json_resp.get('countryName', '')
        obj.toponym = json_resp.get('toponymName', '')

        obj.location_wkt = geonames_to_wkt(json_resp)[0]
        obj.save()
    else:
        print('failed to create geonames id object')


def upsert_geoname(gn_id):
    try:
        GeoNameId.objects.get(pk=gn_id)
    except GeoNameId.DoesNotExist:
        add_geoname_record(gn_id)



