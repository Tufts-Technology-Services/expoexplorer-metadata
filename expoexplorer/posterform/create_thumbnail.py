import pathlib
import os

from .imagemagick_wrapper import ImageMagickConvertWrapper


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
        newfile_base = os.path.splitext(os.path.basename(self.path))[0]
        if len(newfile_base.strip()) == 0:
            raise Exception('Invalid filename provided. Length is 0 from {}'.format(self.path))
        newfile = newfile_base + '.png'
        save_path = self.thumbpath.format(tgt_size)
        # create the directory if it doesn't exist
        pathlib.Path(save_path).mkdir(parents=True, exist_ok=True)

        thumbfile = save_path + newfile
        if not overwrite:
            if pathlib.Path(thumbfile).is_file():
                return

        '''
        too many errors using Wand. also, calling ImageMagick directly allows option to strip metadata, which can be
        large and create problems
        '''
        return self.use_magick(thumbfile, tgt_size)

    def use_magick(self, thumbfile, tgt_size):
        im = ImageMagickConvertWrapper(self.path)
        im.convert(thumbfile, tgt_size)
        return thumbfile



