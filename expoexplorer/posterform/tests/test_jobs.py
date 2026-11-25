from unittest import mock

from django.test import TestCase

from posterform.jobs import process_thumbnails
from posterform.models import Poster

from .records import create_lookup_records, create_poster_record


@mock.patch('posterform.jobs.ThumbGenerator')
class ProcessThumbnailsJobTests(TestCase):
    def setUp(self):
        self.poster = create_poster_record(create_lookup_records())

    def test_marks_poster_complete(self, thumb_generator):
        process_thumbnails(self.poster.pk)

        thumb_generator.return_value.generate.assert_called_once_with(self.poster)
        self.assertEqual(Poster.objects.get(pk=self.poster.pk).thumbnail_status, 'complete')

    def test_marks_poster_failed_and_reraises(self, thumb_generator):
        thumb_generator.return_value.generate.side_effect = RuntimeError('gm failed')

        with self.assertRaises(RuntimeError):
            process_thumbnails(self.poster.pk)

        self.assertEqual(Poster.objects.get(pk=self.poster.pk).thumbnail_status, 'failed')
