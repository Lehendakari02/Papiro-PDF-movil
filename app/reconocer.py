"""Reconocer texto: the text of scanned pages, read inside the phone.

The pages are drawn, read (``app/leer_letras.py``, with the desktop program's
``app.core.ocr``) and, at the end, written as invisible text in one change:
Deshacer takes it all away. Each page read is kept apart at once
(``app.core.ocr_cache``): if Android closes the app halfway, reading them
again finds those already done. Reading, marking and turning pages go on
meanwhile.
"""

import contextlib
import os
import threading
import time
from dataclasses import replace
from pathlib import Path

import pymupdf
from PySide6.QtCore import Property, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from fallos import Apart
import leer_letras
from app.core import ocr
from app.core.ocr_cache import FOLDER_NAME, OcrCache, picture_key
from app.core.text_layer import AddTextLayer, PageLayer
from leer import awake

FIRST = 3        # pages looked at when a PDF opens, to offer reading them
SETTING = "reconocer/idioma"
OFFERED = "reconocer/ofrecido/"


def gently():
    """This thread gives way: what is on the screen goes first (on Android, as
    on Linux, each thread has its own turn)."""
    with contextlib.suppress(OSError, AttributeError):
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)


class Recognition(QObject):
    looked = Signal()                 # ``scanned`` and ``again`` are known
    offered = Signal()                # the PDF just opened is a scan
    progressChanged = Signal()
    # How it went: "done", "stopped", "nothing" (no letters in them) or
    # "failed"; pages with their text now, and pages that could not be read.
    finished = Signal(str, int, int)
    _seen = Signal(list, list, bool)
    _step = Signal(int)
    _read = Signal(object, int, bool)
    _written = Signal(object, object, int, int, bool)

    def __init__(self, reader, data):
        super().__init__()
        self.reader = reader
        self.marks = reader.marks
        self.data = Path(data)
        self.cache = OcrCache(self.data / FOLDER_NAME)
        self._scanned, self._again = [], []
        self._known = False
        self._total = self._done = 0
        self._where = {}              # number of each page asked for -> where it is now
        self._replace = False
        self._letters = None
        self._closed = threading.Event()
        self._apart = Apart("reconocer", initializer=gently)
        self._seen.connect(self._looked)
        self._step.connect(self._stepped)
        self._read.connect(self._all_read)
        self._written.connect(self._end)
        self.marks.pagesChanged.connect(self._moved)
        self.marks.pageChanged.connect(self._forget_known)

    # ---- Which pages are pictures. ----
    @Property("QVariantList", notify=looked)
    def scanned(self):
        """Pages that are a picture, without text."""
        return self._scanned

    @Property("QVariantList", notify=looked)
    def again(self):
        """Pages that are a picture with the text already read, here or by another program."""
        return self._again

    @Property(bool, notify=looked)
    def known(self):
        return self._known

    @Property(bool, constant=True)
    def possible(self):
        return leer_letras.there_is()

    def _forget_known(self, *_):
        self._known = False

    @Slot()
    def look(self):
        """Which pages can be read. The answer: ``looked``."""
        if self._known:
            self.looked.emit()
        elif not self._total:
            self._apart.submit(self._look, None)

    @Slot()
    def lookToOffer(self):
        """A PDF just opened: offered once for each, if it begins as a scan."""
        if not self.reader.settings.value(OFFERED + self._key()) and self.possible:
            self._apart.submit(self._look, FIRST)

    def _key(self):
        return str(self.reader.path).replace("/", "|")

    def _look(self, how_many):
        started = time.perf_counter()
        scanned, again = [], []
        page = 0
        while not self._closed.is_set():
            with self.marks.lock:  # let go between pages: the screen draws them
                document = self.marks.document
                if page >= min(document.page_count, how_many or document.page_count):
                    break
                with contextlib.suppress(Exception):  # a damaged page is not a scan
                    if ocr.looks_scanned(document[page]):
                        scanned.append(page)
                    elif how_many is None and ocr.looks_recognised(document[page]):
                        again.append(page)
            page += 1
            time.sleep(0)
        print(f"Páginas escaneadas: {len(scanned)} de {page} en {time.perf_counter() - started:.2f} s", flush=True)
        self._seen.emit(scanned, again, how_many is None)

    def _looked(self, scanned, again, whole):
        if not whole:
            if scanned:
                self.reader.settings.setValue(OFFERED + self._key(), 1)
                self.offered.emit()
            return
        self._scanned, self._again, self._known = scanned, again, True
        self.looked.emit()

    # ---- The language. ----
    @Property("QVariantList", constant=True)
    def languages(self):
        return [ocr.AUTOMATIC, *(each for each in ocr.LANGUAGES if ocr.has_language(each))]

    @Slot(result=str)
    def language(self):
        kept = self.reader.settings.value(SETTING, ocr.AUTOMATIC)
        return kept if kept in self.languages else ocr.AUTOMATIC

    @Slot(str)
    def setLanguage(self, language):
        self.reader.settings.setValue(SETTING, language)

    # ---- Reading them. ----
    @Property(int, notify=progressChanged)
    def total(self):
        """How many are being read (0: none)."""
        return self._total

    @Property(int, notify=progressChanged)
    def pagesDone(self):
        return self._done

    @Slot("QVariantList", bool, result=bool)
    def start(self, pages, replace):
        """``replace``: they have their text already; read again, it goes."""
        pages = sorted({int(p) for p in pages})
        if self._total or not pages:
            return False
        self._where = dict(enumerate(pages))
        self._total, self._done, self._replace = len(pages), 0, bool(replace)
        self._letters = leer_letras.Letters()
        self.progressChanged.emit()
        awake(self.data, True)
        self._apart.submit(self._work, self.language(), self._letters)
        return True

    @Slot()
    def cancel(self):
        """What was read already is written."""
        if self._letters is not None:
            self._letters.stop.set()

    def _work(self, choice, letters):
        read, failures, last = {}, 0, None
        with leer_letras.use(letters):
            for number in list(self._where):
                if letters.stop.is_set():
                    break
                started = time.perf_counter()
                try:
                    with self.marks.lock:
                        page = self._where.get(number)
                        if page is None or page < 0:
                            continue  # taken away meanwhile
                        grey, dpi = ocr.page_picture(self.marks.document[page])
                        pymupdf.TOOLS.store_shrink(100)  # the scan, unpacked: some 25 MB each
                    key = picture_key(grey.width, grey.height, dpi, grey.samples, choice)
                    found = self.cache.get(key, number)
                    if found is None:
                        found = ocr.read_picture(grey, dpi, number, choice, last)
                        self.cache.put(key, found)
                    last = found.language
                    read[number] = (found, key)
                    print(f"Texto reconocido: {len(found.words)} palabras en {time.perf_counter() - started:.2f} s", flush=True)
                except Exception as failure:  # a page that cannot be read: the others go on
                    if letters.stop.is_set():
                        break
                    print(f"No se pudo reconocer: {failure!r}", flush=True)
                    failures += 1
                self._step.emit(len(read) + failures)
            stopped = letters.stop.is_set()
            letters.close()
        self._read.emit(read, failures, stopped)

    def _stepped(self, done):
        self._done = done
        self.progressChanged.emit()

    def _moved(self, places):
        """Pages put in, moved or taken away while the others are read."""
        self._forget_known()
        with self.marks.lock:
            for number, page in self._where.items():
                if page is not None:
                    self._where[number] = places[page] if 0 <= page < len(places) and places[page] >= 0 else None

    def _all_read(self, read, failures, stopped):
        if self._closed.is_set():
            return
        layers = [PageLayer.of(replace(found, page=self._where[number]))
                  for number, (found, _key) in sorted(read.items())
                  if found.words and self._where.get(number) is not None]
        if not layers:
            self._end(None, None, 0, failures, stopped)
            return
        order = AddTextLayer(tuple(sorted(layers, key=lambda layer: layer.page)), self._replace)
        self._apart.submit(self._write, order, self.marks.unsaved_count, read, failures, stopped)

    def _write(self, order, changes, read, failures, stopped):
        try:
            with self.marks.lock:
                if self.marks.unsaved_count != changes:  # the pages may be others: asked again
                    self._read.emit(read, failures, stopped)
                    return
                order, pages = self.marks.carry_out(order)
            self.cache.forget(key for _found, key in read.values())
            self._written.emit(order, pages, len(pages), failures, stopped)
        except Exception as failure:
            print(f"No se pudo escribir el texto: {failure!r}", flush=True)
            self._written.emit(None, None, 0, failures + len(read), stopped)

    def _end(self, order, pages, count, failures, stopped):
        self._total = self._done = 0
        self._where, self._letters = {}, None
        self._known = False
        awake(self.data, False)
        self.progressChanged.emit()
        if order is not None:
            self.marks.carried_out(order, pages)
        how = "done" if count else "stopped" if stopped else "failed" if failures else "nothing"
        self.finished.emit(how, count, failures)

    def close(self):
        """Another PDF takes over: what was read stays in its folder."""
        self._closed.set()
        self.cancel()
        self._apart.shutdown(wait=False, cancel_futures=True)
