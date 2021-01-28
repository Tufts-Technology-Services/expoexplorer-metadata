from .create_thumbnail import ThumbnailCreator
from django.conf import settings
from constance import config
import os


class ThumbGenerator:

    def __init__(self, sizes=(300, 1500)):
        self.sizes = sizes

    def generate(self, poster_inst, overwrite=True):
        base = settings.MEDIA_ROOT
        path = os.path.join(base, poster_inst.pdf_poster.name)
        msg = []
        for s in self.sizes:
            tc = ThumbnailCreator(path, os.path.join(base, config.BASE_THUMB_PATH))
            m, c = tc.create(s, overwrite)
            msg.append(m)
        return msg
