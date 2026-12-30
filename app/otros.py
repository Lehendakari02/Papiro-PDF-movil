"""Word, Excel, pictures… opened as a PDF, as the desktop program does.

A PDF of its own is made among «Tus documentos» and the original never
changes. The same file opened again gives the same PDF, with whatever was
saved in it (documentos.py).
"""

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import other_formats

PHONE_PHOTOS = (b"heic", b"heix", b"mif1", b"msf1", b"hevc", b"heif", b"avif")


def is_phone_photo(path):
    """HEIC and the like: only Android can read them."""
    with open(path, "rb") as file:
        head = file.read(12)
    return head[4:8] == b"ftyp" and head[8:12] in PHONE_PHOTOS


def kind_of(path):
    """What it is, or None: nothing Papiro can open. What is named as a PDF
    is taken as one: the engine mends some that lost their beginning."""
    kind = other_formats.kind_of(path)
    if kind != other_formats.UNKNOWN:
        return kind
    if is_phone_photo(path):
        return other_formats.PICTURE
    return other_formats.PDF if path.suffix.lower() == ".pdf" else None


def readable(path, by_android):
    """The same file, or the JPEG made of a photo only Android reads."""
    if not is_phone_photo(path):
        return path
    picture = by_android(path.read_bytes())
    if not picture:
        raise other_formats.ConvertError("Android could not read the photo")
    made = path.with_name(path.stem + ".jpg")
    made.write_bytes(picture)
    path.unlink()
    return made
