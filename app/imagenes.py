"""A picture of the phone, ready to put on a page («Imagen»).

As light as it can be without showing: a photo stays a JPEG, upright, and one
with more points than a printed page needs is made smaller. What Qt cannot
read (the HEIC photos of many phones), Android can: the Java side turns it
into a JPEG (android/recetas/actividad).
"""

from PySide6.QtCore import QBuffer, QByteArray, QFile, QIODevice, QSize, Qt, QUrl
from PySide6.QtGui import QImage, QImageReader

LONGEST = 3508  # points: an A4 page printed at 300 per inch, as on the computer
QUALITY = 90
HEAVY = 1_500_000  # bytes: a PNG over this is a photo, better as a JPEG


def _written(image, kind, quality=-1):
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    return bytes(buffer.data()) if image.save(buffer, kind, quality) else b""


def bytes_of(url):
    """What is in the file chosen (content://… on the phone), or None."""
    address = QUrl(url)
    source = QFile(address.toLocalFile() if address.isLocalFile() else url)
    if not source.open(QIODevice.OpenModeFlag.ReadOnly):
        return None
    data = bytes(source.readAll().data())
    source.close()
    return data


def ready(data):
    """The JPEG or PNG for the page, or None if Qt cannot read it."""
    held = QByteArray(data)
    buffer = QBuffer(held)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    reader.setAutoTransform(True)  # a phone keeps photos lying down, with a note of how to turn them
    photo = bytes(reader.format().data()).lower() in (b"jpeg", b"jpg")
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > LONGEST:
        # Read small from the start: a photo of 50 megapixels would not fit in a modest phone.
        reader.setScaledSize(size.scaled(QSize(LONGEST, LONGEST), Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull() or image.width() < 2 or image.height() < 2:
        return None
    if image.hasAlphaChannel():
        return _written(image, "PNG") or None
    plain = image.convertToFormat(QImage.Format.Format_RGB32)
    if photo:
        return _written(plain, "JPEG", QUALITY) or None
    png = _written(image, "PNG")
    if len(png) > HEAVY:
        jpeg = _written(plain, "JPEG", QUALITY)
        if jpeg and len(jpeg) < len(png) / 2:
            return jpeg
    return png or None
