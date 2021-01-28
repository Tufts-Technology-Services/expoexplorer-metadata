import pathlib
import os

from .imagemagick_wrapper import ImageMagickConvertWrapper
from .webp_wrapper import WebpConvertWrapper


class ThumbnailCreator:
    """
    generates thumbnails from poster PDFs for use in the poster tool. Expects the pdfs to be local.
    Wand requires ImageMagick and Ghostscript (for PDFs) C libraries to be installed.
    """
    def __init__(self, path, base_thumbpath):
        self.path = path
        self.thumbpath = None
        self.set_thumbpath(base_thumbpath)

    def set_thumbpath(self, thumbpath):
        self.thumbpath = thumbpath + '{0}/'

    def create(self, tgt_size, overwrite=True):
        """
        create thumbnail. Removes the alpha channel and replaces with a white background. Scales to tgt_size for the
        long edge.
        :param overwrite: whether to overwrite the thumbnail if it exists
        :param tgt_size:
        :return:
        """
        created = False
        newfile_base = os.path.splitext(os.path.basename(self.path))[0]
        if len(newfile_base.strip()) == 0:
            raise Exception('Invalid filename provided. Length is 0 from {}'.format(self.path))
        newfile_png = newfile_base + '.png'
        newfile_webp = newfile_base + '.webp'
        save_path = self.thumbpath.format(tgt_size)
        # create the directory if it doesn't exist
        pathlib.Path(save_path).mkdir(parents=True, exist_ok=True)
        msg = []
        thumbfile_png = save_path + newfile_png
        thumbfile_webp = save_path + newfile_webp
        if overwrite:
            msg.append(self.use_magick(thumbfile_png, tgt_size))
            msg.append(self.use_webp(thumbfile_png, save_path))
            created = True
        else:
            if not pathlib.Path(thumbfile_png).is_file():
                msg.append(self.use_magick(thumbfile_png, tgt_size))
                created = True
            if not pathlib.Path(thumbfile_webp).is_file():
                msg.append(self.use_webp(thumbfile_png, save_path))
                created = True

        '''
        too many errors using Wand. also, calling ImageMagick directly allows option to strip metadata, which can be
        large and create problems
        '''
        return msg, created

    def use_magick(self, thumbfile, tgt_size):
        im = ImageMagickConvertWrapper(self.path)
        r = im.convert(thumbfile, tgt_size)
        return r

    def use_webp(self, thumbfile, base_path):
        wp = WebpConvertWrapper(thumbfile)
        r = wp.convert(base_path, 100)
        return r


