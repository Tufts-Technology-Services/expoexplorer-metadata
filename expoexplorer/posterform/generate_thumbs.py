from .create_thumbnail import ThumbnailCreator
from constance import config


class ThumbGenerator:

    def __init__(self, sizes=(300, 1500)):
        self.sizes = sizes

    def generate(self, poster_inst, overwrite=True):
        base = config.BASE_PATH
        path = base + poster_inst.pdf_poster.name

        for s in self.sizes:
            tc = ThumbnailCreator(path, config.BASE_PATH + config.BASE_THUMB_PATH)
            tc.create(s, overwrite)
