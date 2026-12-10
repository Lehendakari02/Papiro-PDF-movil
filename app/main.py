"""Papiro PDF for phones: minimal reader (proof M.0).

Pages are drawn by PyMuPDF and shown by Qt Quick: one finger scrolls,
two fingers zoom, a double tap zooms in or back. Zoomed in, only the piece
of the page on the screen is drawn sharp (a whole page at 6x would take
a minute on a slow phone).
"""

import sys
import time
from pathlib import Path

import pymupdf
from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider

HERE = Path(__file__).resolve().parent
STARTED = time.perf_counter()


class PageImages(QQuickImageProvider):
    """Draws pages for the screen.

    "page/<number>/<width>": the whole page, <width> pixels wide. Used at
    the normal size (page as wide as the screen), so it is cheap.
    "tile/<number>/<width>/<x0>/<y0>/<x1>/<y1>": only a piece of the page,
    as if the whole page were <width> pixels wide; the piece goes from
    (x0, y0) to (x1, y1), as fractions of the page (0 to 1). Used when
    zoomed in, so only what is on the screen is drawn.
    """

    def __init__(self, document):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.document = document

    def requestImage(self, image_id, size, requested_size):
        started = time.perf_counter()
        kind, number, width, *piece = image_id.split("/")
        page = self.document[int(number)]
        zoom = max(int(width), 1) / page.rect.width
        clip = None
        if kind == "tile":
            x0, y0, x1, y1 = (float(part) for part in piece[:4])
            r = page.rect
            clip = pymupdf.Rect(r.x0 + x0 * r.width, r.y0 + y0 * r.height,
                                r.x0 + x1 * r.width, r.y0 + y1 * r.height)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False)
        image = QImage(pixmap.samples, pixmap.width, pixmap.height,
                       pixmap.stride, QImage.Format.Format_RGB888).copy()
        size.setWidth(image.width())
        size.setHeight(image.height())
        if kind == "tile":
            print(f"Trozo de la página {int(number) + 1}: {image.width()}x{image.height()} "
                  f"en {time.perf_counter() - started:.2f} s", flush=True)
        return image


class Reader(QObject):
    """What the QML side needs to know about the open document."""

    changed = Signal()

    def __init__(self, document, name):
        super().__init__()
        self.document = document
        self._name = name

    @Property(str, notify=changed)
    def name(self):
        return self._name

    @Property(int, notify=changed)
    def pageCount(self):
        return self.document.page_count

    @Slot(result="QVariantList")
    def ratios(self):
        """Height divided by width of every page, to size them before they are
        drawn. Asked once at the start: the screen never waits for Python."""
        return [page.rect.height / page.rect.width for page in self.document]

    @Slot(str)
    def log(self, message):
        """For the emulator test: what the screen did, in the app's log."""
        print(message, flush=True)

    @Slot()
    def firstPageShown(self):
        print(f"Primera página en {time.perf_counter() - STARTED:.2f} s", flush=True)


def sample():
    """The sample: next to this file in the app, in pruebas/ when developing."""
    return next(p for p in (HERE / "boe.pdf", HERE.parent / "pruebas" / "boe.pdf") if p.exists())


def load(path):
    """Opens the PDF and the reading screen; returns the QML engine."""
    document = pymupdf.open(path)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("pdf", PageImages(document))
    reader = Reader(document, Path(path).stem)
    engine.setInitialProperties({"reader": reader})
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    engine.reader = reader  # keeps it alive as long as the screen
    return engine


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else sample()
    app = QGuiApplication(argv)
    engine = load(path)
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
