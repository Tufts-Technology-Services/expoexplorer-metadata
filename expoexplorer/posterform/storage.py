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
