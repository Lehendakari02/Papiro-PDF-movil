"""Propiedades: what the PDF says of itself, with the desktop program's
reading and its order to change the title, the author, the subject and the
key words (``app.core.properties``). And a zone of a page, as a picture."""

import time

import pymupdf
from PySide6.QtCore import QObject, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core.properties import INFO_KEYS, SetInfo, read_properties

SHARP = 300 / 72        # a captured zone: as printed
MOST_PIXELS = 24_000_000


class Facts(QObject):
    def __init__(self, reader):
        super().__init__()
        self.reader = reader
        self._read = None

    @Slot(result="QVariantMap")
    def read(self):
        with self.reader.lock:
            self._read = found = read_properties(self.reader.document)
        return {**found.info, "created": found.created, "modified": found.modified, "version": found.version,
                "pages": found.pages, "size": found.page_size, "differ": found.sizes_differ,
                "fonts": [{"name": font.name, "inside": font.embedded} for font in found.fonts],
                "encrypted": found.encrypted, "signatures": found.signatures, "fields": found.fields,
                "attachments": found.attachments, "pdfa": found.pdfa, "tagged": found.tagged,
                "forbidden": [what for what, allowed in found.permissions.items() if not allowed]}

    @Slot(str, str, str, str, result=bool)
    def change(self, title, author, subject, keywords):
        """True if something changed (Deshacer takes it back)."""
        before = tuple(self._read.info.get(key, "") for key in INFO_KEYS)
        after = tuple(" ".join(text.split()) for text in (title, author, subject, keywords))
        if after == before or not self.reader.marks._do(SetInfo(before, after, self._read.xml)):
            return False
        print("Propiedades cambiadas", flush=True)
        return True

    # ---- A zone of a page, as a picture. ----
    def _capture(self, page, left, top, right, bottom):
        """What is left out on each side, in parts of the page. In the colours
        of the paper, not of the night."""
        with self.reader.lock:
            sheet = self.reader.document[page]
            r = sheet.rect
            clip = pymupdf.Rect(r.x0 + left * r.width, r.y0 + top * r.height, r.x1 - right * r.width, r.y1 - bottom * r.height)
            zoom = min(SHARP, (MOST_PIXELS / max(1.0, clip.width * clip.height)) ** 0.5)
            return self.reader.images.pixmap(sheet, pymupdf.Matrix(zoom, zoom), clip).tobytes("png")

    @Slot(int, float, float, float, float, str, result=bool)
    def capture(self, page, left, top, right, bottom, url):
        """Kept at ``url`` or, without it, lent to another app."""
        started = time.perf_counter()
        try:
            picture = self._capture(page, left, top, right, bottom)
        except Exception as error:  # a damaged page: said, never a dead screen
            print(f"No se pudo capturar: {error!r}", flush=True)
            return False
        print(f"Zona capturada: {len(picture) // 1024} KB en {time.perf_counter() - started:.2f} s", flush=True)
        if url:
            return self.reader._write_out(url, picture)

        def lent(target):
            target.write_bytes(picture)
            return target
        return self.reader._lend(f"{self.reader.name or 'página'} - {page + 1}.png", lent)
