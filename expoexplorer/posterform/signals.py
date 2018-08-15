from django.core.files.base import File
from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from .models import Poster
from .generate_thumbs import ThumbGenerator
from constance import config


@receiver(pre_save, sender=Poster, dispatch_uid="filename_saver")
def pdf_name_callback(sender, **kwargs):
    inst = kwargs.get('instance', None)
    inst.file_name = inst.pdf_poster.name

"""
@receiver(post_save, sender=Poster, dispatch_uid="pdf_thumbnail_creator")
def poster_callback(sender, **kwargs):
    inst = kwargs.get('instance', None)
    tg = ThumbGenerator()
    tg.generate(inst)
"""

