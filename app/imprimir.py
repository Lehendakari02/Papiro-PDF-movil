"""Imprimir: the pages asked for, as they go on the paper, to Android's own
printing screen.

The printer, the paper, how many copies and the colour are chosen there, as in
any other app. What that screen does not know how to do is done here, in a PDF
apart: only some pages, with or without what was written on them, several on
each sheet, a booklet to fold or a poster to glue together (the sums are the desktop program's,
``app.core.printing``). The Java side (android/recetas/actividad) watches for
the note that says it is ready.
"""

import contextlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
from PySide6.QtCore import Property, QLocale, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core.printing import (BOOKLET, Layout, PageRangeError, Poster, Subset, choose_pages, parse_pages, plan_poster,
                               poster_lines, sheets)
from app.core.saving import write_copy

SETTING = "imprimir/opciones"
KEPT = ("notes", "perSheet", "frame", "across")
POSTER = -1  # «perSheet»: each page over several sheets
MARGIN = 14.0   # points that most printers leave white round the sheet
A4, LETTER = (595.28, 841.89), (612.0, 792.0)


def paper():
    """The sheet of the country: Android scales it to the one in the printer."""
    return LETTER if QLocale.system().territory() in (
        QLocale.Country.UnitedStates, QLocale.Country.Canada, QLocale.Country.Mexico) else A4


def imposed(source, pages, per_sheet, frame, told=lambda done, total: None):
    """Several pages on each side of the paper, in a new document."""
    out, layout, sides = pymupdf.open(), Layout(per_sheet=per_sheet), sheets(pages, per_sheet)
    short, long = paper()

    def size_of(number):
        rect = source[number].rect
        return rect.width, rect.height

    for done, side in enumerate(sides):
        first = next(page for page in (*side, *pages) if page is not None)
        width, height = (long, short) if layout.sideways(*size_of(first)) else (short, long)
        sheet = out.new_page(width=width, height=height)
        for number, (left, top, wide, high) in layout.boxes(side, size_of, width - 2 * MARGIN, height - 2 * MARGIN):
            box = pymupdf.Rect(left, top, left + wide, top + high) + (MARGIN, MARGIN, MARGIN, MARGIN)
            if source[number].get_contents():  # (a blank page has nothing to show)
                sheet.show_pdf_page(box, source, number)
            if frame:
                sheet.draw_rect(box, color=(0.6, 0.6, 0.6), width=0.5)
        told(done + 1, len(sides))
    return out


def poster(size, across):
    """How a page of ``size`` is shared out over ``across`` by ``across`` sheets."""
    short, long = paper()
    return plan_poster(*size, (short - 2 * MARGIN, long - 2 * MARGIN), (long - 2 * MARGIN, short - 2 * MARGIN),
                       Poster(columns=across, rows=across))


def spread(source, names, across, told=lambda: None):
    """Each page (``names``: their numbers in the document) over several sheets, with where to cut and to glue, in a new document."""
    out = pymupdf.open()
    short, long = paper()
    for number in range(source.page_count):
        rect = source[number].rect
        plan = poster((rect.width, rect.height), across)
        for sheet in plan.sheets:
            page = out.new_page(width=long if plan.landscape else short, height=short if plan.landscape else long)
            left = top = MARGIN + plan.edge
            piece = pymupdf.Rect(sheet.left, sheet.top, sheet.right, sheet.bottom)
            box = pymupdf.Rect(left, top, left + piece.width * plan.scale, top + piece.height * plan.scale)
            if source[number].get_contents():
                page.show_pdf_page(box, source, number, clip=piece + (rect.x0, rect.y0, rect.x0, rect.y0))
            for x0, y0, x1, y1 in poster_lines(plan, sheet):
                page.draw_line((x0 + MARGIN, y0 + MARGIN), (x1 + MARGIN, y1 + MARGIN), color=(0.4, 0.4, 0.4), width=0.5)
            # Which one it is: row and column, in the corner that is cut off.
            page.insert_text((left + 12, MARGIN + plan.edge - 6), f"{names[number] + 1}: {sheet.row + 1}-{sheet.column + 1}", fontsize=7, color=(0.4, 0.4, 0.4))
            told()
    return out


class Stopped(Exception):
    pass


