"""
/posters/api/metadata is read anonymously by ExpoExplorer every hour to build its Solr index, so its
JSON must not change. /posters/api/export is the superuser CSV export.
"""
import csv
import io
import json

from django.test import TestCase

from posterform.models import Poster

from .records import create_lookup_records, create_poster_record, create_staff_user, create_student_record, \
    create_superuser

MEDIA_URL = 'https://datalab-projects.it.tufts.edu/media/'


class PosterMetadataApiTests(TestCase):
    def setUp(self):
        self.lookups = create_lookup_records()

    def test_anonymous_request_gets_all_posters_in_id_order(self):
        released = create_poster_record(self.lookups, ranking=5, is_winner=True)
        create_student_record(released, self.lookups)
        unreleased = create_poster_record(self.lookups, title='Unreleased', release_form=False)

        response = self.client.get('/posters/api/metadata')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/json')
        docs = json.loads(response.content)
        expected_order = sorted([released, unreleased], key=lambda p: p.id)
        self.assertEqual(len(docs), 2)
        self.assertIsNone(docs[expected_order.index(unreleased)])
        doc = docs[expected_order.index(released)]
        poster_id = str(released.id)
        [geoname_doc] = doc.pop('_childDocuments_')
        self.assertEqual(doc, {
            'id': poster_id,
            'doc_type_s': 'poster',
            'title_s': 'Mapping Water Quality in Boston Harbor',
            'semester_s': 'Fall',
            'expo_winner_b': True,
            'students_ss': ['Ada Lovelace'],
            'topics_ss': ['Environment'],
            'subtopics_ss': ['Water Quality'],
            'methods_ss': ['Spatial Analysis'],
            'year_i': 2023,
            'acad_year_sort_dt': '2023-09-02T10:00:00-05:00',
            'semester_sort_dt': '2023-09-02T10:00:00-05:00',
            'acad_year_s': '2023-2024',
            'course_s': 'UEP-232: Introduction to GIS',
            'departments_ss': ['Urban and Environmental Policy'],
            'schools_ss': ['School of Arts and Sciences'],
            'degrees_ss': ['MA'],
            'is_web_project_b': False,
            'thumbnail_link_ss': [f'{MEDIA_URL}thumbs/300/{poster_id}.webp', f'{MEDIA_URL}thumbs/300/{poster_id}.png'],
            'preview_link_ss': [f'{MEDIA_URL}thumbs/1500/{poster_id}.webp',
                                f'{MEDIA_URL}thumbs/1500/{poster_id}.png'],
            'countries_ss': ['United States'],
            'toponyms_ss': ['Boston'],
            'boost_i': 2,
            'poster_link_s': f'{MEDIA_URL}pdf/{poster_id}.pdf',
        })
        self.assertEqual(set(geoname_doc) - {'id'}, {
            'doc_type_s', 'parent_id_s', 'geoname_id_s', 'country_code_ss', 'country_name_ss', 'toponym_s',
            'location_wkt', 'feature_class_s', 'feature_code_s'})
        self.assertEqual(geoname_doc['parent_id_s'], poster_id)
        self.assertEqual(geoname_doc['geoname_id_s'], '4930956')

    def test_web_project_links_to_project_url(self):
        create_poster_record(self.lookups, is_web_project=True, web_project_url='https://storymaps.example.com/abc',
                             pdf_poster='previews/placeholder.png')

        [doc] = json.loads(self.client.get('/posters/api/metadata').content)

        self.assertEqual(doc['web_project_link_s'], 'https://storymaps.example.com/abc')
        self.assertNotIn('poster_link_s', doc)


class PosterCsvExportApiTests(TestCase):
    def setUp(self):
        self.lookups = create_lookup_records()
        self.poster = create_poster_record(self.lookups)
        create_student_record(self.poster, self.lookups)

    def test_requires_superuser(self):
        self.client.force_login(create_staff_user('staff1', 'poster_admin'))

        response = self.client.get('/posters/api/export')

        self.assertEqual(response.status_code, 302)

    def test_superuser_gets_csv_of_posters(self):
        self.client.force_login(create_superuser())

        response = self.client.get('/posters/api/export')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertEqual(response['Content-Disposition'], 'attachment; filename=gis_projects.csv')
        [row] = list(csv.DictReader(io.StringIO(response.content.decode())))
        self.assertEqual(row['id'], str(self.poster.id))
        self.assertEqual(row['students'], 'Ada Lovelace')
        self.assertEqual(row['course'], 'UEP-232: Introduction to GIS')
        self.assertEqual(row['poster_link'], f'{MEDIA_URL}pdf/{self.poster.id}.pdf')
        self.assertEqual(row['web_project_link'], '')

    def test_filters_by_academic_year(self):
        create_poster_record(self.lookups, title='Older', acad_year='2019-2020')
        self.client.force_login(create_superuser())

        response = self.client.get('/posters/api/export', {'acad_year': '2019-2020'})

        [row] = list(csv.DictReader(io.StringIO(response.content.decode())))
        self.assertEqual(row['title'], 'Older')
        self.assertEqual(Poster.objects.count(), 2)
