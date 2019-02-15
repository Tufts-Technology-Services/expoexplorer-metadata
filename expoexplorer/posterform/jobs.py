from django_rq import job
from .generate_thumbs import ThumbGenerator


@job('thumbnail')
def process_thumbnails(model):

    try:
        model.thumbnail_status = 'processing'
        model.save()

        tg = ThumbGenerator()
        tg.generate(model)

        model.thumbnail_status = 'complete'
        model.save()

    except Exception as e:
        model.thumbnail_status = 'failed'
        model.save()
