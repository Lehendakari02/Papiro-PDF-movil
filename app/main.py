"""Papiro PDF for phones: minimal reader (proof M.0).

Pages are drawn by PyMuPDF and shown by Qt Quick: one finger scrolls,
two fingers zoom, a double tap zooms in or back.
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
    """Serves "page/<number>/<width>" as an image of that page."""

    def __init__(self, document):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.document = document

    def requestImage(self, image_id, size, requested_size):
        number, width = (int(part) for part in image_id.split("/")[:2])
        page = self.document[number]
        zoom = max(width, 1) / page.rect.width
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        image = QImage(pixmap.samples, pixmap.width, pixmap.height,
                       pixmap.stride, QImage.Format.Format_RGB888).copy()
        size.setWidth(image.width())
        size.setHeight(image.height())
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

    @Slot(int, result=float)
    def ratio(self, number):
        """Height divided by width, to size each page before it is drawn."""
        rect = self.document[number].rect
        return rect.height / rect.width

    @Slot()
    def firstPageShown(self):
        print(f"Primera página en {time.perf_counter() - STARTED:.2f} s", flush=True)


def main(argv):
    if len(argv) > 1:
        path = Path(argv[1])
    else:  # the sample: next to this file in the app, in pruebas/ when developing
        path = next(p for p in (HERE / "boe.pdf", HERE.parent / "pruebas" / "boe.pdf")
                    if p.exists())
    app = QGuiApplication(argv)
    document = pymupdf.open(path)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("pdf", PageImages(document))
    reader = Reader(document, path.stem)
    engine.setInitialProperties({"reader": reader})
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
