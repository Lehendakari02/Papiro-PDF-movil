"""The pages of the document: turned, moved, copied, put, taken away, cut…

With the desktop program's own orders (``app.core.page_orders`` and its
neighbours), so notes, links, the outline, form fields and page numbers go
with their pages, and Deshacer puts back exactly what there was.

Everything is done apart: a scan of hundreds of pages takes a while and the
screen must go on. The answer comes with ``done`` or ``failed``.
"""

import contextlib
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from anotar import to_color
from app.core import blank_pages, combine, page_marks, page_orders
from app.core.commands import CommandError, new_name
from app.core.crop import CropPages, crop_boxes
from app.core.margins import AddMargin, cm
from app.core.page_size import resize_pages
from app.core.properties import PAPER
from app.core.saving import SaveError, write_copy
from app.core.sheets import new_document, new_sheet
from app.core.split_pages import SplitPages, two_on_it


class PageWork(QObject):
    # What was done, and the first page and how many there are to look at now.
    done = Signal(str, int, int)
    failed = Signal(str)       # why: "password", "unreadable", "all", "nothing" or "other"
    made = Signal("QVariantList")  # new PDF files: their paths
    busyChanged = Signal()
    _over = Signal(object, object, str, int, int, str)
    _written = Signal(list, str)

    def __init__(self, reader, folder, scratch):
        super().__init__()
        self.reader = reader
        self.marks = reader.marks
        self.folder = Path(folder)    # where the new PDF go
        self.scratch = Path(scratch)  # for what is chosen, while it is read
        self._busy = False
        self._locked = None  # what was being put when its password was missing
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="paginas")
        self._over.connect(self._finished)
        self._written.connect(self._files_made)

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    def _set_busy(self, busy):
        self._busy = busy
        self.busyChanged.emit()

    # ---- Changing the document. ----
    def _send(self, make, what, first=-1, count=0):
        """``make`` gives the order, from the document as it is (apart)."""
        if self._busy:
            return False
        self._set_busy(True)
        self._apart.submit(self._carry_out, make, what, first, count)
        return True

    def _carry_out(self, make, what, first, count):
        started = time.perf_counter()
        order = pages = None
        error = ""
        try:
            with self.marks.lock:
                document = self.marks.document
                order = make(document)
                if order is None:
                    error = "nothing"
                else:
                    if hasattr(order, "prepared"):
                        order = order.prepared(document)
                    order, pages = self.marks.carry_out(order)
        except page_orders.SourceNeedsPassword:
            error = "password"
        except CommandError as failure:
            print(f"No se pudo: {failure}", flush=True)
            error = "unreadable" if "cannot be read" in str(failure) else "all" if "without pages" in str(failure) else "other"
        except Exception as failure:  # a damaged page: said, never a dead screen
            print(f"No se pudo: {failure!r}", flush=True)
            error = "other"
        if not error:
            print(f"Páginas: {what} en {time.perf_counter() - started:.2f} s", flush=True)
            if first < 0:
                first, count = (pages[0], 0) if pages else (0, 0)
            put = getattr(order, "put", order)  # (when they take the place of others)
            if hasattr(put, "sizes") and what in ("puestas", "cambiadas"):
                count = len(put.sizes)
        self._over.emit(order, pages, what, first, count, error)

    def _finished(self, order, pages, what, first, count, error):
        self._set_busy(False)
        if error:
            self.failed.emit(error)
            return
        self.marks.carried_out(order, pages)
        self.done.emit(what, first, count)

    @Slot("QVariantList", int, result=bool)
    def turn(self, pages, by):
        return self._send(lambda doc: page_orders.rotate_pages(pages, by), "giradas", int(min(pages)), len(pages))

    @Slot("QVariantList", int, result=bool)
    def move(self, pages, to):
        """Together, before the page that is at ``to`` (the number of pages: at the end)."""
        pages = sorted(int(p) for p in pages)
        count = self.marks.document.page_count
        if page_orders.moved_order(count, pages, to) == list(range(count)):
            return False  # they are there
        order = page_orders.move_pages(pages, to)
        return self._send(lambda doc: order, "movidas", order.first_after(count), len(pages))

    @Slot("QVariantList", result=bool)
    def copy(self, pages):
        order = page_orders.duplicate_pages([int(p) for p in pages])
        return self._send(lambda doc: order, "duplicadas", order.at, len(pages))

    @Slot("QVariantList", result=bool)
    def remove(self, pages):
        return self._send(lambda doc: page_orders.delete_pages([int(p) for p in pages]), "borradas", int(min(pages)), 0)

    @Slot(int, str, result=bool)
    def addSheet(self, at, kind):
        """An empty sheet, as big as the page before it."""
        def make(doc):
            rect = doc[max(0, at - 1)].rect
            return new_sheet(at, kind, (rect.width, rect.height))
        return self._send(make, "hoja", at, 1)

    @Slot(int, "QVariantList", bool, result=bool)
    def addFiles(self, at, urls, pictures):
        """The pages of other PDF, or pictures (each one, a page)."""
        return self._add(at, [str(url) for url in urls], pictures, None, None)

    @Slot(int, int, str, result=bool)
    def swapFor(self, first, last, url):
        """Pages ``first`` to ``last``, changed for those of another PDF."""
        return self._add(first, [url], False, last, None)

    @Slot(str, result=bool)
    def addLocked(self, password):
        """The PDF that asked for its password, with it."""
        return self._locked is not None and self._add(*self._locked, password)

    def _add(self, at, urls, pictures, last, password):
        if not self._busy:
            self._locked = (at, urls, pictures, last)

        def make(doc):
            import imagenes
            self.scratch.mkdir(parents=True, exist_ok=True)
            files = []
            try:
                for number, url in enumerate(urls):
                    data = imagenes.bytes_of(url)
                    if data and pictures:
                        data = imagenes.ready(data) or self.reader._photo_by_android(data)
                    if not data:
                        raise CommandError(f"{url} cannot be read")
                    kind = "pdf" if not pictures else "jpg" if data.startswith(b"\xff\xd8") else "png"
                    files.append(self.scratch / f"poner-{number}.{kind}")
                    files[-1].write_bytes(data)
                sources = [(file, password) for file in files]
                if last is not None:
                    return page_orders.replace_pages(at, last, sources)
                return page_orders.insert_pages(at, sources)
            finally:
                for file in files:
                    file.unlink(missing_ok=True)
        return self._send(make, "puestas" if last is None else "cambiadas", at, len(urls))

    @Slot(int, str, int, result=bool)
    def addScan(self, at, path, count):
        """The sheets just scanned (app/escanear.py), before page ``at``; with
        them in, what was being scanned goes."""
        def make(doc):
            return page_orders.insert_pages(at, [Path(path)])
        return self._send(make, "puestas", at, count)

    @Slot(bool, result=bool)
    def interleave(self, backs_reversed):
        """Scanned in two goes, all the fronts and then all the backs: each
        back, behind its front."""
        def make(doc):
            if doc.page_count < 3:
                return None  # a front and its back: they are in order
            return page_orders.reorder_pages(page_orders.interleaved(doc.page_count, backs_reversed))
        return self._send(make, "intercaladas")

    @Slot(result=bool)
    def reverse(self):
        return self._send(lambda doc: page_orders.reorder_pages(page_orders.reversed_order(doc.page_count))
                          if doc.page_count > 1 else None, "invertidas", 0, 0)

    @Slot(result=bool)
    def removeBlank(self):
        def make(doc):
            blank = blank_pages.blank_pages(doc)
            return page_orders.delete_pages(blank) if blank and len(blank) < doc.page_count else None
        return self._send(make, "blancas")

    @Slot("QVariantList", result=bool)
    def splitInTwo(self, pages):
        """The scans of an open book: each half, a page. Of those chosen, the
        ones wide enough to be two (or all of them, if none is)."""
        def make(doc):
            wide = [p for p in pages if two_on_it(doc[p].rect.width, doc[p].rect.height)]
            return SplitPages(tuple(int(p) for p in wide or pages))
        return self._send(make, "partidas", int(min(pages)), 0)

    @Slot("QVariantList", bool, result=bool)
    def crop(self, pages, whole):
        """The white edges, out of sight; ``whole``: seen again."""
        def make(doc):
            crops = crop_boxes(doc, [int(p) for p in pages], ("whole",) if whole else ("auto",))
            return CropPages(tuple(crops)) if crops else None
        return self._send(make, "enteras" if whole else "recortadas", int(min(pages)), len(pages))

    @Slot("QVariantList", float, float, float, result=bool)
    def addMargin(self, pages, left, right, bottom):
        """Blank room to write notes in, in centimetres."""
        order = AddMargin(tuple(int(p) for p in pages), cm(left), cm(right), cm(bottom), new_name())
        return self._send(lambda doc: order, "margen", int(min(pages)), len(pages))

    @Slot("QVariantMap", result=bool)
    def dress(self, how):
        """Page numbers and a watermark on every page, instead of the ones
        there were: {"place", "style", "from" (the first page with a number),
        "text", "color", "strength", "diagonal"}, and what is written at the
        top ("header") and at the bottom ("footer"). With nothing, they go."""
        style, text = str(how.get("style") or ""), str(how.get("text") or "").strip()
        lines = []
        for side, key in (("top", "header"), ("bottom", "footer")):
            words = str(how.get(key) or "").strip()
            # In the middle, unless the number is there: then, at the left.
            taken = style and how["place"] == f"{side}-center"
            lines.append((f"{side}-left" if taken else f"{side}-center", words))
        lines = [line for line in lines if line[1]]

        def make(doc):
            count = doc.page_count
            if not style and not text and not lines:
                return page_marks.remove_all(count) if page_marks.has_marks(doc) else None
            mark = page_marks.Watermark(text, to_color(how["color"]), float(how["strength"]),
                                        bool(how["diagonal"])) if text else None
            return page_marks.PageMarks(
                texts=page_marks.place_texts([*lines, *([(how["place"], style)] if style else [])]), watermark=mark,
                last=count - 1, count=count)
        return self._send(make, "numeradas" if style else "marcadas" if text else "textos" if lines else "limpias", 0, 0)

    @Slot(result=bool)
    def dressed(self):
        with self.marks.lock:
            return page_marks.has_marks(self.marks.document)

    @Slot("QVariantList", float, float, float, float, result=bool)
    def cropTo(self, pages, left, top, right, bottom):
        """Cut by hand: what is left out on each side, in parts of the page
        (0 to 1) as it is seen. The same on every page chosen."""
        def make(doc):
            crops = []
            for page in sorted(int(p) for p in pages):
                rect = doc[page].rect
                crops += crop_boxes(doc, [page], ("room", left * rect.width, top * rect.height,
                                                  right * rect.width, bottom * rect.height))
            return CropPages(tuple(crops)) if crops else None
        return self._send(make, "recortadas", int(min(pages)), len(pages))

    @Slot("QVariantList", str, result=bool)
    def resize(self, pages, paper):
        """To one paper size («A4»…, or "first": as the first of them), what is
        on them too. Those lying down stay lying down."""
        pages = sorted(int(p) for p in pages)

        def make(doc):
            rect = doc[pages[0]].rect
            order = resize_pages(pages, PAPER.get(paper) or (rect.width, rect.height)).prepared(doc)
            return order if order.befores else None
        return self._send(make, "tamano", pages[0], len(pages))

    # ---- New files. ----
    @Slot(str, str, result=str)
    def createBlank(self, kind, name):
        """A new PDF with one empty sheet (A4), to write on it: its path."""
        from documentos import _free_name
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            target = _free_name(self.folder, combine.safe_name(name) + ".pdf")
            new_document(target, kind)
        except (OSError, CommandError, RuntimeError) as failure:
            print(f"No se pudo: {failure!r}", flush=True)
            return ""
        print(f"PDF en blanco: {target.name}", flush=True)
        return str(target)

    # ---- New files with some of the pages. ----
    def _make_files(self, parts, names):
        if self._busy:
            return False
        self._set_busy(True)
        self._apart.submit(self._write_files, parts, names)
        return True

    def _write_files(self, parts, names):
        paths, error, whole = [], "", None
        started = time.perf_counter()
        password = self.reader.password
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            self.scratch.mkdir(parents=True, exist_ok=True)
            with self.marks.lock:  # as it is now, saved or not
                try:
                    whole = write_copy(self.marks.document, self.scratch / "partir.pdf", password)
                finally:
                    self.reader._go_on()
            source = combine.Source(whole, password)
            paths = combine.split(source, parts, self.folder, names, password=password)
            print(f"PDF nuevos: {len(paths)} en {time.perf_counter() - started:.2f} s", flush=True)
        except (combine.CombineError, SaveError, OSError) as failure:
            print(f"No se pudo: {failure}", flush=True)
            error = "other"
        finally:
            if whole is not None:
                with contextlib.suppress(OSError):
                    Path(whole).unlink()
        self._written.emit([str(p) for p in paths], error)

    def _files_made(self, paths, error):
        self._set_busy(False)
        if error:
            self.failed.emit(error)
        else:
            self.made.emit(paths)

    @Slot("QVariantList", str, result=bool)
    def extract(self, pages, label):
        """A new PDF with those pages, called as this one and ``label``."""
        return self._make_files([sorted(int(p) for p in pages)], [f"{self.reader.name} - {combine.safe_name(label)}.pdf"])

    @Slot(int, result=bool)
    def divide(self, size):
        """Several PDF of ``size`` pages."""
        parts = combine.every(self.marks.document.page_count, size)
        return len(parts) > 1 and self._make_files(parts, combine.part_names(self.reader.name, len(parts)))
