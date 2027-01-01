"""Profile pictures: the learner drags and zooms the photo in a circle, and only that part is saved."""
import io

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

SIDE = 320                    # saved size, in pixels: twice the biggest circle it is shown in
MAX_BYTES = 12 * 1024 * 1024
MAX_ZOOM = 4                  # the same limit as the slider


def parse_crop(text):
    """"x,y,size" from the form: the left and top edge as parts of the width and height, and the
    side of the square as a part of the shorter side. None (use the middle) if it makes no sense."""
    try:
        x, y, size = (float(v) for v in (text or '').split(','))
    except ValueError:
        return None
    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < size <= 1):  # also refuses NaN
        return None
    return x, y, max(size, 1 / MAX_ZOOM)


def square(upload, crop=None):
    """The chosen square of an uploaded photo as a small JPEG, the right way up. Saving it afresh
    also drops what cameras hide in photos, such as where they were taken."""
    upload.seek(0)
    img = ImageOps.exif_transpose(Image.open(upload))
    w, h = img.size
    if crop:
        side = max(1, round(crop[2] * min(w, h)))
        left, top = round(crop[0] * w), round(crop[1] * h)
    else:
        side = min(w, h)
        left, top = (w - side) // 2, (h - side) // 2
    left, top = min(left, w - side), min(top, h - side)
    img = img.crop((left, top, left + side, top + side))
    if img.mode != 'RGB':  # see-through parts become white
        img = img.convert('RGBA')
        img = Image.alpha_composite(Image.new('RGBA', img.size, 'white'), img).convert('RGB')
    if side > SIDE:
        img = img.resize((SIDE, SIDE), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, 'JPEG', quality=88)
    return ContentFile(out.getvalue(), name='photo.jpg')