class Printing(QObject):
    workChanged = Signal()
    ready = Signal()        # Android's screen is on its way
    failed = Signal(str)    # "pages", "none" (no page left) or "other"
    _in_screen = Signal(object)

    def __init__(self, reader, folder, note):
        super().__init__()
        self.reader = reader
        self.folder, self.note = Path(folder), Path(note)
        self._busy, self._asked = False, 0
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="imprimir")
        self._in_screen.connect(lambda work: work())

    @Property(bool, notify=workChanged)
    def busy(self):
        return self._busy

    def _set_busy(self, busy):
        self._busy = busy
        self.workChanged.emit()

    @Slot(result="QVariantMap")
    def options(self):
        with contextlib.suppress(ValueError, TypeError):
            return dict(json.loads(self.reader.settings.value(SETTING, "{}") or "{}"))
        return {}

    def _pages(self, wanted, count):
        text = wanted.get("pages", "")
        subset = Subset.from_setting(wanted.get("subset"))
        return choose_pages(parse_pages(text, count) if text.strip() else list(range(count)), subset)

    @Slot("QVariantMap", result=int)
    def sheetsFor(self, wanted):
        """How many sides of paper it takes; 0 if the pages are not understood."""
        try:
            pages = self._pages(wanted, self.reader.pageCount)
        except PageRangeError:
            return 0
        if wanted.get("perSheet") == POSTER:
            with self.reader.lock:
                rects = [self.reader.document[page].rect for page in pages]
            return sum(len(poster((r.width, r.height), int(wanted["across"])).sheets) for r in rects)
        return len(sheets(pages, self._per_sheet(wanted)))

    @staticmethod
    def _per_sheet(wanted):
        many = wanted.get("perSheet", 1)
        return BOOKLET if many == 0 else int(many)  # 0: the booklet

    @Slot("QVariantMap")
    def make(self, wanted):
        """``wanted``: {"pages": "" (all) or "1-3, 7", "subset", "notes", "frame": bool, "perSheet": 0 (booklet), 1, 2, 4… or -1 (a poster,
        of "across" by "across" sheets)}."""
        if self._busy:
            return
        wanted = dict(wanted)
        try:
            pages = self._pages(wanted, self.reader.pageCount)
        except PageRangeError:
            self.failed.emit("pages")
            return
        if not pages:
            self.failed.emit("none")
            return
        self.reader.settings.setValue(SETTING, json.dumps({key: wanted[key] for key in KEPT}))
        self._asked += 1
        self._set_busy(True)
        self._apart.submit(self._make, self._asked, wanted, pages, self.reader.name or "documento")

    @Slot()
    def stop(self):
        self._asked += 1
        self._set_busy(False)

    def _told(self, asked):
        if asked != self._asked:
            raise Stopped
        time.sleep(0)  # the screen goes first

    def _make(self, asked, wanted, pages, name):
        started, error = time.perf_counter(), ""
        base = self.folder / "base.pdf"
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            for old in self.folder.iterdir():  # only the last one is kept
                old.unlink(missing_ok=True)
            with self.reader.lock:
                try:
                    Path(write_copy(self.reader.document, base, self.reader.password)).replace(base)
                finally:
                    self.reader._go_on()
            self._told(asked)
            with pymupdf.open(base) as source:
                if source.needs_pass:
                    source.authenticate(self.reader.password or "")
                count = self._put(source, pages, wanted, name, asked)
        except Stopped:
            print("Imprimir: parado", flush=True)
            return
        except Exception as problem:  # said, never a dead screen
            print(f"No se pudo imprimir: {problem!r}", flush=True)
            error = "other"
        finally:
            with contextlib.suppress(OSError):
                base.unlink(missing_ok=True)
        if not error:
            print(f"Imprimir: {count} caras, {len(pages)} páginas en {time.perf_counter() - started:.2f} s", flush=True)

        def over():
            if asked != self._asked:
                return
            self._set_busy(False)
            if error:
                self.failed.emit(error)
            else:
                self.ready.emit()
        self._in_screen.emit(over)

    def _put(self, source, pages, wanted, name, asked):
        """The PDF for the printer, and the note that sends it. How many sides."""
        per_sheet = self._per_sheet(wanted)
        source.select(pages)  # only they are worked on
        if not wanted["notes"]:
            for page in source:
                for annotation in list(page.annots()):
                    page.delete_annot(annotation)
        # What was written and filled in becomes part of the page: Android's
        # printing screen does not draw all of it.
        source.bake(annots=True, widgets=True)
        self._told(asked)
        final = self.folder / f"{name}.pdf"
        if per_sheet == 1:
            count = source.page_count
            source.save(final, garbage=1, encryption=pymupdf.PDF_ENCRYPT_NONE)
        else:
            for page in source:
                page.remove_rotation()  # one kept on its side is drawn as it is read
            with (spread(source, pages, int(wanted["across"]), lambda: self._told(asked)) if per_sheet == POSTER else
                  imposed(source, list(range(source.page_count)), per_sheet, bool(wanted["frame"]),
                          lambda done, total: self._told(asked))) as out:
                count = out.page_count
                out.save(final, garbage=1, deflate=True)
        self._told(asked)
        partial = self.note.with_name(self.note.name + ".parcial")
        trouble = str(wanted.get("trouble", "")).replace("\n", " ")  # what Java says if the phone cannot print
        partial.write_text(f"{final}\n{count}\n{trouble}\n", encoding="utf-8")
        partial.replace(self.note)  # whole or not at all: the Java side reads it at once
        return count
