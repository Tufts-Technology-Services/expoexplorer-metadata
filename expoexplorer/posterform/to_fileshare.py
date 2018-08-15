from django.utils.text import slugify
from django.conf import settings
from .models import StudentInfo
from .utils import get_year
from .smb import FileShareHandler
from constance import config
import os


def get_course_shortname(course):
    if course is None:
        return 'not course affiliated'
    else:
        return course.short_name.strip()


def generate_filename(poster):
    student = StudentInfo.objects.filter(poster=poster)[0]
    name_list = [student.last_name, student.first_name, get_course_shortname(poster.course),
                 get_year(poster.acad_year, poster.semester)]
    name = ' '.join(name_list)
    name = to_filename(name)
    filename_template = '{0}.pdf'

    path_template = '{0}/PostersComplete{1}{2}/{3}/'
    path = path_template.format(poster.acad_year, poster.semester, get_year(poster.acad_year, poster.semester),
                                to_filename(get_course_shortname(poster.course)))

    return path, filename_template.format(name)


def to_filename(name):
    # replace all chars not whitespace, alphanumeric, dash, underscore with dashes. convert to ascii
    name = slugify(name)
    # do we care if original dashes are replaced with underscores?
    name = name.replace('-', '_')
    return name


def transfer_poster(poster_model):

    generated_path, generated_filename = generate_filename(poster_model)
    print(generated_path)
    print(generated_filename)

    path = os.path.join(config.FILESHARE_POSTER_PATH, generated_path)
    print(path)

    poster_path = os.path.join(settings.MEDIA_ROOT, poster_model.pdf_poster.name)
    print(poster_path)

    fsh = FileShareHandler(userID=config.FILESHARE_USERNAME, password=config.FILESHARE_PASSWD,
                           server_name=config.FILESHARE_SERVER, share=config.FILESHARE)

    try:
        fsh.connect()
        fsh.write_file(poster_path, path, generated_filename, make_dirs=True, overwrite=True)
    finally:
        fsh.close()

