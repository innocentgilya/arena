"""Books and past papers, one page at a time, as pictures.

The PDF itself never leaves the server. Each page carries the reader's email, so a photo or
a copied picture can be traced back to the account it came from.
"""
import io
import os
import tempfile
import threading
from pathlib import Path

import pypdfium2 as pdfium
from django.http import Http404, HttpResponse
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

WIDTH, QUALITY = 1200, 72       # sharp on a phone, light on data
SMALL, SMALL_QUALITY = 800, 45  # Data saver
COPIES = Path(tempfile.gettempdir()) / 'studyarena-pdfs'
COPIES_LIMIT = 150 * 1024 * 1024  # on Cloud Run this folder uses memory

_lock = threading.Lock()   # pdfium can do one thing at a time


def _local(item):
    """A path to the PDF on this machine; files in Cloud Storage are copied here once."""
    file = item.pdf_file
    if not file:
        raise Http404('This item has no PDF.')
    try:
        return file.path
    except NotImplementedError:
        pass
    copy = COPIES / file.name.replace('/', '__')
    if not copy.exists():
        COPIES.mkdir(parents=True, exist_ok=True)
        part = copy.with_name(f'{copy.name}.{os.getpid()}.{threading.get_ident()}.part')
        with file.open('rb') as source, open(part, 'wb') as target:
            for chunk in source.chunks():
                target.write(chunk)
        part.replace(copy)
        _tidy(copy)
    os.utime(copy)
    return copy


def _tidy(keep):
    """Remove the copies read longest ago once they take too much room."""
    copies = sorted(COPIES.glob('*.pdf'), key=lambda p: p.stat().st_mtime, reverse=True)
    room = COPIES_LIMIT
    for copy in copies:
        room -= copy.stat().st_size
        if room < 0 and copy != keep:
            copy.unlink(missing_ok=True)


def _open(item):
    try:
        return pdfium.PdfDocument(_local(item))
    except FileNotFoundError:
        raise Http404('The PDF file is missing on the server.')
    except pdfium.PdfiumError:
        raise Http404('This file is not a PDF. Upload the PDF again in the admin.')


def shapes(item):
    """The height of every page for a width of 1, so space can be kept before the picture arrives."""
    with _lock:
        doc = _open(item)
        try:
            sizes = [doc.get_page_size(i) for i in range(len(doc))]
        finally:
            doc.close()
    return [round(h / w, 4) if w else 1.414 for w, h in sizes]


def picture(item, number, reader, small=False):
    """Page `number` (from 1) as a WebP picture, marked with who is reading."""
    with _lock:
        doc = _open(item)
        try:
            if not 1 <= number <= len(doc):
                raise Http404('There is no such page.')
            page = doc[number - 1]
            scale = (SMALL if small else WIDTH) / (page.get_width() or WIDTH)
            image = page.render(scale=scale).to_pil().convert('RGB').copy()
        finally:
            doc.close()
    out = io.BytesIO()
    _mark(image, f'{reader}  {timezone.localdate():%d/%m/%Y}').save(
        out, 'WEBP', quality=SMALL_QUALITY if small else QUALITY, method=2)
    return out.getvalue()


def _mark(image, text):
    font = ImageFont.load_default(image.width // 40)
    left, top, right, bottom = font.getbbox(text)
    tile = Image.new('L', (right + 160, 300), 0)
    ImageDraw.Draw(tile).text((40, 120), text, font=font, fill=44)
    side = int((image.width ** 2 + image.height ** 2) ** .5) + 1
    sheet = Image.new('L', (side, side), 0)
    for row, y in enumerate(range(0, side, tile.height)):
        for x in range(-(row % 2) * tile.width // 2, side, tile.width):
            sheet.paste(tile, (x, y))
    sheet = sheet.rotate(28, resample=Image.BILINEAR)
    x, y = (side - image.width) // 2, (side - image.height) // 2
    image.paste((16, 29, 77), (0, 0), sheet.crop((x, y, x + image.width, y + image.height)))
    return image


def response(item, number, user, small=False):
    res = HttpResponse(picture(item, int(number), user.email, small), content_type='image/webp')
    res['Cache-Control'] = 'private, no-store'
    return res
