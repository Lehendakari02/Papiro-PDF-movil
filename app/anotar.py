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

import sys
import threading
from dataclasses import replace

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core.annotation_list import color_key, colors_of, document_entries, same_color
from app.core.bookmarks import AddBookmark, changes_outline
from app.core.commands import (HIGHLIGHT, MARKUP_KINDS, SQUIGGLY, STRIKEOUT, UNDERLINE, CommandError,
                                markup_for_selection, new_name)
from app.core.journal import net
from app.core.margins import size_change
from app.core.drawing import INK, drawing_at, new_ink, page_drawings
from app.core.notes import NOTE, NOTE_SIZE, TEXT_BOX, AddNote, Remove, Replace, new_note, page_notes
from app.core.outline import read_outline
from app.core.places import heading_near
from app.core.search import read_page_text
from app.core.selection import caret_at, is_on_text, selected_text, selection_rects, word_at

# The colours offered: the five of the desktop program's quick palette.
COLORS = ["#ffeb3b", "#81c784", "#64b5f6", "#f48fb1", "#ff8a65"]
# The pen: a colour for writing (red, blue, black, green, the marker yellow).
PEN_COLORS = ["#d32f2f", "#1565c0", "#212121", "#2e7d32", "#ffeb3b"]
WIDTHS = [1.0, 2.0, 4.0, 8.0]  # fine, medium, thick and very thick, in points
KIND_NAMES = {HIGHLIGHT: "Resaltado", UNDERLINE: "Subrayado", STRIKEOUT: "Tachado", SQUIGGLY: "Ondulado"}

REACH = 8.0  # how far from a stroke a finger still touches it, in points


def new_places(order, undone, before, after):
    """Where each page is after a change of the pages themselves: a list with
    the new number of each one (-1: it is not there any more), or None if the
    change is of another kind. ``before`` and ``after``: how many there were
    and there are."""
    if hasattr(order, "layout"):
        mapping, _sizes = order.layout([(1.0, 1.0)] * before, undone)
        return [-1 if place is None else place for place in mapping]
    if hasattr(order, "page_change"):
        at, by = order.page_change(undone)
        return [p if p < at else -1 if by < 0 and p < at - by else p + by for p in range(before)]
    return list(range(before)) if before != after or size_change(order, undone) else None


def to_color(text):
    """'#rrggbb' as the orders want it: three numbers from 0 to 1."""
    text = text.lstrip("#")
    return tuple(int(text[i:i + 2], 16) / 255 for i in (0, 2, 4))


