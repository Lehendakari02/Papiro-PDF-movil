"""Marking the document with the finger or the pen: the phone's side of it.

What is put on the PDF is made by the desktop program's own orders
(``app.core.commands``, ``app.core.drawing``, ``app.core.notes``): the same
standard annotations, with the same names, so what is marked on the phone looks
the same on the computer, in Adobe and in any other reader.

The screen speaks in fractions of the page (0 to 1 from the top left corner, as
it is shown); the orders speak in the page's points. Everything here turns one
into the other.

Every change is an order kept in a list, so it can be undone and done again
(Deshacer, Rehacer). Nothing is written to the file yet: that is M.4.
"""

import threading

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core.commands import HIGHLIGHT, MARKUP_KINDS, STRIKEOUT, UNDERLINE, CommandError, markup_for_selection
from app.core.drawing import INK, drawing_at, new_ink, page_drawings
from app.core.notes import Remove
from app.core.search import read_page_text
from app.core.selection import caret_at, is_on_text, selected_text, selection_rects, word_at

# The colours offered: the five of the desktop program's quick palette.
COLORS = ["#ffeb3b", "#81c784", "#64b5f6", "#f48fb1", "#ff8a65"]
# The pen: a colour for writing (red, blue, black, green, the marker yellow).
PEN_COLORS = ["#d32f2f", "#1565c0", "#212121", "#2e7d32", "#ffeb3b"]
WIDTHS = [1.0, 2.0, 4.0]  # fine, medium and thick, in points
KIND_NAMES = {HIGHLIGHT: "Resaltado", UNDERLINE: "Subrayado", STRIKEOUT: "Tachado"}
REACH = 8.0  # how far from a stroke a finger still touches it, in points


def to_color(text):
    """'#rrggbb' as the orders want it: three numbers from 0 to 1."""
    text = text.lstrip("#")
    return tuple(int(text[i:i + 2], 16) / 255 for i in (0, 2, 4))


