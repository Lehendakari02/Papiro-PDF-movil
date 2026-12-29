"""Comparar: what changed between the open PDF and another version of it.

The words of both are read and lined up by the desktop program
(``app.core.compare``). Here: the other file comes from Android's chooser, the
work goes apart from the screen, and each change is told with its place in
the open PDF, to see it there.
"""

import contextlib
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
from PySide6.QtCore import Property, QFileInfo, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import compare
from app.core.combine import CombineError, NeedsPassword, Source
from app.core.saving import SaveError, write_copy
from imagenes import bytes_of

MOST = 2000   # changes told: beyond, they are two different documents
LONGEST = 300  # letters of each text in the list


def _short(text):
    return text if len(text) <= LONGEST else text[:LONGEST].rsplit(" ", 1)[0] + " …"


class Comparing(QObject):
    busyChanged = Signal()
    changesChanged = Signal()
    ready = Signal("QVariantMap")  # {"added", "removed", "changed", "total", "same"}
    failed = Signal(str)           # "password", "wrong" (password), "scan", "scanOther", "file" or "other"
    _over = Signal(int, object, str)

    def __init__(self, reader, folder):
        super().__init__()
        self.reader = reader
        self.folder = Path(folder)
        self._busy = False
        self._asked = 0
        self._name = ""
        self._changes = []
        self._older = True
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="comparar")
        self._over.connect(self._finished)

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, notify=busyChanged)
    def name(self):
        """How the other file is called."""
        return self._name

    @Property("QVariantList", notify=changesChanged)
    def changes(self):
        """[{"kind", "old", "new", "before", "after", "page", "rects"}], in the
        order of the document; the page and the places (fractions) of the open PDF."""
        return self._changes

    @Slot(str, bool, str)
    def start(self, url, older, password):
        """``older``: the other file is the version of before. Without a
        ``url``, the same file again (with its password now)."""
        if self._busy:
            return
        self._asked += 1
        self._busy = True
        self._older = older
        if url:
            self._name = QFileInfo(url).fileName()
        self.busyChanged.emit()
        self._apart.submit(self._work, self._asked, url, older, password)

    def _work(self, asked, url, older, password):
        started = time.perf_counter()
        out, error = None, ""
        mine, other = self.folder / "este.pdf", self.folder / "otro.pdf"
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            if url:
                data = bytes_of(url)
                if not data:
                    raise CombineError("nothing in the file")
                other.write_bytes(data)
            with self.reader.lock:
                try:
                    this = Source(Path(write_copy(self.reader.document, mine, self.reader.password)).replace(mine), self.reader.password or None)
                finally:
                    self.reader._go_on()
            that = Source(other, password or None)
            found = compare.compare_files(that, this) if older else compare.compare_files(this, that)
            out = {"added": found.added, "removed": found.removed, "changed": found.changed, "total": len(found.changes),
                   "list": self._told(found.changes[:MOST], mine, older)}
        except NeedsPassword:  # (the open one has its own already)
            error = "wrong" if password else "password"
        except compare.NoText as problem:
            error = "scan" if problem.path == mine else "scanOther"
        except (CombineError, SaveError, OSError) as problem:
            print(f"No se pudo comparar: {problem}", flush=True)
            error = "file"
        except Exception as problem:  # said, never a dead screen
            print(f"No se pudo comparar: {problem!r}", flush=True)
            error = "other"
        finally:
            with contextlib.suppress(OSError):
                mine.unlink(missing_ok=True)
        if out:
            print(f"Comparado: {out['total']} cambios en {time.perf_counter() - started:.2f} s", flush=True)
        self._over.emit(asked, out, error)

    def _told(self, changes, path, older):
        told = []
        with contextlib.closing(pymupdf.open(path)) as doc:
            if doc.needs_pass:
                doc.authenticate(self.reader.password or "")
            for change in changes:
                page, spots = (change.new_page, change.new_spots) if older else (change.old_page, change.old_spots)
                page = max(0, min(page, doc.page_count - 1))
                rects = [(spot.page, rect) for spot in spots for rect in spot.rects]
                gap = not rects  # it is only in the other: where it was, a line between two words
                if gap:
                    rects = self._where_it_was(doc[page], page, change)
                shown = []
                for number, (x0, y0, x1, y1) in rects:
                    area = doc[number].rect
                    shown.append([number, (x0 - area.x0) / area.width, (y0 - area.y0) / area.height,
                                  (x1 - area.x0) / area.width, (y1 - area.y0) / area.height])
                told.append({"kind": change.kind, "old": _short(change.old_text), "new": _short(change.new_text),
                             "before": change.before, "after": change.after, "gap": gap,
                             "page": shown[0][0] if shown else page, "rects": shown})
        return told

    @staticmethod
    def _where_it_was(page, number, change):
        for words, end in ((change.before, True), (change.after, False)):
            pieces = words.split()
            for size in (4, 2):
                part = " ".join(pieces[-size:] if end else pieces[:size])
                hits = page.search_for(part) if len(part) > 5 else []
                if hits:
                    box = hits[-1] if end else hits[0]
                    x = box.x1 if end else box.x0
                    return [(number, (x - 1, box.y0, x + 2, box.y1))]
        return []

    def _finished(self, asked, out, error):
        if asked != self._asked:
            return
        self._busy = False
        self.busyChanged.emit()
        if out:
            self._changes = out.pop("list")
            self.changesChanged.emit()
            self.ready.emit(out)
        else:
            self.failed.emit(error)

    @Slot(int, result=str)
    def otherText(self, index):
        """What the other version says there."""
        one = self._changes[index]
        return one["old"] if self._older else one["new"]

    @Slot()
    def stop(self):
        """Nobody waits for it any more."""
        self._asked += 1
        self._busy = False
        self.busyChanged.emit()

    @Slot()
    def forget(self):
        self.stop()
        self._changes = []
        self.changesChanged.emit()
        self._apart.submit(self._clean)

    def _clean(self):
        with contextlib.suppress(OSError):
            shutil.rmtree(self.folder)

    def close(self):
        self._asked += 1
        self._apart.submit(self._clean)
        self._apart.shutdown(wait=False)
