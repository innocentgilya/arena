"""Uploaded pictures are made small before they are saved, wherever they come from
(the website, the app or the admin), so nobody downloads a 12 MB photo to see a small circle.

Saving afresh also drops what cameras hide in photos, such as where they were taken.
"""
import io
import logging

from django.apps import apps
from django.core.files.base import ContentFile
from django.db.models.signals import pre_save
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

# model: (field, longest width, longest height) in pixels, about twice the size it is shown at
LIMITS = {
    'userauths.Profile': ('profile_picture', 320, 320),
    'library.Book': ('book_cover', 480, 720),
    'library.PastPapaer': ('book_cover', 480, 720),
    'social.AskQuestion': ('diagram', 1200, 1600),
    'learning.ExamPlan': ('cover_image', 1200, 900),
    'learning.Announcement': ('image', 1200, 1200),
}


def small(file, width, height):
    """The picture as WebP, no bigger than this, the right way up."""
    file.seek(0)
    img = ImageOps.exif_transpose(Image.open(file))
    if img.mode not in ('RGB', 'RGBA'):
        img = img.convert('RGBA' if 'transparency' in img.info or img.mode in ('LA', 'PA') else 'RGB')
    img.thumbnail((width, height), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, 'WEBP', quality=78, method=4, exif=b'')
    return ContentFile(out.getvalue())


def webp_name(name):
    return name.rsplit('/', 1)[-1].rsplit('.', 1)[0][:60] + '.webp'


def shrink_new(sender, instance, raw=False, **kwargs):
    field, width, height = LIMITS[sender._meta.label]
    file = getattr(instance, field)
    if raw or not file or file._committed:  # nothing new was uploaded
        return
    try:
        picture = small(file.file, width, height)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        logger.warning('Could not shrink %s; it is saved as it came.', file.name)
        file.file.seek(0)
        return
    picture.name = webp_name(file.name)
    setattr(instance, field, picture)


def connect():
    for label in LIMITS:
        pre_save.connect(shrink_new, sender=apps.get_model(label), dispatch_uid=f'shrink {label}')