class Annotations(QObject):
    """Selecting text, marking it, drawing, removing, undoing."""

    # A page looks different now: the screen draws it again.
    pageChanged = Signal(int)
    historyChanged = Signal()
    # The pages are others, elsewhere or of another size: where each one is now.
    pagesChanged = Signal("QVariantList")
    bookmarksChanged = Signal()
    notKept = Signal()  # a change could not be written down: no room left, most likely

    def __init__(self, document, lock=None, journal=None):
        super().__init__()
        self.document = document
        self._count = document.page_count
        self.lock = lock or threading.RLock()
        # The recovery journal of the document (app.core.journal): every change
        # is written down the moment it is made, so closing the app by force,
        # or Android closing it, loses nothing. None: not kept (tests).
        self.journal = journal
        self.hidden = False  # «Ocultar anotaciones»: nothing of them to touch
        self._texts = {}
        self._done = []    # orders carried out, the last one last
        self._undone = []  # orders undone, ready to be done again
        self._unsaved = []  # (order, undone) since the file was last saved
        self.lost = 0      # changes that could not be put back
        self.recovered = self._recover()
        self._count = document.page_count

    def _recover(self):
        """Puts back what the journal has for this document: changes never
        saved (the app was closed by force) or left when another PDF was
        opened. Returns how many."""
        if self.journal is None:
            return 0
        draft = self.journal.draft()
        entries = net(self.journal.entries() + ([(draft, False)] if draft is not None else []))
        applied = []
        failed = 0
        for order, undone in entries:
            try:
                with self.lock:
                    if order is draft and hasattr(order, "prepared"):
                        order = order.prepared(self.document)  # being written still: not worked out
                    (order.undo if undone else order.apply)(self.document)
            except Exception as error:  # the file changed meanwhile: that one cannot go back, and the PDF opens all the same
                print(f"No se pudo recuperar un cambio: {error}", flush=True)
                failed += 1
                continue
            applied.append((order, undone))
            if not undone:
                self._done.append(order)
        if failed:  # never thrown away: all of them stay aside, as with "No guardar"
            self.lost = failed
            self.journal.discard()
        self.journal.restart(applied)
        self._unsaved = list(applied)
        if applied:
            print(f"Recuperados {len(applied)} cambios sin guardar", flush=True)
        return len(applied)

    def _record(self, order, undone=False):
        self._unsaved.append((order, undone))
        if self.journal is not None and not self.journal.record(order, undone):
            print("No se pudo apuntar el cambio en el diario", flush=True)
            self.notKept.emit()

    def saved(self, count):
        """The first ``count`` changes not saved are in the file now."""
        self._unsaved = self._unsaved[count:]
        if self.journal is not None:
            self.journal.saved(count)
        self.historyChanged.emit()

    def bring_back(self, entries):
        """Puts back changes set aside with "No guardar", as new changes (they
        can be undone and are not saved until Guardar). Returns how many."""
        brought, pages = 0, set()
        for order, undone in entries:
            try:
                with self.lock:
                    pages.update((order.undo if undone else order.apply)(self.document))
            except Exception as error:  # the file changed since: that one cannot go back
                print(f"No se pudo recuperar un cambio: {error}", flush=True)
                continue
            if not undone:
                self._done.append(order)
            self._record(order, undone)
            brought += 1
        self._undone.clear()
        self._changed(sorted(pages), several=True)
        return brought

    @property
    def text_changed(self):
        """The text of the pages, or where each one is, is not as in the file."""
        return any(getattr(order, "text_change", False) or hasattr(order, "layout") or hasattr(order, "page_change")
                   for order, _undone in self._unsaved)

    @property
    def unsaved_count(self):
        return len(self._unsaved)

    # The page's text and coordinates.
    def _text(self, page):
        text = self._texts.get(page)
        if text is None:
            with self.lock:
                text = self._texts[page] = read_page_text(self.document[page])
        return text  # (not looked up again: a change in the other thread may have cleared them)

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

    # A selection goes from (first page, caret) to (last page, caret): it may
    # cross pages, as when a sentence goes on on the next one.
    def _span(self, p0, c0, p1, c1):
        if (p1, c1) < (p0, c0):
            p0, c0, p1, c1 = p1, c1, p0, c0
        return (p0, c0), (p1, c1)

    @Slot(int, int, int, int, int, result="QVariantList")
    def selectionRects(self, page, p0, c0, p1, c1):
        """The selection's rectangles on one page (fractions)."""
        (p0, c0), (p1, c1) = self._span(p0, c0, p1, c1)
        if not p0 <= page <= p1:
            return []
        text = self._text(page)
        first = c0 if page == p0 else 0
        last = c1 if page == p1 else len(text)
        return self._fractions(page, selection_rects(text, first, last))

    @Slot(int, int, int, int, result=str)
    def selectedText(self, p0, c0, p1, c1):
        (p0, c0), (p1, c1) = self._span(p0, c0, p1, c1)
        parts = []
        for page in range(p0, p1 + 1):
            text = self._text(page)
            first = c0 if page == p0 else 0
            last = c1 if page == p1 else len(text)
            parts.append(selected_text(text, first, last))
        return " ".join(part for part in parts if part)

    @Slot(int, int, int, int)
    def copy(self, p0, c0, p1, c1):
        QGuiApplication.clipboard().setText(self.selectedText(p0, c0, p1, c1))
        print("Copiado", flush=True)

    # Marking and drawing.
    @Slot(str, int, int, int, int, str, result=bool)
    def markText(self, kind, p0, c0, p1, c1, color):
        """Highlight, underline or strike out the text from one place to another."""
        if kind not in MARKUP_KINDS:
            return False
        start, stop = self._span(p0, c0, p1, c1)
        order = markup_for_selection(kind, start, stop, self._text, to_color(color))
        if order is None:
            return False
        if not self._do(order):
            return False
        pages = f"{start[0] + 1}" if start[0] == stop[0] else f"{start[0] + 1} a {stop[0] + 1}"
        print(f"{KIND_NAMES[kind]} en la página {pages}: "
              f"«{self.selectedText(p0, c0, p1, c1)[:40]}»", flush=True)
        return True

    # Notes: a small icon on the page that holds a text.
    @Slot(int, float, float, str, result=bool)
    def addNote(self, page, fx, fy, text):
        """A note whose icon is centred on a place of the page."""
        if not text.strip() or not 0 <= page < self.document.page_count:
            return False
        if not self._do(self._new_note(page, fx, fy, text)):
            return False
        print(f"Nota en la página {page + 1}: «{text.strip()[:40]}»", flush=True)
        return True

    def _new_note(self, page, fx, fy, text):
        with self.lock:
            r = self.document[page].rect
        x, y = self._point(page, fx, fy)
        x = min(max(r.x0, x - NOTE_SIZE / 2), r.x1 - NOTE_SIZE)
        y = min(max(r.y0, y - NOTE_SIZE / 2), r.y1 - NOTE_SIZE)
        return new_note(page, (x, y), text.strip())

    @Slot(int, float, float, str, str)
    def noteDraft(self, page, fx, fy, name, text):
        """What a note being written says so far, written apart every few
        seconds: if the app is closed by force, it comes back. ``name`` is the
        note being changed ("" for a new one, at ``fx``, ``fy``); an empty text
        means nothing is being written any more."""
        if self.journal is None:
            return
        order = None
        if text.strip() and 0 <= page < self.document.page_count:
            if name:
                note = self._note(page, name)
                if note is not None and text.strip() != note.text.strip():
                    order = Replace(note.order(), AddNote(page, (note.rect[0], note.rect[1]), text.strip(),
                                                          note.color, note.name))
            else:
                order = self._new_note(page, fx, fy, text)
        self.journal.write_draft(order)

    @Slot(int, str, str, result=bool)
    def editNote(self, page, name, text):
        """Change what a note says (an empty text removes it)."""
        note = self._note(page, name)
        if note is None or note.kind != NOTE or not note.ours:
            return False
        if not text.strip():
            return self.remove(page, name)
        if text.strip() == note.text.strip():
            return True
        changed = AddNote(page, (note.rect[0], note.rect[1]), text.strip(), note.color, note.name)
        if not self._do(Replace(note.order(), changed)):
            return False
        print(f"Nota cambiada en la página {page + 1}: «{text.strip()[:40]}»", flush=True)
        return True

    def _note(self, page, name):
        with self.lock:
            return next((n for n in page_notes(self.document, page) if n.name == name), None)

    @Slot(int, "QVariantList", str, int, "QVariantList", float, result=bool)
    def draw(self, page, points, color, width, pressures, opacity=1.0):
        """A stroke drawn on a page: points as [fx, fy] fractions; pressures (0 to
        1, one per point) only from a pen that feels them."""
        if not 0 <= page < self.document.page_count or len(points) < 2:
            return False
        stroke = [self._point(page, float(p[0]), float(p[1])) for p in points]
        felt = [float(p) for p in pressures] if len(pressures) == len(points) else []
        order = new_ink(page, [stroke], to_color(color), WIDTHS[max(0, min(width, len(WIDTHS) - 1))], opacity,
                        pressures=[felt] if felt else ())
        if not self._do(order):
            return False
        print(f"Dibujo en la página {page + 1}: {len(stroke)} puntos", flush=True)
        return True

    @Slot(int, float, float, result="QVariant")
    def markAt(self, page, fx, fy):
        """What is marked or drawn under a finger: {"kind", "name", "rects"}, or None."""
        if self.hidden or not 0 <= page < self.document.page_count:
            return None
        x, y = self._point(page, fx, fy)
        with self.lock:
            notes = page_notes(self.document, page)
            drawings = page_drawings(self.document, page)
        # Notes first: they sit on top. A finger reaches a little around the icon.
        note = next((n for n in reversed(notes) if n.removable and
                     n.rect[0] - REACH <= x <= n.rect[2] + REACH and
                     n.rect[1] - REACH <= y <= n.rect[3] + REACH), None)
        if note is not None:
            return {"kind": note.kind, "name": note.name, "text": note.text,
                    # One of another program, or answered: a conversation (comentarios.py).
                    "editable": note.kind == NOTE and note.ours and not note.thread, "talks": bool(note.thread),
                    "rects": self._fractions(page, (note.rect,))}
        # A finger is wide: a mark on the text counts a little around it too.
        item = drawing_at(drawings, x, y, REACH) or next(
            (d for d in reversed(drawings) if d.kind in MARKUP_KINDS and any(
                x0 - REACH <= x <= x1 + REACH and y0 - REACH / 2 <= y <= y1 + REACH / 2
                for x0, y0, x1, y1 in d.rects)), None)
        if item is None or not item.removable:
            return None
        return {"kind": item.kind, "name": item.name, "text": "", "editable": False, "talks": False,
                "rects": self._fractions(page, item.rects or (item.rect,))}

    @Slot(int, str, result=bool)
    def remove(self, page, name):
        """Take away what is marked or drawn (it can be undone)."""
        with self.lock:
            item = next((d for d in (*page_notes(self.document, page), *page_drawings(self.document, page))
                         if d.name == name), None)
            if item is None:
                return False
            order = Remove(item.order())
            prepared = getattr(order, "prepared", None)
            order = prepared(self.document) if prepared else order
        if not self._do(order):
            return False
        what = "dibujo" if item.kind == INK else "nota" if item.kind in (NOTE, TEXT_BOX) else "marca"
        print(f"Borrado en la página {page + 1}: {what}", flush=True)
        return True

    # Bookmarks (Mis marcadores): standard ones, in the outline of the PDF.
    @Slot(result="QVariantList")
    def bookmarks(self):
        """[{"name", "title", "page", "top" (0 to 1)}], in the document's order."""
        with self.lock:
            found = []
            for e in read_outline(self.document):
                if e.bookmark and e.page >= 0:
                    height = self.document[e.page].rect.height
                    found.append({"name": e.bookmark, "title": e.title, "page": e.page,
                                  "top": max(0.0, min(1.0, (e.top or 0.0) / height))})
        return found

    @Slot(int, float, str, result=str)
    def addBookmark(self, page, top, fallback):
        """A bookmark at a height of a page, called as the heading that is
        there ("Artículo 14. …"), else ``fallback``. Returns its title, or ""."""
        if not 0 <= page < self.document.page_count:
            return ""
        with self.lock:
            height = self.document[page].rect.height
        at = max(0.0, top) * height
        title = heading_near(self._text(page), at, at + height * 0.45) or fallback
        if not self._do(AddBookmark(page, at, title, new_name())):
            return ""
        print(f"Marcador en la página {page + 1}: «{title}»", flush=True)
        return title

    def _bookmark(self, name):
        with self.lock:
            e = next((e for e in read_outline(self.document) if e.bookmark == name), None)
        return AddBookmark(e.page, e.top or 0.0, e.title, name) if e is not None else None

    @Slot(str, str, result=bool)
    def renameBookmark(self, name, title):
        old = self._bookmark(name)
        title = " ".join(title.split())
        if old is None or not title:
            return False
        return title == old.title or self._do(Replace(old, replace(old, title=title)))

    @Slot(str, result=bool)
    def removeBookmark(self, name):
        old = self._bookmark(name)
        if old is None or not self._do(Remove(old)):
            return False
        print("Marcador quitado", flush=True)
        return True

    # Everything marked, drawn or written, to see it together.
    @Slot(result="QVariantMap")
    def entries(self):
        """{"items": [{"page", "kind", "name", "text", "color", "top"}] in
        reading order, "colors": the colours used}."""
        with self.lock:
            found = document_entries(self.document, 160)
            colors = [color_key(c) for c in colors_of(found)]
            items = []
            for e in found:
                r = self.document[e.page].rect
                near = next((color_key(c) for c in colors_of(found) if same_color(c, e.color)), "")
                items.append({"page": e.page, "kind": e.kind, "name": e.name, "text": e.text, "color": near,
                              "top": max(0.0, (e.rect[1] - r.y0) / r.height)})
        print(f"Anotaciones: {len(items)}", flush=True)
        return {"items": items, "colors": colors}

    @Slot(int, result="QVariantList")
    def highlights(self, page):
        """What is highlighted on a page, to cover it in "Modo repaso":
        [{"name", "rects"}]."""
        with self.lock:
            return [{"name": d.name, "rects": self._fractions(page, d.rects)}
                    for d in page_drawings(self.document, page) if d.kind == HIGHLIGHT]

    @Slot(int, result=int)
    def count(self, page):
        """How many things are marked or drawn on a page (for the tests)."""
        with self.lock:
            return len(page_drawings(self.document, page)) + len(page_notes(self.document, page))

    # Undo and redo.
    def _do(self, order):
        try:
            order, pages = self.carry_out(order)
        except CommandError as error:
            print(f"No se pudo: {error}", flush=True)
            return False
        except Exception as error:  # a page made in a way nobody thought of: written down, and the screen goes on
            sys.excepthook(type(error), error, error.__traceback__)
            return False
        self.carried_out(order, pages)
        return True

    def carry_out(self, order):
        """Makes the change, from any thread: (the order made, its pages). Then
        ``carried_out``, in the screen's."""
        # Written down before letting go: Guardar, in its own thread, must
        # never find the change in the document and not in the list.
        with self.lock:
            if hasattr(order, "carry_out"):  # worked out and made in one go: another order comes out
                order, pages = order.carry_out(self.document)
            else:
                pages = order.apply(self.document)
            self._record(order)
        return order, pages

    def carried_out(self, order, pages):
        self._done.append(order)
        self._undone.clear()
        self._changed(pages, order)

    def _changed(self, pages, order=None, undone=False, several=False):
        self._texts.clear()  # a mark of text boxes changes no text, but drawings may cover
        before, self._count = self._count, self.document.page_count
        places = [min(p, self._count - 1) for p in range(before)] if several \
            else new_places(order, undone, before, self._count)
        if places is not None:  # every page is drawn again, once
            self.pagesChanged.emit(places)
        else:
            for page in pages:
                self.pageChanged.emit(page)
        if order is None or places is not None or changes_outline(order):
            self.bookmarksChanged.emit()
        self.historyChanged.emit()

    @Property(bool, notify=historyChanged)
    def canUndo(self):
        return bool(self._done)

    @Property(bool, notify=historyChanged)
    def canRedo(self):
        return bool(self._undone)

    @Property(bool, notify=historyChanged)
    def changed(self):
        """Something is marked (or taken away) that is not in the file yet:
        what was done and then undone does not count."""
        return bool(net(self._unsaved))

    @Slot(result=bool)
    def undo(self):
        if not self._done:
            return False
        order = self._done.pop()
        with self.lock:
            pages = order.undo(self.document)
            self._record(order, undone=True)
        self._undone.append(order)
        self._changed(pages, order, undone=True)
        print("Deshacer", flush=True)
        return True

    @Slot(result=bool)
    def redo(self):
        if not self._undone:
            return False
        order = self._undone.pop()
        with self.lock:
            pages = order.apply(self.document)
            self._record(order)
        self._done.append(order)
        self._changed(pages, order)
        print("Rehacer", flush=True)
        return True

    @Property("QVariantList", constant=True)
    def colors(self):
        return COLORS

    @Property("QVariantList", constant=True)
    def penColors(self):
        return PEN_COLORS
