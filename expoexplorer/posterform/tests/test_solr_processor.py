from django.test import TestCase

from posterform.model_to_solr_processor import PosterModelProcessor

from .records import create_lookup_records, create_poster_record, create_student_record

MEDIA_URL = 'https://datalab-projects.it.tufts.edu/media/'


class PosterToSolrTests(TestCase):
    def setUp(self):
        self.lookups = create_lookup_records()

    def test_poster_without_release_is_not_indexed(self):
        poster = create_poster_record(self.lookups, release_form=False)

        self.assertIsNone(PosterModelProcessor.to_solr(poster))

    def test_poster_document_fields(self):
        poster = create_poster_record(self.lookups, ranking=5, is_winner=True)
        create_student_record(poster, self.lookups)

        doc = PosterModelProcessor.to_solr(poster)

        poster_id = str(poster.id)
        self.assertEqual(doc['id'], poster_id)
        self.assertEqual(doc['doc_type_s'], 'poster')
        self.assertEqual(doc['title_s'], 'Mapping Water Quality in Boston Harbor')
        self.assertEqual(doc['semester_s'], 'Fall')
        self.assertEqual(doc['acad_year_s'], '2023-2024')
        self.assertEqual(doc['year_i'], 2023)
        self.assertTrue(doc['expo_winner_b'])
        self.assertEqual(doc['boost_i'], 2)
        self.assertEqual(doc['students_ss'], ['Ada Lovelace'])
        self.assertEqual(doc['topics_ss'], ['Environment'])
        self.assertEqual(doc['subtopics_ss'], ['Water Quality'])
        self.assertEqual(doc['methods_ss'], ['Spatial Analysis'])
        self.assertEqual(doc['course_s'], 'UEP-232: Introduction to GIS')
        self.assertEqual(doc['departments_ss'], ['Urban and Environmental Policy'])
        self.assertEqual(doc['schools_ss'], ['School of Arts and Sciences'])
        self.assertEqual(doc['degrees_ss'], ['MA'])
        self.assertEqual(doc['countries_ss'], ['United States'])
        self.assertEqual(doc['toponyms_ss'], ['Boston'])
        self.assertFalse(doc['is_web_project_b'])
        self.assertEqual(doc['poster_link_s'], f'{MEDIA_URL}pdf/{poster_id}.pdf')
        self.assertEqual(doc['thumbnail_link_ss'], [f'{MEDIA_URL}thumbs/300/{poster_id}.webp',
                                                    f'{MEDIA_URL}thumbs/300/{poster_id}.png'])
        self.assertEqual(doc['preview_link_ss'], [f'{MEDIA_URL}thumbs/1500/{poster_id}.webp',
                                                  f'{MEDIA_URL}thumbs/1500/{poster_id}.png'])
        self.assertEqual(doc['acad_year_sort_dt'].isoformat(), '2023-09-02T10:00:00-05:00')
        self.assertEqual(doc['semester_sort_dt'].isoformat(), '2023-09-02T10:00:00-05:00')

        [geoname_doc] = doc['_childDocuments_']
        self.assertEqual(geoname_doc['parent_id_s'], poster_id)
        self.assertEqual(geoname_doc['geoname_id_s'], '4930956')
        self.assertEqual(geoname_doc['location_wkt'], 'POINT(-71.05977 42.35843)')

    def test_web_project_links_to_project_url(self):
        poster = create_poster_record(self.lookups, is_web_project=True,
                                      web_project_url='https://storymaps.example.com/abc',
                                      pdf_poster='previews/placeholder.png', semester='Spring')

        doc = PosterModelProcessor.to_solr(poster)

        self.assertEqual(doc['web_project_link_s'], 'https://storymaps.example.com/abc')
        self.assertNotIn('poster_link_s', doc)
        self.assertEqual(doc['year_i'], 2024)
        self.assertEqual(doc['semester_sort_dt'].isoformat(), '2024-01-02T10:00:00-05:00')
