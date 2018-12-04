import subprocess
import logging


class ImageMagickConvertWrapper:
    """
    generates thumbnails from poster PDFs for use in the poster tool. Expects the pdfs to be local.
    requires pdftoppm utility to be installed on the local machine
    """
    def __init__(self, pdf_file):
        self.logger = logging.getLogger('ImageMagickConvertWrapper')
        self.pdf_file = pdf_file

    def convert(self, tgt_filename, long_edge_tgt):
        """
        convert the pdf input file to tgt_filename extension format, and resize with long edge = long_edge_tgt
        :param tgt_filename:
        :param long_edge_tgt:
        :return:
        """
        print('converting {0} to {1} using ImageMagick directly...'.format(self.pdf_file, tgt_filename))
        size_str = str(long_edge_tgt) + 'x' + str(long_edge_tgt)
        try:
            s = subprocess.check_output(['convert', self.pdf_file + '[0]', '-strip', '-flatten', '-resize', size_str, '-background',
                                         'white', tgt_filename])
            self.logger.debug(s)
            self.logger.debug('No errors reported by ImageMagick')
        except subprocess.CalledProcessError as e:
            self.logger.error(e)
            self.logger.error('error: {}'.format(e.output))
            raise e

    @staticmethod
    def get_size(pdf_file):
        """
        calls ImageMagick 6 'identify' command to get the size of the pdf as w, h tuple
        :param pdf_file:
        :return:
        """
        s = subprocess.check_output(['identify', '-format', '"%[fx:w],%[fx:h]"', pdf_file])
        wh_list = s.decode('utf-8').strip('"').split(',')
        return int(wh_list[0]), int(wh_list[1])


