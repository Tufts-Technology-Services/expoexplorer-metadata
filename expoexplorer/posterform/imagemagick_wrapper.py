import subprocess


class ImageMagickConvertWrapper:
    """
    generates thumbnails from image files for use in the poster tool. Expects the images to be local.
    requires pdftoppm utility to be installed on the local machine to handle pdfs (posters)
    """

    def __init__(self, image_file):
        self.image_file = image_file

    def convert(self, tgt_filename, long_edge_tgt):
        """
        convert the input image file to tgt_filename extension format, and resize with long edge = long_edge_tgt
        :param tgt_filename:
        :param long_edge_tgt:
        :return:
        """
        print('converting {0} to {1} using GraphicsMagick directly...'.format(self.image_file, tgt_filename))
        size_str = str(long_edge_tgt) + 'x' + str(long_edge_tgt)
        try:
            file_ref = (self.image_file + '[0]') if self.image_file.lower().endswith('pdf') else self.image_file
            cmd = ['gm', 'convert', file_ref, '-strip', '-resize', size_str, '-background',
                   'white', tgt_filename]
            s = subprocess.check_output(cmd)
            return s
        except subprocess.CalledProcessError as e:
            print('error: {}'.format(e.output))
            raise e

    @staticmethod
    def get_size(image_file):
        """
        calls GraphicsMagick 'identify' command to get the size of the image as w, h tuple
        :param image_file:
        :return:
        """
        s = subprocess.check_output(['gm', 'identify', '-format', '"%w,%h"', image_file])
        wh_list = s.decode('utf-8').strip('"').split(',')
        return int(wh_list[0]), int(wh_list[1])
