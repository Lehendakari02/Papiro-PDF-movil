"""Reading the letters of a picture (OCR), without stopping the screen.

The desktop program reads scans in a separate process, because PyMuPDF keeps
all of Python waiting while Tesseract works. An Android app has no other
process to give it to, so here the same Tesseract, the one inside MuPDF's
library, is called directly (its C interface, with ctypes): Python goes on
meanwhile, and it can be stopped in the middle of a page.

``use()`` puts this in the place of ``app.core.ocr``'s own call; the rest
(straightening, telling the language, the words' places) is the program's.
"""

import contextlib
import ctypes
import threading
from ctypes import c_bool, c_char_p, c_int, c_size_t, c_void_p
from pathlib import Path

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import ocr

CANCEL = ctypes.CFUNCTYPE(c_bool, c_void_p, c_int)
ONLY_ONE = threading.Lock()
WORD = 5  # the level of a word in Tesseract's table


class Stopped(Exception):
    """Told to stop in the middle of a page."""


class Letters:
    """Tesseract, with one language at a time in memory."""

    def __init__(self, library=None):
        self.lib = library or load()
        self.api = None
        self.language = None
        self.memory = None
        self.stop = threading.Event()
        self._ask = CANCEL(lambda _what, _words: self.stop.is_set())

    def _start(self, language):
        if self.language == language:
            return
        self.close()
        # MuPDF's Leptonica (Tesseract's picture library) takes its memory from
        # a MuPDF context: one of our own, for PyMuPDF's is not to be shared
        # between threads. Only one can be given at a time.
        if not ONLY_ONE.acquire(timeout=30):
            raise ocr.OcrError("Tesseract is busy")
        self.memory = self.lib.fz_new_context_imp(None, None, 0, version().encode())
        self.lib.fz_set_leptonica_mem(self.memory)
        api = self.lib.TessBaseAPICreate()
        if self.lib.TessBaseAPIInit3(api, str(ocr.tessdata_dir()).encode(), language.encode()):
            self.lib.TessBaseAPIDelete(api)
            self._memory_back()
            raise ocr.OcrError(f"Tesseract cannot start with «{language}»")
        self.api, self.language = api, language

    def close(self):
        if self.api is not None:
            self.lib.TessBaseAPIEnd(self.api)
            self.lib.TessBaseAPIDelete(self.api)
            self._memory_back()
        self.api = self.language = None

    def _memory_back(self):
        self.lib.fz_clear_leptonica_mem(self.memory)
        self.lib.fz_drop_context(self.memory)
        self.memory = None
        ONLY_ONE.release()

    def read(self, picture, language=ocr.LANGUAGE):
        """The words of a PyMuPDF picture and its text, line by line: what
        ``app.core.ocr._read_picture`` gives."""
        import pymupdf

        lib = self.lib
        self._start(ocr.FILE_OF.get(language, language))
        grey = pymupdf.Pixmap(pymupdf.csGRAY, picture)  # what MuPDF gives it too
        lib.TessBaseAPISetImage(self.api, grey.samples, grey.width, grey.height, 1, grey.stride)
        lib.TessBaseAPISetSourceResolution(self.api, picture.xres)
        monitor = lib.TessMonitorCreate()
        try:
            lib.TessMonitorSetCancelFunc(monitor, self._ask)
            failed = lib.TessBaseAPIRecognize(self.api, monitor)
            if self.stop.is_set():
                raise Stopped
            if failed:
                raise ocr.OcrError("Tesseract could not read the page")
            table = lib.TessBaseAPIGetTsvText(self.api, 0)
            try:
                rows = ctypes.string_at(table).decode("utf-8", "replace").splitlines()
            finally:
                lib.TessDeleteText(table)
        finally:
            lib.TessMonitorDelete(monitor)
            lib.TessBaseAPIClear(self.api)
        point = 72 / picture.xres
        words, lines, last = [], [], None
        for row in rows:
            cells = row.split("\t")
            if len(cells) < 12 or cells[0] != str(WORD) or not cells[11].strip():
                continue
            x, y, wide, high = (int(cell) * point for cell in cells[6:10])
            text = cells[11].strip()
            if language == ocr.CATALAN:
                text = ocr._GEMINATE.sub("·", text)
            words.append(ocr.OcrWord((x, y, x + wide, y + high), text))
            line = cells[1:5]  # page, block, paragraph and line
            if line != last:
                lines.append([])
                last = line
            lines[-1].append(text)
        return words, "\n".join(" ".join(line) for line in lines)


def version():
    """The MuPDF that is running, as it asks for it when making a context."""
    import pymupdf

    return ".".join(str(number) for number in pymupdf.mupdf_version_tuple)


def load():
    """MuPDF's library, already in memory with PyMuPDF. None of it is ours to build."""
    import pymupdf

    names = sorted(Path(pymupdf.__file__).parent.glob("libmupdf.so*")) or ["libmupdf.so"]
    lib = ctypes.CDLL(str(names[0]))
    for name, result, arguments in (
        ("fz_new_context_imp", c_void_p, (c_void_p, c_void_p, c_size_t, c_char_p)),
        ("fz_drop_context", None, (c_void_p,)),
        ("fz_set_leptonica_mem", None, (c_void_p,)),
        ("fz_clear_leptonica_mem", None, (c_void_p,)),
        ("TessBaseAPICreate", c_void_p, ()),
        ("TessBaseAPIDelete", None, (c_void_p,)),
        ("TessBaseAPIEnd", None, (c_void_p,)),
        ("TessBaseAPIClear", None, (c_void_p,)),
        ("TessBaseAPIInit3", c_int, (c_void_p, c_char_p, c_char_p)),
        ("TessBaseAPISetImage", None, (c_void_p, c_char_p, c_int, c_int, c_int, c_int)),
        ("TessBaseAPISetSourceResolution", None, (c_void_p, c_int)),
        ("TessBaseAPIRecognize", c_int, (c_void_p, c_void_p)),
        ("TessBaseAPIGetTsvText", c_void_p, (c_void_p, c_int)),
        ("TessDeleteText", None, (c_void_p,)),
        ("TessMonitorCreate", c_void_p, ()),
        ("TessMonitorDelete", None, (c_void_p,)),
        ("TessMonitorSetCancelFunc", None, (c_void_p, CANCEL)),
    ):
        function = getattr(lib, name)  # AttributeError: built without Tesseract
        function.restype, function.argtypes = result, arguments
    return lib


def there_is():
    """Whether this phone's MuPDF was built with Tesseract."""
    with contextlib.suppress(OSError, AttributeError):
        return bool(load())
    return False


@contextlib.contextmanager
def use(letters):
    """``app.core.ocr`` reads with ``letters`` while this lasts."""
    own, ocr._read_picture = ocr._read_picture, letters.read
    try:
        yield letters
    finally:
        ocr._read_picture = own