class Annotations(QObject):
    """Selecting text, marking it, drawing, removing, undoing."""

    # A page looks different now: the screen draws it again.
    pageChanged = Signal(int)
    historyChanged = Signal()

    def __init__(self, document, lock=None):
        super().__init__()
        self.document = document
        self.lock = lock or threading.RLock()
        self._texts = {}
        self._done = []    # orders carried out, the last one last
        self._undone = []  # orders undone, ready to be done again

    # The page's text and coordinates.
    def _text(self, page):
        if page not in self._texts:
            with self.lock:
                self._texts[page] = read_page_text(self.document[page])
        return self._texts[page]

    def _point(self, page, fx, fy):
        r = self.document[page].rect
        return r.x0 + fx * r.width, r.y0 + fy * r.height

    def _fractions(self, page, rects):
        r = self.document[page].rect
        return [[(x0 - r.x0) / r.width, (y0 - r.y0) / r.height,
                 (x1 - r.x0) / r.width, (y1 - r.y0) / r.height] for x0, y0, x1, y1 in rects]

    # Selecting text.
    @Slot(int, float, float, result="QVariant")
    def wordAt(self, page, fx, fy):
        """The word under a finger: {"start", "stop"} (letters of the page), or
        None when there is no text there."""
        if not 0 <= page < self.document.page_count:
            return None
        text = self._text(page)
        x, y = self._point(page, fx, fy)
        if not is_on_text(text, x, y):
            return None
        caret = caret_at(text, x, y)
        if caret is None:
            return None
        start, stop = word_at(text, caret)
        if stop <= start:
            return None
        return {"start": start, "stop": stop}

    @Slot(int, float, float, result="QVariantList")
    def wordCentre(self, page, fx, fy):
        """The middle of the word nearest to a place, [fx, fy] (for the emulator
        test, which must press on a word wherever the page ends up)."""
        text = self._text(page)
        caret = caret_at(text, *self._point(page, fx, fy))
        if caret is None:
            return []
        start, stop = word_at(text, caret)
        rects = self._fractions(page, selection_rects(text, start, stop))
        if not rects:
            return []
        x0, y0, x1, y1 = rects[0]
        return [(x0 + x1) / 2, (y0 + y1) / 2]

    @Slot(int, float, float, result=int)
    def caretAt(self, page, fx, fy):
        """The letter nearest to a place of the page (-1: none)."""
        caret = caret_at(self._text(page), *self._point(page, fx, fy))
        return -1 if caret is None else caret

    @Slot(int, int, int, result="QVariantList")
    def selectionRects(self, page, start, stop):
        start, stop = min(start, stop), max(start, stop)
        return self._fractions(page, selection_rects(self._text(page), start, stop))

    @Slot(int, int, int, result=str)
    def selectedText(self, page, start, stop):
        return selected_text(self._text(page), min(start, stop), max(start, stop))

    @Slot(int, int, int)
    def copy(self, page, start, stop):
        QGuiApplication.clipboard().setText(self.selectedText(page, start, stop))
        print("Copiado", flush=True)

    # Marking and drawing.
    @Slot(str, int, int, int, str, result=bool)
    def markText(self, kind, page, start, stop, color):
        """Highlight, underline or strike out the letters from start to stop."""
        if kind not in MARKUP_KINDS:
            return False
        start, stop = min(start, stop), max(start, stop)
        order = markup_for_selection(kind, (page, start), (page, stop), self._text, to_color(color))
        if order is None:
            return False
        if not self._do(order):
            return False
        print(f"{KIND_NAMES[kind]} en la página {page + 1}: "
              f"«{self.selectedText(page, start, stop)[:40]}»", flush=True)
        return True

    @Slot(int, "QVariantList", str, int, "QVariantList", result=bool)
    def draw(self, page, points, color, width, pressures):
        """A stroke drawn on a page: points as [fx, fy] fractions; pressures (0 to
        1, one per point) only from a pen that feels them."""
        if not 0 <= page < self.document.page_count or len(points) < 2:
            return False
        stroke = [self._point(page, float(p[0]), float(p[1])) for p in points]
        felt = [float(p) for p in pressures] if len(pressures) == len(points) else []
        order = new_ink(page, [stroke], to_color(color), WIDTHS[max(0, min(width, 2))],
                        pressures=[felt] if felt else ())
        if not self._do(order):
            return False
        print(f"Dibujo en la página {page + 1}: {len(stroke)} puntos", flush=True)
        return True

    @Slot(int, float, float, result="QVariant")
    def markAt(self, page, fx, fy):
        """What is marked or drawn under a finger: {"kind", "name", "rects"}, or None."""
        if not 0 <= page < self.document.page_count:
            return None
        x, y = self._point(page, fx, fy)
        with self.lock:
            drawings = page_drawings(self.document, page)
        # A finger is wide: a mark on the text counts a little around it too.
        item = drawing_at(drawings, x, y, REACH) or next(
            (d for d in reversed(drawings) if d.kind in MARKUP_KINDS and any(
                x0 - REACH <= x <= x1 + REACH and y0 - REACH / 2 <= y <= y1 + REACH / 2
                for x0, y0, x1, y1 in d.rects)), None)
        if item is None or not item.removable:
            return None
        return {"kind": item.kind, "name": item.name,
                "rects": self._fractions(page, item.rects or (item.rect,))}

    @Slot(int, str, result=bool)
    def remove(self, page, name):
        """Take away what is marked or drawn (it can be undone)."""
        with self.lock:
            item = next((d for d in page_drawings(self.document, page) if d.name == name), None)
            if item is None:
                return False
            order = Remove(item.order())
            prepared = getattr(order, "prepared", None)
            order = prepared(self.document) if prepared else order
        if not self._do(order):
            return False
        print(f"Borrado en la página {page + 1}: {'dibujo' if item.kind == INK else 'marca'}", flush=True)
        return True

    @Slot(int, result=int)
    def count(self, page):
        """How many things are marked or drawn on a page (for the tests)."""
        with self.lock:
            return len(page_drawings(self.document, page))

    # Undo and redo.
    def _do(self, order):
        try:
            with self.lock:
                pages = order.apply(self.document)
        except CommandError as error:
            print(f"No se pudo: {error}", flush=True)
            return False
        self._done.append(order)
        self._undone.clear()
        self._changed(pages)
        return True

    def _changed(self, pages):
        self._texts.clear()  # a mark of text boxes changes no text, but drawings may cover
        for page in pages:
            self.pageChanged.emit(page)
        self.historyChanged.emit()

    @Property(bool, notify=historyChanged)
    def canUndo(self):
        return bool(self._done)

    @Property(bool, notify=historyChanged)
    def canRedo(self):
        return bool(self._undone)

    @Property(bool, notify=historyChanged)
    def changed(self):
        """Something is marked that is not in the file yet."""
        return bool(self._done)

    @Slot(result=bool)
    def undo(self):
        if not self._done:
            return False
        order = self._done.pop()
        with self.lock:
            pages = order.undo(self.document)
        self._undone.append(order)
        self._changed(pages)
        print("Deshacer", flush=True)
        return True

    @Slot(result=bool)
    def redo(self):
        if not self._undone:
            return False
        order = self._undone.pop()
        with self.lock:
            pages = order.apply(self.document)
        self._done.append(order)
        self._changed(pages)
        print("Rehacer", flush=True)
        return True

    @Property("QVariantList", constant=True)
    def colors(self):
        return COLORS

    @Property("QVariantList", constant=True)
    def penColors(self):
        return PEN_COLORS
