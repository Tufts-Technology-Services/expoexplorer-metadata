import glob
import os
from django.conf import settings
from .models import Poster
from constance import config


def prune_orphan_posters():
    posterfiles = glob.glob(settings.MEDIA_ROOT + 'pdf/*.pdf')
    _prune_files(posterfiles)

    thumbnail_sizes = [300, 1500]
    for sz in thumbnail_sizes:
        path = os.path.join(settings.MEDIA_ROOT, config.BASE_THUMB_PATH, str(sz))
        filenames = glob.glob(path + '/*.png')
        _prune_files(filenames)


def _prune_files(filenames):
    for p in filenames:
        posteruid = os.path.splitext(os.path.basename(p))[0]
        match = Poster.objects.filter(id=posteruid)
        if len(match) == 0:
            os.remove(p)