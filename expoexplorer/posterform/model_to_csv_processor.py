import uuid
from datetime import datetime
from constance import config
from .models import StudentInfo, CourseCode
import os

class PosterModelToCSVProcessor:

    def __init__(self):
        self.geoname_map = {}

    @staticmethod
    def to_solr(model):
        geonames_items = PosterModelToCSVProcessor.process_geonames(model.geoname_ids.all(), str(model.id))
        student_items = PosterModelToCSVProcessor.process_student(model)

        new_doc = {'id': str(model.id),
                   #'doc_type_s': 'poster',
                   'title': model.title,
                   'semester': model.semester,
                   'expo_winner': model.is_winner,
                   'students': ';'.join(student_items.get('names', [])),
                   'topics': ';'.join(PosterModelToCSVProcessor.process_kw(model.topics.all())),
                   'subtopics': ';'.join(PosterModelToCSVProcessor.process_kw(model.subtopics.all())),
                   'methods': ';'.join(PosterModelToCSVProcessor.process_kw(model.methods.all())),
                   'year': PosterModelToCSVProcessor.process_year(model.acad_year, model.semester),
                   #'acad_year_sort_dt': PosterModelToCSVProcessor.process_year_sort(model.acad_year),
                   #'semester_sort_dt': PosterModelToCSVProcessor.process_semester_sort(model.acad_year, model.semester),
                   'acad_year': model.acad_year,
                   'course': PosterModelToCSVProcessor.process_course(model.course),
                   'departments': ';'.join(student_items.get('depts', [])),
                   'schools': ';'.join(student_items.get('schools', [])),
                   'degrees': ';'.join(student_items.get('degrees', [])),
                   'is_web_project': model.is_web_project,
                   'thumbnail_link': PosterModelToCSVProcessor.process_thumbnail_links(300, str(model.id), 'png'),
                   'preview_link': PosterModelToCSVProcessor.process_thumbnail_links(1500, str(model.id), 'png'),
                   'countries': ';'.join(geonames_items.get('countries', [])),
                   'toponyms': ';'.join(geonames_items.get('toponyms', [])),
                   'ranking': model.ranking,
                   'release_form': model.release_form,
                   'enter_expo': model.enter_expo,
                   'is_winner': model.is_winner,
                   'reviewed': model.reviewed,
                   'printed': model.printed,
                   'created_by': model.created_by,
                   'create_date': model.created_date,
                   'last_modified_by': model.last_modified_by,
                   'last_modified': model.last_modified
                   }
        if new_doc['is_web_project']:
            new_doc['poster_link'] = ''
            new_doc['web_project_link'] = model.web_project_url
        else:
            new_doc['web_project_link'] = ''
            new_doc['poster_link'] = PosterModelToCSVProcessor.process_posterlink(str(model.id))
        return new_doc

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
        return PosterModelToCSVProcessor.get_year(acad_year, semester)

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
