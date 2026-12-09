"""M.0: PyMuPDF on Android opens the BOE, finds a word and draws a page."""

import sys
import time
from pathlib import Path

import pymupdf

started = time.monotonic()
here = Path(__file__).resolve().parent
document = pymupdf.open(here / "boe.pdf")
print(f"PyMuPDF {pymupdf.VersionBind} (MuPDF {pymupdf.VersionFitz}) on {sys.platform}")
print(f"Pages: {document.page_count}")
found = document[0].search_for("Constitución")
print(f"'Constitución' on page 1: {len(found)} times")
picture = document[0].get_pixmap(dpi=150)
print(f"Page 1 drawn: {picture.width}x{picture.height}")
annotated = pymupdf.open()
annotated.insert_pdf(document, to_page=0)
annotated[0].add_highlight_annot(found[0])
data = annotated.tobytes()
print(f"Highlighted and saved: {len(data)} bytes")
print(f"Took {time.monotonic() - started:.2f} s")
if document.page_count < 2 or not found or picture.width < 100:
    sys.exit("The engine does not work")
print("The engine works on this device.")
