from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from posterform.models import Poster, StudentInfo

from .records import (create_lookup_records, create_poster_record, create_staff_user, create_student_record,
                      create_superuser)

POSTER_CHANGELIST = '/admin/posterform/poster/'
POSTER_ADD = '/admin/posterform/poster/add/'


class PosterChangelistTests(TestCase):
    def setUp(self):
        self.lookups = create_lookup_records()
        self.own_draft = create_poster_record(self.lookups, title='Own draft', created_by='student1')
        self.own_reviewed = create_poster_record(self.lookups, title='Own reviewed', created_by='student1',
                                                 reviewed=True)
        self.other_draft = create_poster_record(self.lookups, title='Other draft', created_by='student2')
        create_student_record(self.own_draft, self.lookups)

    def changelist_titles(self):
        response = self.client.get(POSTER_CHANGELIST)
        self.assertEqual(response.status_code, 200)
        return sorted(p.title for p in response.context['cl'].queryset)

    def test_superuser_sees_all_posters(self):
        self.client.force_login(create_superuser())

        self.assertEqual(self.changelist_titles(), ['Other draft', 'Own draft', 'Own reviewed'])

    def test_poster_admin_group_sees_all_posters(self):
        self.client.force_login(create_staff_user('staff1', 'poster_admin'))

        self.assertEqual(self.changelist_titles(), ['Other draft', 'Own draft', 'Own reviewed'])

    def test_student_sees_only_own_unreviewed_posters(self):
        self.client.force_login(create_staff_user('student1', 'poster_user'))

        self.assertEqual(self.changelist_titles(), ['Own draft'])

    def test_student_sees_only_students_on_own_unreviewed_posters(self):
        create_student_record(self.other_draft, self.lookups, first_name='Grace', last_name='Hopper')
        self.client.force_login(create_staff_user('student1', 'poster_user'))

        response = self.client.get('/admin/posterform/studentinfo/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual([str(s) for s in response.context['cl'].queryset], ['Lovelace, Ada'])

    def test_thumbnail_links(self):
        Poster.objects.filter(pk=self.own_draft.pk).update(thumbnail_status='complete')
        Poster.objects.filter(pk=self.other_draft.pk).update(thumbnail_status='processing')
        self.client.force_login(create_superuser())

        response = self.client.get(POSTER_CHANGELIST)

        self.assertContains(response, f'src="/media/thumbs/300/{self.own_draft.pk}.png#')
        self.assertContains(response, 'src="/static/img/processing.gif"')

    def test_export_as_csv_action(self):
        self.client.force_login(create_superuser())

        response = self.client.post(POSTER_CHANGELIST, {
            'action': 'export_as_csv',
            '_selected_action': [str(self.own_draft.pk)],
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        header = response.content.decode().splitlines()[0]
        self.assertTrue(header.startswith('id,course,semester,acad_year,title,pdf_poster'), header)


class PosterAddTests(TestCase):
    def setUp(self):
        self.lookups = create_lookup_records()

    def test_add_page_renders_for_student(self):
        self.client.force_login(create_staff_user('student1', 'poster_user'))

        response = self.client.get(POSTER_ADD)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'geonames-autocomplete')
        self.assertContains(response, 'COPYRIGHT LICENSE AND RELEASE')

    def test_add_page_renders_for_superuser(self):
        self.client.force_login(create_superuser())

        response = self.client.get(POSTER_ADD)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="ranking"')

    @mock.patch('posterform.admin.process_thumbnails')
    def test_student_submits_poster(self, process_thumbnails):
        self.client.force_login(create_staff_user('student1', 'poster_user'))

        response = self.client.post(POSTER_ADD, {
            'course': self.lookups['course'].pk,
            'semester': 'Fall',
            'acad_year': '2023-2024',
            'title': 'Submitted poster',
            'topics': [self.lookups['topic'].pk],
            'subtopics': [self.lookups['subtopic'].pk],
            'methods': [self.lookups['method'].pk],
            'pdf_poster': SimpleUploadedFile('my poster.pdf', b'%PDF-1.4 test', content_type='application/pdf'),
            'release_form': 'on',
            'enter_expo': 'on',
            'studentinfo_set-TOTAL_FORMS': '1',
            'studentinfo_set-INITIAL_FORMS': '0',
            'studentinfo_set-MIN_NUM_FORMS': '0',
            'studentinfo_set-MAX_NUM_FORMS': '1000',
            'studentinfo_set-0-first_name': 'Ada',
            'studentinfo_set-0-last_name': 'Lovelace',
            'studentinfo_set-0-degree': [self.lookups['degree'].pk],
            'studentinfo_set-0-school': [self.lookups['school'].pk],
            'studentinfo_set-0-department': [self.lookups['department'].pk],
            'studentinfo_set-0-elist': 'on',
        })

        self.assertEqual(response.status_code, 302, getattr(response, 'context', None)
                         and response.context.get('errors'))
        poster = Poster.objects.get(title='Submitted poster')
        self.assertEqual(poster.created_by, 'student1')
        self.assertEqual(poster.last_modified_by, 'student1')
        self.assertEqual(poster.pdf_poster.name, f'pdf/{poster.id}.pdf')
        self.assertEqual(StudentInfo.objects.get(poster=poster).last_name, 'Lovelace')
        process_thumbnails.delay.assert_called_once_with(poster.pk)


class ConstanceAdminTests(TestCase):
    def test_superuser_can_view_settings(self):
        self.client.force_login(create_superuser())

        response = self.client.get('/admin/constance/config/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'SOLR_URL')
