import subprocess
import os


class WebpConvertWrapper:
    """
    converts PNG images to WEBP for use in the poster tool. Expects the images to be local.
    requires libwebp and libwebp-devel packages to be installed on the local machine
    """

    def __init__(self, source_path):
        self.source_path = source_path

    def convert(self, target_basepath, quality):
        """
        convert the input image file to webp version at target_path
        :param target_path:
        :param quality:
        :return:
        """
        # cwebp -lossless -exact -q 100 1500/cde04eda-12e6-4ed4-a7b5-2244e2d48a5e.png -o cde04eda-12e6-4ed4-a7b5-2244e2d48a5e.webp
        # gm convert 1500/cde04eda-12e6-4ed4-a7b5-2244e2d48a5e.png -define webp:lossless=true test.webp
        tgt_filename = os.path.splitext(os.path.basename(self.source_path))[0]
        tgt_path = os.path.join(target_basepath, f'{tgt_filename}.webp')
        print('converting {0} to {1} using graphicsmagick directly...'.format(self.source_path, tgt_path))

        try:
            cmd = ['gm', 'convert', self.source_path, '-define', 'webp:lossless=true', tgt_path]
            s = subprocess.check_output(cmd)
            return s
        except subprocess.CalledProcessError as e:
            print('error: {}'.format(e.output))
            raise e
