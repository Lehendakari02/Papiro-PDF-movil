"""Copia sin anotaciones: the PDF as it was before working on it, to pass it
on. What goes and what stays is decided by the desktop program
(``app.core.clean_copy``); the open PDF never changes."""

import contextlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import clean_copy
from app.core.combine import CombineError, Source
from app.core.saving import SaveError, write_copy


class Cleaning(QObject):
    foundChanged = Signal()
    busyChanged = Signal()
    kept = Signal(bool, int)  # written or not, and pages whose margins could not be taken away
    _seen = Signal(int, object)
    _over = Signal(bool, int)

    def __init__(self, reader, folder):
        super().__init__()
        self.reader = reader
        self.folder = Path(folder)
        self._found = {}
        self._busy = False
        self._asked = 0
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="limpia")
        self._seen.connect(self._looked)
        self._over.connect(self._finished)

    @Property("QVariantMap", notify=foundChanged)
    def found(self):
        """What the document has: {"own", "pictures", "theirs", "bookmarks",
        "margins", "sheets", "signed", "anything"}; empty while it is looked at."""
        return self._found

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    def _copy(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        base = self.folder / "limpia-base.pdf"
        with self.reader.lock:
            try:
                return Source(Path(write_copy(self.reader.document, base, self.reader.password)).replace(base), self.reader.password or None)
            finally:
                self.reader._go_on()

    @Slot()
    def look(self):
        self._asked += 1
        self._found = {}
        self.foundChanged.emit()
        self._apart.submit(self._look, self._asked)

    def _look(self, asked):
        found = {}
        try:
            seen = clean_copy.look(self._copy())
            found = {name: getattr(seen, name) for name in
                     ("own", "pictures", "theirs", "bookmarks", "margins", "sheets", "signed", "anything")}
        except (CombineError, SaveError, OSError) as error:
            print(f"No se pudo mirar: {error}", flush=True)
            found = {"trouble": True}
        self._seen.emit(asked, found)

    def _looked(self, asked, found):
        if asked == self._asked:
            self._found = found
            self.foundChanged.emit()

    @Slot(str, bool, bool, bool)
    def make(self, url, theirs, pictures, additions):
        if self._busy:
            return
        self._busy = True
        self.busyChanged.emit()
        self._apart.submit(self._make, url, clean_copy.Options(theirs, pictures, additions))

    def _make(self, url, options):
        done, left = False, 0
        target = self.folder / "limpia.pdf"
        try:
            report = clean_copy.clean(self._copy(), target, options)
            left = report.margins_left
            done = self.reader._write_out(url, target.read_bytes())
            print(f"Copia sin anotaciones: {report.annotations} fuera, {report.sheets} hojas, {report.margins} márgenes", flush=True)
        except (CombineError, SaveError, OSError) as error:
            print(f"No se pudo hacer la copia: {error}", flush=True)
        finally:
            for rest in (target, self.folder / "limpia-base.pdf"):
                with contextlib.suppress(OSError):
                    rest.unlink(missing_ok=True)
        self._over.emit(done, left)

    def _finished(self, done, left):
        self._busy = False
        self.busyChanged.emit()
        self.kept.emit(done, left)

    def close(self):
        self._asked += 1
        self._apart.shutdown(wait=False)
