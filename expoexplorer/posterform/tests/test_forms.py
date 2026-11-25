from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from posterform.forms import PosterForm, get_acad_years

from .records import create_lookup_records

IMAGE_ERROR = 'There is an issue with the selected image.'


class AcademicYearChoicesTests(TestCase):
    def test_choices_run_newest_first_back_to_earliest_valid_year(self):
        today = date.today()
        last_start = today.year if today.month > 8 else today.year - 1

        choices = get_acad_years()

        self.assertEqual(choices[0], (f'{last_start}-{last_start + 1}',) * 2)
        self.assertEqual(choices[-1], ('2007-2008', '2007-2008'))


class PosterFormTests(TestCase):
    def setUp(self):
        self.lookups = create_lookup_records()

    def build_form(self, upload_name, is_web_project=False):
        data = {
            'course': self.lookups['course'].pk,
            'semester': 'Fall',
            'acad_year': '2023-2024',
            'title': 'A poster',
            'topics': [self.lookups['topic'].pk],
            'subtopics': [self.lookups['subtopic'].pk],
            'methods': [self.lookups['method'].pk],
            'ranking': '3',
            'release_form': 'on',
        }
        if is_web_project:
            data['is_web_project'] = 'on'
            data['web_project_url'] = 'https://storymaps.example.com/abc'
        files = {'pdf_poster': SimpleUploadedFile(upload_name, b'%PDF-1.4 test')}
        return PosterForm(data=data, files=files)

    def test_poster_with_pdf_is_valid(self):
        form = self.build_form('poster.pdf')

        self.assertTrue(form.is_valid(), form.errors)

    def test_poster_with_image_is_rejected(self):
        form = self.build_form('poster.png')

        self.assertFalse(form.is_valid())
        self.assertIn(IMAGE_ERROR, ' '.join(form.non_field_errors()))

    def test_web_project_with_image_is_valid(self):
        form = self.build_form('screenshot.png', is_web_project=True)

        self.assertTrue(form.is_valid(), form.errors)

    def test_web_project_with_pdf_is_rejected(self):
        form = self.build_form('screenshot.pdf', is_web_project=True)

        self.assertFalse(form.is_valid())
        self.assertIn(IMAGE_ERROR, ' '.join(form.non_field_errors()))

    def test_only_active_lookups_are_offered(self):
        self.lookups['topic'].active = False
        self.lookups['topic'].save()

        form = self.build_form('poster.pdf')

        self.assertNotIn(self.lookups['topic'], form.fields['topics'].queryset)
