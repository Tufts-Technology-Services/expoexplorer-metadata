from django.core.files.base import File

from .models import Topic, SubTopic, Method, Degree, Department, School, Course, Poster, StudentInfo, GeoNameId
from .utils import get_academic_year, yes_no_to_bool, upsert_geoname, split_name, download_from_url
import json
import requests


class ImportLookups:
    """
    used for initial import. should use fixtures afterward.
    """

    def __init__(self):
        self.lookups = None
        self.path = 'local/lookups.json'

    def read(self):
        self.__read_json()

        self.__add(Topic, 'topic')
        self.__add(SubTopic, 'subtopic')
        self.__add(Method, 'method')

        self.__add(Degree, 'degree')
        self.__add(Department, 'department')
        self.__add(School, 'school')

        self.__add(Course, 'course')

    def __add(self, model, key):
        for i in self.lookups[key]:
            obj, created = model.objects.get_or_create(name=i)
            if not created:
                obj.save()

    def __read_json(self):
        with open(self.path, 'r') as f:
            self.lookups = json.load(f)


class SolrImport:
    def __init__(self):
        fields = ['id', 'Course', 'Title', 'ThemeKeywordL1', 'ThemeKeywordL2', 'SchoolName', 'ExpoWinner',
                  'PlaceKeywordGeonames', 'WebLinkPoster', 'StudentName', 'FullPosterTitle', 'Degree', 'DepartmentName',
                  'Semester', 'Year', 'ThemeKeywordL3']
        self.params = {
            'fl': ','.join(fields),
            'wt': 'json',
            'sort': 'id asc'
        }
        self.url = 'http://streams-dev.it.tufts.edu/solr/posters/select'

    def read(self):
        pass

    def solr_to_django(self, doc):

        new_doc = {'id': doc['id'],
                   'title': doc['FullPosterTitle'].strip(),
                   'topics': self.process_all_keywords(doc.get('ThemeKeywordL1', [])),
                   'subtopics': self.process_all_subtopics(doc.get('ThemeKeywordL2', [])),
                   'methods': self.process_all_methods(doc.get('ThemeKeywordL3', [])),
                   'geoname_ids': self.process_geoname_ids(doc.get('PlaceKeywordGeonames', [])),
                   'acad_year': get_academic_year(doc['Semester'], doc['Year']),
                   'semester': doc['Semester'].strip(),
                   'course_name': doc.get('Course', ''),
                   'department_name': self.process_all_depts(doc.get('DepartmentName', [])),
                   'school': self.process_all_schools(doc.get('SchoolName', [])),
                   'degree_name': self.process_all_keywords(doc.get('Degree', [])),
                   'is_winner': yes_no_to_bool(doc['ExpoWinner']),
                   'names': doc.get('StudentName', []),
                   'weblink_poster': self.process_weblink(doc.get('WebLinkPoster', ''))}
        # TODO: for multivalued fields, get rid of dups (create set)
        return new_doc

    def process_weblink(self, weblink):
        if weblink.startswith('sites.'):
            weblink = 'https://' + weblink
        elif not weblink.startswith('http'):
            weblink = ''
        return weblink

    def process_posters(self, handler):
        params = self.params.copy()
        rows = 20
        params['rows'] = rows
        params['q'] = '*'
        start = 0
        hits = 1
        counter = 0
        while hits > 0:
            params['start'] = start
            r = requests.get(self.url, params=params)
            results = r.json()
            hits = results['response']['numFound'] - (results['response']['start'] + rows)
            start = start + rows
            for i in results['response']['docs']:
                counter = counter + 1
                try:
                    new_val = self.solr_to_django(i)
                    handler(new_val)
                except Exception as e:
                    print('ERROR!!!!!!')
                    print(e)
                    print(i)
                    raise Exception('import error')
        print('finished {} docs'.format(counter))

    def audit_posters(self):
        def handler(converted_doc):
            issues = []
            if len(converted_doc['weblink_poster']) == 0:
                issues.append('missing poster link')
            elif not converted_doc['weblink_poster'].startswith('http'):
                issues.append('weblink_poster not a link')

            if len(converted_doc['department_name']) == 0:
                for i in converted_doc['school']:
                    if i.lower() not in ['sackler school of medicine', 'the fletcher school of law and diplomacy',
                                         'friedman school of nutrition science and policy',
                                         'cummings school of veterinary medicine']:
                        issues.append('missing department_name: schools={}'.format(', '.join(converted_doc['school'])))

            for field in ['title', 'topics', 'subtopics', 'methods', 'geoname_ids', 'acad_year', 'semester',
                          'course_name', 'school', 'degree_name', 'names']:
                if len(converted_doc[field]) == 0:
                    issues.append('missing {}'.format(field))

            if len(issues) > 0:
                print(converted_doc['id'])
                print(converted_doc['title'])
                print('   ')
                for i in issues:
                    print(i)
                print('   ')
                # print(converted_doc)
                print('______________________')
                print('   ')

        self.process_posters(handler)

    def process_geoname_ids(self, geoname_ids):
        clean_geoname_ids = []
        for i in geoname_ids:
            try:
                id_int = int(i)
                clean_geoname_ids.append(id_int)
            except:
                print('{} cannot be changed to int')
        return clean_geoname_ids

    def process_all_subtopics(self, subtopics):
        """
        :param subtopics:
        :return:
        """
        value_map = {'atmosphere': 'Air and Atmosphere', 'education': 'Schools',
                     'emergency calls and dispatch': 'ems and emergency calls',
                     'exposure and risk': 'Risk Assessment', 'federal': 'Federal Agencies',
                     'geomedicine': 'Medicine', 'inequality': 'Social Inequality',
                     'ocean and maritime': 'Oceans and Maritime', 'petroleum': 'Petroleum and Fossil Fuels',
                     'ports and maritime': 'Oceans and Maritime', 'sustainable development': 'Sustainability',
                     'wildland fire management': 'Fire Management',
                     'training': None, 'professional services': None, 'logistics': None, 'land cover': None,
                     'geodesign': None, 'facilities': None, 'inequity': None}
        return self.process_all_keywords(subtopics, value_map)

    def process_all_methods(self, methods):
        """
        :param methods: 
        :return: 
        """
        value_map = {'overlay analysis': None, 'spatial analysis': None, 'density analysis': None,
                     'spatial interpolation': 'Interpolation',
                     'geostatistical analysis': 'Statistics/Spatial Statistics'}
        return self.process_all_keywords(methods, value_map)

    def process_all_schools(self, schools):
        """
        :param schools:
        :return:
        """
        value_map = {'gerald j. and dorothy r. friedman school of nutrition science and policy':
                         'Friedman School of Nutrition Science and Policy',
                     'brandeis university': 'Other', 'school of medicine': 'Sackler School of Medicine',
                     'tufts technology services': 'Other'}
        return self.process_all_keywords(schools, value_map)

    def process_all_depts(self, depts):
        """
        :param depts:
        :return:
        """
        value_map = {'archeology': 'Archaeology',
                     'eningeering physics': 'engineering physics',
                     'physics': 'physics and astronomy',
                     'earth and ocean studies': 'earth and ocean sciences',
                     'director of emergency management': 'Not-Applicable'}
        return self.process_all_keywords(depts, value_map)

    def process_all_keywords(self, kw_list, value_map={}):
        """
        normalize spaces, case, map to values in value_map. if the value maps to None, the item will be removed
        :param kw_list:
        :param value_map:
        :return:
        """
        clean_kw = set()
        for s in kw_list:
            cs = self._process_keyword(s, value_map)
            if len(cs) > 0:
                clean_kw.add(cs)
        return list(clean_kw)

    def _process_keyword(self, val, value_map):
        val = val.lower().strip().replace('  ', ' ')
        new_val = value_map.get(val, '')
        if new_val is None:
            return ''
        if len(new_val) == 0:
            return val
        else:
            return new_val

    def audit_names(self):
        facets = self.get_facets('StudentName')
        for i in facets:
            name = split_name(i['val'].strip())
            print(name)

    def audit_topics(self):
        facets = self.get_facets('ThemeKeywordL1')
        for i in facets:
            matches = Topic.objects.filter(name__iexact=i['val'])
            if len(matches) > 0:
                # print('match! {}'.format(i['val']))
                pass
            else:
                print('no match: {0}'.format(i['val']))

    def import_topics(self):
        facets = self.get_facets('ThemeKeywordL1')
        for i in facets:
            name = i['val'].strip()
            result = Topic.objects.filter(name__iexact=name)
            if len(result) == 0:
                t = Topic(name=name, active=False)
                t.save()
                print('added: {}'.format(name))
            else:
                print('match: {}'.format(name))

    def audit_subtopics(self):
        facets = self.get_facets('ThemeKeywordL2')
        for i in facets:
            matches = SubTopic.objects.filter(name__iexact=i['val'])
            if len(matches) > 0:
                # print('match! {}'.format(i['val']))
                pass
            else:
                print('no match: {0}'.format(i['val']))

    def import_subtopics(self):
        facets = self.get_facets('ThemeKeywordL2')
        for i in facets:
            name = i['val'].strip()
            result = SubTopic.objects.filter(name__iexact=name)
            if len(result) == 0:
                t = SubTopic(name=name, active=False)
                t.save()
                print('added: {}'.format(name))
            else:
                print('match: {}'.format(name))

    def audit_methods(self):
        facets = self.get_facets('ThemeKeywordL3')
        for i in facets:
            matches = Method.objects.filter(name__iexact=i['val'])
            if len(matches) > 0:
                # print('match! {}'.format(i['val']))
                pass
            else:
                print('no match: {0}'.format(i['val']))

    def audit_depts(self):
        facets = self.get_facets('DepartmentName')
        for i in facets:
            val = i['val'].strip()
            if len(val) == 0:
                continue
            matches = Department.objects.filter(name__iexact=val)
            if len(matches) > 0:
                print('match! {}'.format(i['val']))
                pass
            else:
                print('no match: {0}'.format(i['val']))

    def audit_schools(self):
        facets = self.get_facets('SchoolName')
        for i in facets:
            val = i['val'].strip()
            if len(val) == 0:
                continue
            matches = School.objects.filter(name__iexact=val)
            if len(matches) > 0:
                print('match! {}'.format(i['val']))
                pass
            else:
                print('no match: {0}'.format(i['val']))

    def audit_degrees(self):
        facets = self.get_facets('Degree')
        for i in facets:
            val = i['val'].strip()
            if len(val) == 0:
                continue
            matches = Degree.objects.filter(name__iexact=val)
            if len(matches) > 0:
                print('match! {}'.format(i['val']))
                pass
            else:
                print('no match: {0}'.format(i['val']))

    def import_methods(self):
        facets = self.get_facets('ThemeKeywordL3')
        for i in facets:
            name = i['val'].strip()
            result = Method.objects.filter(name__iexact=name)
            if len(result) == 0:
                t = Method(name=name, active=False)
                t.save()
                print('added: {}'.format(name))
            else:
                print('match: {}'.format(name))

    def audit_geonames(self):
        facets = self.get_facets('PlaceKeywordGeonames')
        for i in facets:
            gn_id = int(i['val'])
            print(gn_id)
            print(type(gn_id))
            matches = GeoNameId.objects.filter(id=gn_id)
            if len(matches) > 0:
                print('match! {}'.format(i['val']))
                # pass
            else:
                print('no match: {0}'.format(i['val']))

    def audit_courses(self):
        facets = self.get_facets('Course')
        for i in facets:
            matches = self.match_course(i['val'])
            if len(matches) > 0:
                print('match! {}'.format(i['val']))
            else:
                print('no match: {0}, count: {1}'.format(i['val'], i['count']))

    def match_course(self, solr_val):
        descr = solr_val.split(':')
        if len(descr) == 2:
            descr = descr[1].strip()
        else:
            descr = solr_val.strip()
        return Course.objects.filter(name__contains=descr)

    def import_geonames(self):
        facets = self.get_facets('PlaceKeywordGeonames')
        for i in facets:
            gn_id = int(i['val'])
            upsert_geoname(gn_id)

    def get_facets(self, field_name):
        facets_url = self.url + '?q=*&wt=json&facet=true&facet.limit=-1&facet.field={}&rows=0'.format(field_name)
        r = requests.get(facets_url)
        facet_list = r.json()['facet_counts']['facet_fields'][field_name]
        facets = []
        it = iter(facet_list)
        for i in it:
            facets.append({'val': i, 'count': next(it)})
        return facets

    def import_posters(self):
        self.process_posters(self.import_record)

    def import_record(self, d):
        """
        translate converted doc to django model
        :param d:
        :return:
        """

        posters = Poster.objects.filter(pk=d['id'])
        # TODO: should we skip if the poster exists already?
        if len(posters) > 0:
            print('poster {} exists!'.format(d['id']))
            return

        # handle relations: course, topics, subtopics, methods, geoname_ids, created_by(?),
        # Course relations: CourseCode
        print('converted record')
        print(d)
        # create new poster
        poster = Poster(id=d['id'], title=d['title'], acad_year=d['acad_year'], semester=d['semester'],
                        is_winner=d['is_winner'], poster_url=d['weblink_poster'], reviewed=False)

        if len(d['weblink_poster']) > 0:
            # TODO: try to retrieve poster from link. Store it here and attach to Poster instance
            # ref:  https://www.revsys.com/tidbits/loading-django-files-from-code/
            local = 'temp/{}.pdf'.format(str(d['id']))
            download_from_url(d['weblink_poster'].strip(), local)
            with open(local, 'rb') as f:
                django_file = File(f)
                poster.pdf_poster.save('dummy_name.tmp', django_file, save=True)

        poster.save()

        for i in d['topics']:
            result = Topic.objects.filter(name__iexact=i)
            if len(result) == 1:
                poster.topics.add(result[0])
            else:
                print('match not equal to 1')

        for i in d['subtopics']:
            result = SubTopic.objects.filter(name__iexact=i)
            if len(result) == 1:
                poster.subtopics.add(result[0])
            else:
                print('match not equal to 1')

        for i in d['methods']:
            result = Method.objects.filter(name__iexact=i)
            if len(result) == 1:
                poster.methods.add(result[0])
            else:
                print('match not equal to 1')

        for i in d['geoname_ids']:
            result = GeoNameId.objects.filter(id=i)
            if len(result) == 1:
                poster.geoname_ids.add(result[0])
            else:
                print('match not equal to 1')

        for i in d['course_name']:
            matches = self.match_course(i)
            if len(matches) == 1:
                poster.course = matches[0]
            else:
                matches = self.match_course('other')
                if len(matches) == 1:
                    poster.course = matches[0]
                else:
                    print('match not equal to 1')

        poster.save()
        # StudentInfo relations: degree, school, department
        # we're making the simplification that all students for a poster have the same degree, school, dept. These
        # should be reviewed
        for s in d['names']:
            name = split_name(s)
            if name is not None:
                student = StudentInfo.objects.create(first_name=name['first_name'],
                                                     last_name=name['last_name'],
                                                     release_form=True,
                                                     poster=poster)
                student.save()
                for i in d['degree_name']:
                    degree = Degree.objects.filter(name__iexact=i)
                    if len(degree) > 0:
                        student.degree.add(degree[0])

                for i in d['school']:
                    school = School.objects.filter(name__iexact=i)
                    if len(school) > 0:
                        student.school.add(school[0])

                for i in d['department_name']:
                    dept = Department.objects.filter(name__iexact=i)
                    if len(dept) > 0:
                        student.department.add(dept[0])
                    else:
                        new_dept = Department(name=i, active=False)
                        student.department.add(new_dept)

                student.save()
