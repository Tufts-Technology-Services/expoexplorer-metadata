import uuid
from datetime import datetime
from constance import config
from .models import StudentInfo, CourseCode
import os

class PosterModelDocProcessor:

    def __init__(self):
        self.geoname_map = {}

    @staticmethod
    def to_solr(model):
        geonames_items = PosterModelDocProcessor.process_geonames(model.geoname_ids.all(), str(model.id))
        student_items = PosterModelDocProcessor.process_student(model)

        if not model.release_form:
            return None
        '''
        new_doc = {'id': model.id,
                   'FullPosterTitle': model.title,
                   'Semester': model.semester,
                   'ExpoWinner': self.process_winner(model.is_winner),
                   'StudentName': student_items.get('names', []),
                   'ThemeKeywordL1': self.process_kw(model.topics.all()),
                   'ThemeKeywordL2': self.process_kw(model.subtopics.all()),
                   'ThemeKeywordL3': self.process_kw(model.methods.all()),
                   'PlaceKeywordGeonames': geonames_items.get('gn_ids', []),
                   'Year': self.process_year(model.acad_year, model.semester),
                   'Course': self.process_course(model),
                   'DepartmentName': student_items.get('depts', []),
                   'SchoolName': student_items.get('schools', []),
                   'Degree': student_items.get('degrees', []),
                   'WebLinkPoster': self.process_weblink(model),
                   'WebLinkThumbnail': self.process_thumbnail_links(300, str(model.id)),
                   'WebLinkPreview': self.process_thumbnail_links(1500, str(model.id)),
                   'boost': self.process_ranking(model.ranking)
                   }
        '''

        new_doc = {'id': str(model.id),
                   'doc_type_s': 'poster',
                   'title_s': model.title,
                   'semester_s': model.semester,
                   'expo_winner_b': model.is_winner,
                   'students_ss': student_items.get('names', []),
                   'topics_ss': PosterModelDocProcessor.process_kw(model.topics.all()),
                   'subtopics_ss': PosterModelDocProcessor.process_kw(model.subtopics.all()),
                   'methods_ss': PosterModelDocProcessor.process_kw(model.methods.all()),
                   'year_i': PosterModelDocProcessor.process_year(model.acad_year, model.semester),
                   'acad_year_sort_dt': PosterModelDocProcessor.process_year_sort(model.acad_year),
                   'semester_sort_dt': PosterModelDocProcessor.process_semester_sort(model.acad_year, model.semester),
                   'acad_year_s': model.acad_year,
                   'course_s': PosterModelDocProcessor.process_course(model.course),
                   'departments_ss': student_items.get('depts', []),
                   'schools_ss': student_items.get('schools', []),
                   'degrees_ss': student_items.get('degrees', []),
                   'is_web_project_b': model.is_web_project,
                   'thumbnail_link_ss': [PosterModelDocProcessor.process_thumbnail_links(300, str(model.id), 'webp'), PosterModelDocProcessor.process_thumbnail_links(300, str(model.id), 'png')],
                   'preview_link_ss': [PosterModelDocProcessor.process_thumbnail_links(1500, str(model.id), 'webp'), PosterModelDocProcessor.process_thumbnail_links(1500, str(model.id), 'png')],
                   'countries_ss': geonames_items.get('countries', []),
                   'toponyms_ss': geonames_items.get('toponyms', []),
                   'boost_i': PosterModelDocProcessor.process_ranking(model.ranking),
                   '_childDocuments_': geonames_items.get('geonames', {})
                   }
        if new_doc['is_web_project_b']:
            new_doc['web_project_link_s'] = model.web_project_url
        else:
            new_doc['poster_link_s'] = PosterModelDocProcessor.process_posterlink(str(model.id))
        return new_doc

    @staticmethod
    def process_year_sort(acad_year):
        """
        return an iso date string for the start of an academic year. this value will be used for sorting and boosting
        based on academic year
        :param acad_year:
        :return:
        """
        start = '09/02/{} 10 -0500'.format(acad_year.split('-')[0])
        dt = datetime.strptime(start, '%m/%d/%Y %H %z')
        return dt.isoformat(timespec='seconds')

    @staticmethod
    def process_semester_sort(acad_year, semester):
        """
        return an iso date string for the start of a semester. this value will be used for sorting and boosting
        based on semester
        :param acad_year:
        :param: semester:
        :return:
        """
        year = PosterModelDocProcessor.get_year(acad_year, semester)
        month = '09'
        if semester.lower() == 'spring':
            month = '01'
        elif semester.lower() == 'summer':
            month = '06'
        start = '{0}/02/{1} 10 -0500'.format(month, year)
        dt = datetime.strptime(start, '%m/%d/%Y %H %z')
        return dt.isoformat(timespec='seconds')

    @staticmethod
    def process_ranking(ranking):
        """
        ranking is 1 to 5. convert to -2 to 2. 0 is neutral
        :param ranking:
        :return:
        """
        return ranking - 3

    @staticmethod
    def process_geonames(geoname_ids, parent_id):

        locations = {'geonames': [], 'countries': [], 'toponyms': []}

        for i in geoname_ids:
            loc = {
                'doc_type_s': 'geoname',
                'parent_id_s': parent_id,
                'id': str(uuid.uuid4()),
                'geoname_id_s': i.id
            }

            if i.country_code is not None and len(i.country_code) > 0:
                loc['country_code_ss'] = i.country_code

            if i.country_name is not None and len(i.country_name) > 0:
                loc['country_name_ss'] = i.country_name
                locations['countries'].append(i.country_name)

            if i.toponym is not None and len(i.toponym) > 0:
                loc['toponym_s'] = i.toponym
                locations['toponyms'].append(i.toponym)

            # add bbox
            if i.location_wkt is not None and len(i.location_wkt) > 0:
                loc['location_wkt'] = i.location_wkt

            if i.feature_class is not None and len(i.feature_class) > 0:
                loc['feature_class_s'] = i.feature_class

            if i.feature_code is not None and len(i.feature_code) > 0:
                loc['feature_code_s'] = i.feature_code

            locations['geonames'].append(loc)

        return locations

    @staticmethod
    def get_year(acad_year, semester):
        years = acad_year.split('-')
        if semester.lower() in ['spring', 'summer']:
            return int(years[1])
        elif semester.lower() == 'fall':
            return int(years[0])

    @staticmethod
    def process_year(acad_year, semester):
        if len(acad_year) == 0 or len(semester) == 0:
            return ''
        return PosterModelDocProcessor.get_year(acad_year, semester)

    @staticmethod
    def process_posterlink(poster_id):
        url = config.BASE_MEDIA_URL + 'pdf/{}.pdf'
        return url.format(poster_id)

    @staticmethod
    def process_thumbnail_links(size, poster_id, image_ext):
        return f'{config.BASE_MEDIA_URL}thumbs/{size}/{poster_id}.{image_ext}'

    @staticmethod
    def process_course(course):
        if course is None:
            return ''
        codes = CourseCode.objects.filter(course=course, active=True)
        codes_display = ''
        if len(codes) > 0:
            codes_display = ", ".join([
                code.code for code in codes
            ])
        if len(codes_display) > 0:
            codes_display = codes_display + ': '
        return "{0}{1}".format(codes_display, course.name)

    @staticmethod
    def process_kw(query_set):
        out = []
        for q in query_set:
            out.append(q.name)
        return out

    @staticmethod
    def process_student(model):
        names = set()
        depts = set()
        schools = set()
        degrees = set()
        release = True
        students = StudentInfo.objects.filter(poster=model)
        for s in students:
            names.add(s.first_name + ' ' + s.last_name)
            for d in s.department.all():
                depts.add(d.name)
            for c in s.school.all():
                schools.add(c.name)
            for g in s.degree.all():
                degrees.add(g.name)

        return {'names': list(names), 'schools': list(schools), 'depts': list(depts),
                'degrees': list(degrees)}
