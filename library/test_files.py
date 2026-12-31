"""A small real PDF for tests."""
import io

import pypdfium2 as pdfium


def pdf_bytes(pages=2):
    doc = pdfium.PdfDocument.new()
    for _ in range(pages):
        doc.new_page(300, 400)
    out = io.BytesIO()
    doc.save(out)
    doc.close()
    return out.getvalue()
