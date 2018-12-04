import requests
import time
import logging
from constance import config


class GeoNamesClient:
    """
    client to retrieve GeoNames info given an id.
    """
    def __init__(self, token=None, pause=0.3):
        """
        :param token: Geonames access token
        :param pause: pause between requests to the API (throttle)
        """
        self.access_token = token
        self.pause = pause
        self.logger = logging.getLogger('GeoNamesClient')

    def get_entry(self, geoname_id, style="full", retry_attempts=0):
        """
        get the raw response back from GeoNames as a dictionary

        :param geoname_id:
        :param style: API parameter that determines fields returned
        :param retry_attempts: how many times to retry the request if it fails
        :return:
        """
        # pause execution to prevent dos'ing the GeoNames server
        time.sleep(self.pause)

        params = {
            'username': self.access_token,
            'style': style,
            'geonameId': str(geoname_id)
        }
        gn_url = config.GEONAMES_ID_SEARCH_URL  # baseurl for geonames

        try:
            response = requests.get(gn_url, params=params, timeout=5)
        except requests.exceptions.Timeout as e:
            self.logger.error(e)
            if retry_attempts > 0:
                retry_attempts -= 1
                return self.get_entry(geoname_id, retry_attempts=retry_attempts)
            else:
                raise Exception('Timeout after specified retries.')

        if response.status_code == 200:
            return response.json()
        elif retry_attempts > 0:
            retry_attempts -= 1
            return self.get_entry(geoname_id, retry_attempts=retry_attempts)
        else:
            raise Exception('Status code: ' + str(response.status_code))

    def search_name(self, name, style="medium", max_rows=10, feature_classes=('P', 'A'),
                    retry_attempts=0):
        """
        get the raw response back from GeoNames as a dictionary

        :param feature_classes:
        :param max_rows:
        :param geoname_id:
        :param style: API parameter that determines fields returned
        :param retry_attempts: how many times to retry the request if it fails
        :return:
        """
        # pause execution to prevent dos'ing the GeoNames server
        time.sleep(self.pause)

        params = {
            'username': self.access_token,
            'style': style,
            'name_startsWith': name,
            'type': 'json',
            'maxRows': max_rows,
            'featureClass': feature_classes
        }

        gn_url = config.GEONAMES_NAME_SEARCH_URL  # baseurl for geonames

        try:
            response = requests.get(gn_url, params=params, timeout=5)
        except requests.exceptions.Timeout as e:
            self.logger.error(e)
            if retry_attempts > 0:
                retry_attempts -= 1
                return self.search_name(name, retry_attempts=retry_attempts)
            else:
                raise Exception('Timeout after specified retries.')

        if response.status_code == 200:
            return response.json()

        if retry_attempts > 0:
            retry_attempts -= 1
            return self.search_name(name, retry_attempts=retry_attempts)
        else:
            raise Exception('Status code: ' + str(response.status_code))

    @staticmethod
    def get_display(place):
        """
        parse json response from geonames API (medium response for each place)
        :param place:
        :return:
        """

        fcl = place['fcl']

        if fcl == 'P':
            if 'countryCode' in place:
                # populated place
                if place['countryCode'] == 'US':
                    return place['name'] + ', ' + place['adminCode1'] + ' (US city)'

                else:
                    return place['name'] + ' (city, country: ' + place['countryCode'] + ')'
            else:
                print('Populated place with no country code')
                print(place)

        elif fcl == 'A':
            # admin
            fcode = place['fcode']
            if fcode == 'PCLI':
                return place['name'] + ' (country)'

            if 'countryCode' in place:
                if place['countryCode'] == 'US':
                    if fcode == 'ADM1':
                        return place['name'] + ' (US state)'
                    elif fcode == 'ADM2':
                        return place['name'] + ', ' + place['adminCode1'] + ' (US county)'
                    elif fcode == 'ZN':
                        return place['name'] + ' (US Zone)'
                    else:
                        if 'adminCode1' not in place:
                            print(place)
                            return 'unrecognized feature type'

                        return place['name'] + ', ' + place['adminCode1'] + ' (US admin level: ' + fcode + ')'
                else:
                    adminlevel = place['fcodeName']
                    if fcode == 'ADM1':
                        adminlevel = 'admin 1'
                    elif fcode == 'ADM2':
                        adminlevel = 'admin 2'
                    elif fcode == 'ADM3':
                        adminlevel = 'admin 3'
                    elif fcode == 'ADM4':
                        adminlevel = 'admin 4'
                    elif fcode == 'ADM5':
                        adminlevel = 'admin 5'
                    return place['name'] + ' (' + adminlevel + ', country: ' + place['countryCode'] + ')'
        elif fcl == 'L' and place['toponymName'] == 'Earth':
            # special value for Earth
            return place['toponymName'] + ' (world wide)'

        else:
            # H: water bodies, L: parks, area..., T: mountain, hill..., S: spot, building
            if 'countryCode' in place:
                descriptor = place['fcodeName'] + ', country: ' + place['countryCode']
            else:
                descriptor = place['fcodeName']
            return place['toponymName'] + ' (' + descriptor + ')'

    @staticmethod
    def is_region(r):
        return r['featureCode'] in ['RGN', 'RGNH', 'OCN', 'TERR']

    @staticmethod
    def is_continent(r):
        fc = r['featureCode'] == 'CONT'
        return fc or r['preferredName'] in ['Europe', 'Africa', 'Asia', 'North America', 'South America', 'Oceania',
                                            'Antarctica']

    @staticmethod
    def is_country(r):
        m = r['preferredName'] in ['Korea']
        return m or r['featureCode'] in ['PCLI', 'PCLH', 'PCLF', 'PCLD', 'PCL', 'PCLS', 'PCLIX']

    @staticmethod
    def is_city(r):
        return r['featureClass'] == 'P'

    @staticmethod
    def is_state(r):
        return r['featureCode'] in ['ADM1']

    @staticmethod
    def get_placetype(r):
        placetype = None
        if GeoNamesClient.is_continent(r):
            placetype = 'continent'
        elif GeoNamesClient.is_region(r):
            placetype = 'region'
        elif GeoNamesClient.is_country(r):
            placetype = 'country'
        elif GeoNamesClient.is_city(r):
            placetype = 'city'
        elif GeoNamesClient.is_state(r):
            placetype = 'state'
        else:
            placetype = 'unknown'

        return placetype

