# -*- coding: utf-8 -*-
from django.conf import settings
from django.core.files.storage import FileSystemStorage
import os


class OverwriteStorage(FileSystemStorage):
    '''
    Allows overwrite of FileSystemStorage. fs = FileSystemStorage(location='/media/photos')
    '''
    def get_available_name(self, name, max_length=None):

        if self.exists(name):
            os.remove(os.path.join(self.location, name))
        return name


def poster_storage():
    """
    Storage for uploaded posters, in MEDIA_ROOT (POSTER_ROOT). A callable, so that migrations refer
    to it by name instead of recording one deployment's media path.
    """
    return OverwriteStorage(settings.MEDIA_ROOT)
