"""«Editar texto»: writing in the paragraphs of the PDF, with the finger.

What is changed on the page is worked out by the desktop program
(``app.core.paragraphs``): the lines are made again with the document's own
letter and what lies under them makes room. Here are the phone's side: which
paragraphs a page has, the look given to the words being written (kept in the
text box's own document, as on the computer) and making the change apart, so
the screen never stops.
"""

import contextlib
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QColor, QFont, QFontDatabase, QTextCharFormat, QTextCursor, QTextFormat

import papiro_core  # noqa: F401
from app.core import text_edit
from app.core.commands import CommandError
from app.core.notes import (FONTS, MAX_SIZE, MIN_SIZE, TEXT_BOX, TEXT_COLOR, Remove, Replace, new_text_box,
                            page_notes, tidy_marks)
from app.core.search import SearchOptions
from app.core.replace_text import ReplaceText, missed_by_reason, reason_said, replace_text
from app.core.paragraphs import (LEVEL, LOWERED, RAISED, Format, cleaned, edit_paragraph, number_for, page_paragraphs)

REACH = 6.0  # how far from a paragraph a finger still touches it, in points
SIZES = (6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 36, 48, 60, 72)
# The colours of the letters: black, grey, blue, red, green, orange, purple, white.
INKS = ["#000000", "#5f6368", "#1a56b0", "#d32f2f", "#2e7d32", "#c75b00", "#7b1fa2", "#ffffff"]
SHOWN = 18  # pixels of a letter of the paragraph's own size in the box

# Where the letters being written keep the look given here; what they do not
# say is as the document has it.
_USER = QTextFormat.Property.UserProperty.value
BOLD, ITALIC, COLOR, SCALE, LINE, STRIKE, RAISE, LETTER, APART = (_USER + n for n in range(11, 20))
LOOKS = {"bold": BOLD, "italic": ITALIC, "color": COLOR, "scale": SCALE, "underline": LINE,
         "strike": STRIKE, "raised": RAISE, "font": LETTER, "apart": APART}
ABOVE = {RAISED: QTextCharFormat.VerticalAlignment.AlignSuperScript,
         LOWERED: QTextCharFormat.VerticalAlignment.AlignSubScript}

# The fonts every Android has that a document may use too (the whole folder has
# hundreds, of every writing of the world: reading them would take seconds).
ANDROID_FONTS = Path("/system/fonts")
USEFUL = ("Roboto-*", "RobotoStatic-*", "RobotoFlex-*", "NotoSerif-*", "SourceSansPro-*", "DroidSansMono*",
          "CutiveMono*", "DancingScript-*", "ComingSoon*")


def lend_fonts(folder):
    """The phone's fonts, where the desktop program looks for the computer's."""
    if not ANDROID_FONTS.is_dir():
        return
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for pattern in USEFUL:
        for file in ANDROID_FONTS.glob(pattern):
            with contextlib.suppress(OSError):
                os.symlink(file, folder / file.name)
    text_edit.font_folders = lambda: [folder]


def _tuple(color):
    color = QColor(color)
    return tuple(round(part, 4) for part in (color.redF(), color.greenF(), color.blueF()))


def _name(color):
    return QColor.fromRgbF(*color).name()


class Edits(QObject):
    """The paragraphs of the open PDF, and the one being written in."""

    # The paragraphs of a page: its boxes (fractions) and, if none, why.
    found = Signal(int, "QVariantList", str)
    stale = Signal(int)      # a page changed: its paragraphs have to be asked for again
    done = Signal(str, str)  # what was done, and the font it had to borrow
    # Buscar y reemplazar: how many places were changed, and those that were not
    # (one line for each reason).
    replaced = Signal(int, "QVariantList", str)
    failed = Signal(str)     # why it could not be done; nothing has changed
    busyChanged = Signal()
    flowChanged = Signal()
    _read = Signal(int, object, str, int)
    _over = Signal(object, object, str, str)

    def __init__(self, marks, settings=None):
        super().__init__()
        self.marks = marks
        self.settings = settings
        self._known = {}     # page -> (its paragraphs, why there are none)
        self._times = {}     # page -> how many times it has changed
        self._asked = set()
        self._apart = None   # the thread where pages are read and changed
        self._busy = False
        self._one = None     # the paragraph being written in
        self._box = None     # or the text of one's own (an AddTextBox), and whether it is new
        self._new = False
        self._last = {}      # the letter of the last text put, for the next one
        # The document of the text box on the screen (a QQuickTextDocument: what
        # comes out of it dies with it, so it is asked for it each time).
        self._area = None
        self._drafted = False
        self._read.connect(self._came)
        self._over.connect(self._finished)
        marks.pageChanged.connect(self._page_changed)
        marks.pagesChanged.connect(self._pages_changed)

    def _in_background(self, work, *what):
        if self._apart is None:
            self._apart = ThreadPoolExecutor(1, thread_name_prefix="editar")
        self._apart.submit(work, *what)

    @Property("QVariantList", constant=True)
    def inks(self):
        return INKS

    # ---- The paragraphs of a page. ----
    @Slot(int)
    def ask(self, page):
        """Its paragraphs, which come with ``found``."""
        if page in self._known:
            self._tell(page)
        elif page not in self._asked and 0 <= page < self.marks.document.page_count:
            self._asked.add(page)
            self._in_background(self._look, page, self._times.get(page, 0))

    def _look(self, page, times):
        started = time.perf_counter()
        try:
            with self.marks.lock:
                those, why = page_paragraphs(self.marks.document, page)
        except Exception as error:  # PyMuPDF raises several kinds: a page that cannot be read has none
            print(f"No se pudo leer el texto de la página {page + 1}: {error}", flush=True)
            those, why = [], "unreadable"
        print(f"Párrafos de la página {page + 1}: {len(those)}{' ' + why if why else ''}, "
              f"en {time.perf_counter() - started:.2f} s", flush=True)
        self._read.emit(page, list(those), why, times)

    def _came(self, page, those, why, times):
        self._asked.discard(page)
        if times != self._times.get(page, 0):  # it changed meanwhile
            self.ask(page)
            return
        self._known[page] = (those, why)
        self._tell(page)

    def _tell(self, page):
        those, why = self._known[page]
        self.found.emit(page, self.marks._fractions(page, [one.box for one in those]), why)

    def _pages_changed(self, _places):
        """The pages are others: what was read of each one is of another."""
        for page in {*self._known, *self._asked, *self._times}:
            self._page_changed(page)

    def _page_changed(self, page):
        self._times[page] = self._times.get(page, 0) + 1
        self._known.pop(page, None)
        self.stale.emit(page)

    @Slot(int, result=bool)
    def known(self, page):
        return page in self._known

    @Slot(int, float, float, result=int)
    def at(self, page, fx, fy):
        """Which paragraph is under a finger (the smallest, if several), or -1."""
        x, y = self.marks._point(page, fx, fy)
        best, size = -1, 0.0
        for index, one in enumerate(self._known.get(page, ((), ""))[0]):
            x0, y0, x1, y1 = one.box
            if x0 - REACH <= x <= x1 + REACH and y0 - REACH <= y <= y1 + REACH:
                area = (x1 - x0) * (y1 - y0)
                if best < 0 or area < size:
                    best, size = index, area
        return best

    # ---- Opening one. ----
    def _start(self, one=None, box=None, new=False):
        self._one, self._box, self._new, self._drafted = one, box, new, False
        self._area = None

    @Slot(int, int, result="QVariant")
    def open(self, page, index):
        """What the editor needs of a paragraph, or None if it is not there."""
        those = self._known.get(page, ((), ""))[0]
        if not 0 <= index < len(those):
            return None
        one = those[index]
        self._start(one)
        print(f"Editar párrafo de la página {page + 1}: «{one.text[:40]}»", flush=True)
        spacing = one.step / one.size / 1.2 if one.size else 1.0
        return {"page": page, "index": index, "text": one.text, "own": False, "new": False, "family": one.family,
                "align": one.align, "marker": one.marker, "number": number_for(one, those),
                "spacing": spacing, "box": self.marks._fractions(page, (one.box,))[0]}

    @Slot(int, float, float, float, float, str, float, result="QVariant")
    def openCallout(self, page, tip_x, tip_y, fx, fy, color, width):
        """A text in a frame, with an arrow to another place of the page."""
        what = self.openNew(page, fx, fy)
        self._box = replace(self._box, tip=self.marks._point(page, tip_x, tip_y),
                            line_color=_tuple(color), line_width=width)
        return what

    @Slot(int, float, float, result="QVariant")
    def openNew(self, page, fx, fy):
        """Text where there is none, with the letter of the nearest one (if
        the page was read) or of the last one put."""
        x, y = self.marks._point(page, fx, fy)

        def away(one):
            x0, y0, x1, y1 = one.box
            return max(y0 - y, 0.0, y - y1) + 0.25 * max(x0 - x, 0.0, x - x1)

        those = self._known.get(page, ((), ""))[0]
        look = self._last
        if those:
            near = min(those, key=away)
            look = {"font": near.family, "bold": near.bold, "italic": near.italic,
                    "size": min(max(round(near.size * 2) / 2, MIN_SIZE), MAX_SIZE),
                    # (White letters are of a dark heading: here they would not be seen.)
                    "color": tuple(near.color) if min(near.color) < 0.8 else TEXT_COLOR}
        box = new_text_box(page, (x, y), "", **look)
        # Its first line at the height of the finger, and inside the page.
        with self.marks.lock:
            r = self.marks.document[page].rect
        box = replace(box, origin=(min(x, r.x1 - 4 * box.size), max(r.y0, y - 0.7 * box.size)))
        self._start(box=box, new=True)
        print(f"Texto nuevo en la página {page + 1}", flush=True)
        return self._own_box(page, [fx, fy, fx, fy])

    @Slot(int, str, result="QVariant")
    def openBox(self, page, name):
        """A text put with Papiro: it is written in too."""
        note = self.marks._note(page, name)
        if note is None or note.kind != TEXT_BOX or not note.ours or note.foreign is not None:
            return None
        self._start(box=note.order())
        print(f"Editar texto puesto en la página {page + 1}: «{note.text[:40]}»", flush=True)
        return self._own_box(page, self.marks._fractions(page, (note.rect,))[0])

    def _own_box(self, page, place):
        return {"page": page, "text": self._box.text, "own": True, "new": self._new, "family": self._box.font,
                "align": "left", "marker": "", "number": "", "spacing": 1.0, "box": place}

    # ---- The look of what is written. ----
    @property
    def _base(self):
        return self._one if self._one is not None else self._box

    @Slot(result="QVariantMap")
    def base(self):
        """How the letters are where nothing else was given."""
        one = self._base
        pale = min(one.color) > 0.75  # white letters need a dark paper to be seen
        return {"bold": one.bold, "italic": one.italic, "color": _name(one.color), "size": one.size,
                "paper": "#30343b" if pale else "#ffffff",
                "family": one.font if self._box is not None else one.family}

    @property
    def _writing(self):
        return self._area.textDocument() if self._area is not None else None

    @Slot(QObject)
    def write(self, area):
        """The text goes into the box on the screen, with its looks."""
        self._area = area
        self._writing.setUndoRedoEnabled(False)  # there is nothing to undo yet
        self._writing.setPlainText(self._base.text)
        if self._one is not None:
            for start, end, bold, italic, color in self._one.looks:
                look = QTextCharFormat()
                look.setFontWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
                look.setFontItalic(italic)
                look.setForeground(QColor.fromRgbF(*color))
                self._over_letters(start, end).mergeCharFormat(look)
            for start, end in self._one.underlined:
                look = QTextCharFormat()
                look.setFontUnderline(True)
                self._over_letters(start, end).mergeCharFormat(look)
            for start, end in self._one.struck:
                look = QTextCharFormat()
                look.setFontStrikeOut(True)
                self._over_letters(start, end).mergeCharFormat(look)
            for start, end, where in self._one.raised:
                look = QTextCharFormat()
                look.setVerticalAlignment(ABOVE[where])
                self._over_letters(start, end).mergeCharFormat(look)
        self._writing.setUndoRedoEnabled(True)

    def _over_letters(self, start, end):
        cursor = QTextCursor(self._writing)
        last = self._writing.characterCount() - 1
        cursor.setPosition(max(0, min(start, last)))
        cursor.setPosition(max(0, min(end, last)), QTextCursor.MoveMode.KeepAnchor)
        return cursor

    @Slot(int, int, result="QVariantMap")
    def look(self, start, end):
        """How the letters are where the selection starts, or at the caret."""
        one = self._base
        if one is None:  # the editor is closing
            return {}
        if self._box is not None:
            return {"bold": one.bold, "italic": one.italic, "underline": False, "strike": False, "raised": LEVEL,
                    "font": "", "apart": 0.0,
                    "color": _name(one.color), "size": round(one.size, 1)}
        look = self._over_letters(start + 1 if end > start else start, start + 1 if end > start else start).charFormat()

        def has(what):
            return look.hasProperty(what.value)

        raised = next((where for where, way in ABOVE.items() if way == look.verticalAlignment()), LEVEL)
        ink = look.foreground().color().name() if has(QTextFormat.Property.ForegroundBrush) else _name(one.color)
        return {"bold": look.fontWeight() >= QFont.Weight.DemiBold if has(QTextFormat.Property.FontWeight) else one.bold,
                "italic": look.fontItalic() if has(QTextFormat.Property.FontItalic) else one.italic,
                "underline": look.fontUnderline(), "strike": look.fontStrikeOut(), "raised": raised,
                "font": look.property(LETTER) or "", "apart": look.property(APART) if look.hasProperty(APART) else one.apart,
                "color": ink, "size": round(one.size * (look.property(SCALE) or 1.0), 1)}

    @Slot(str, "QVariant", int, int)
    def give(self, what, value, start, end):
        """A look for what is selected or, if nothing is, for everything."""
        if self._base is None:
            return
        if self._box is not None:
            if what == "family" and value in FONTS:
                self._box = replace(self._box, font=value)
            elif what in ("bold", "italic"):
                self._box = replace(self._box, **{what: bool(value)})
            elif what == "color":
                self._box = replace(self._box, color=_tuple(value))
            elif what == "size":
                self._box = replace(self._box, size=min(max(float(value), MIN_SIZE), MAX_SIZE))
            return
        look = QTextCharFormat()
        if what == "bold":
            look.setFontWeight(QFont.Weight.Bold if value else QFont.Weight.Normal)
        elif what == "italic":
            look.setFontItalic(bool(value))
        elif what == "underline":
            look.setFontUnderline(bool(value))
        elif what == "strike":
            look.setFontStrikeOut(bool(value))
        elif what == "raised":
            look.setVerticalAlignment(ABOVE.get(value, QTextCharFormat.VerticalAlignment.AlignNormal))
        elif what == "color":
            look.setForeground(QColor(value))
        elif what == "size":
            what, value = "scale", float(value) / self._one.size
            look.setProperty(QTextFormat.Property.FontPixelSize, max(8, round(SHOWN * min(value, 3.0))))
        elif what == "font":  # "": the one it had
            look.setFontFamilies([value or self._area.property("font").family()])
        elif what == "apart":  # (in sizes of the letter)
            value = float(value)
            look.setFontLetterSpacingType(QFont.SpacingType.AbsoluteSpacing)
            look.setFontLetterSpacing(value * SHOWN)
        look.setProperty(LOOKS[what], value)
        if end <= start:
            start, end = 0, self._writing.characterCount()
        self._over_letters(start, end).mergeCharFormat(look)

    @Slot(result="QStringList")
    def fonts(self):
        """The phone's fonts that a document may use, by their names."""
        started = time.perf_counter()
        with self.marks.lock:
            can = set(text_edit.font_families())
        names = [name for name in QFontDatabase.families(QFontDatabase.WritingSystem.Latin)
                 if not name.startswith(("@", ".")) and text_edit._family(name)[0] in can]
        print(f"Tipos de letra: {len(names)} en {time.perf_counter() - started:.2f} s", flush=True)
        return names

    @Slot(int, int, int, result=float)
    def nextSize(self, step, start, end):
        """The next size up (1) or down (-1) of the usual ones."""
        now = self.look(start, end)["size"]
        others = [size for size in SIZES if (size > now + 0.3 if step > 0 else size < now - 0.3)]
        return float(now if not others else others[0] if step > 0 else others[-1])

    def _formats(self):
        """The looks given here, for the text as it is kept."""
        found = []
        block = self._writing.begin()
        while block.isValid():
            pieces = block.begin()
            while not pieces.atEnd():
                piece = pieces.fragment()
                look = piece.charFormat()
                given = {name: look.property(what) for name, what in LOOKS.items() if look.hasProperty(what)}
                if "color" in given:
                    given["color"] = _tuple(given["color"])
                if abs(given.get("scale", 1.0) - 1) < 0.01:
                    given.pop("scale", None)
                if not given.get("font", "-"):
                    del given["font"]
                if "apart" in given and abs(given["apart"] - self._one.apart) < 0.001:
                    del given["apart"]
                if given:
                    found.append(Format(piece.position(), piece.position() + piece.length(), **given))
                pieces += 1
            block = block.next()
        text = self._writing.toPlainText()
        if any(ord(letter) > 0xFFFF for letter in text):  # Qt counts those letters twice
            at = [0]
            for index, letter in enumerate(text):
                at += [index + 1] * (2 if ord(letter) > 0xFFFF else 1)
            found = [replace(one, start=at[one.start], end=at[one.end]) for one in found]
        return cleaned(text, found)

    # ---- Making the change. ----
    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(bool, notify=flowChanged)
    def flow(self):
        """«Mover lo de debajo»: what lies under the paragraph makes room."""
        return self.settings is None or self.settings.value("mover-lo-de-debajo", "si") != "no"

    @flow.setter
    def flow(self, on):
        if self.settings is not None:
            self.settings.setValue("mover-lo-de-debajo", "si" if on else "no")
        self.flowChanged.emit()

    def _order(self, lines):
        """The change that what is written makes, or None if it makes none."""
        # (Moved without writing in it: there is no box on the screen.)
        text = self._writing.toPlainText() if self._writing is not None else self._base.text
        with self.marks.lock:
            r = self.marks.document[self._base.page].rect
        dx, dy = float(lines.get("dx") or 0) * r.width, float(lines.get("dy") or 0) * r.height
        width = float(lines.get("width") or 0) * r.width
        if self._box is not None:
            text = text.rstrip()
            x, y = self._box.origin
            box = replace(self._box, text=text, origin=(x + dx, y + dy), width=width or self._box.width)
            if not text.strip():
                return None if self._new else Remove(self._own_now())
            if self._new:
                self._last = {name: getattr(box, name) for name in ("font", "size", "color", "bold", "italic")}
                return box
            old = self._own_now()
            box = replace(box, marks=tidy_marks(box.marks if text == old.text else (), len(text)))
            return None if box == old else Replace(old, box)
        return edit_paragraph(self._one, text, dx, dy, width, self.flow,
                              self._formats() if self._writing is not None else (),
                              align=lines.get("align") or "", leading=float(lines.get("spacing") or 0) * 1.2,
                              mark=lines.get("mark"), indent=float(lines.get("indent") or 0))

    def _own_now(self):
        with self.marks.lock:
            return next(n for n in page_notes(self.marks.document, self._box.page)
                        if n.name == self._box.name).order()

    @Slot("QVariantMap", result=bool)
    def keep(self, lines):
        """What is written goes to the page. ``lines`` has only what was
        changed: align, spacing, mark, indent, and dx, dy and width (fractions
        of the page) if it was moved. False: there is nothing to change. How
        it went comes with ``done`` or ``failed``."""
        if self._busy or self._base is None:
            return False
        order = self._order(lines)
        if order is None:
            self.forget()
            return False
        what = "cambiado"
        if self._new:
            what = "puesto"
        elif isinstance(order, Remove) or getattr(order, "text", None) == "":
            what = "quitado"
        elif self._writing is None or getattr(order, "only_moves", False):
            what = "movido"
        self._send(order, what)
        return True

    @Slot()
    def remove(self):
        """Takes away the paragraph being written in."""
        if self._box is not None:
            order = Remove(self._own_now())
        else:
            order = edit_paragraph(self._one, "", flow=self.flow)
        self._send(order, "quitado")

    # ---- Buscar y reemplazar. ----
    @Slot(str, str, bool, bool, int, "QVariantList")
    def replace(self, query, new, whole_word, exact, page, rects):
        """Writes ``new`` where ``query`` is found: in one place (its page and
        its rectangles, as the search gave them) or, with page -1, in every
        one. How it went comes with ``replaced`` or ``failed``."""
        if self._busy:
            return
        order = replace_text(query, new, SearchOptions(whole_word, exact))
        if page >= 0:
            boxes = tuple((*self.marks._point(page, x0, y0), *self.marks._point(page, x1, y1))
                          for x0, y0, x1, y1 in rects)
            order = replace(order, only=(page, boxes))
        self._send(order, "reemplazado")

    def _send(self, order, what):
        self._busy = True
        self.busyChanged.emit()
        self._in_background(self._carry_out, order, what)

    def _carry_out(self, order, what):
        started = time.perf_counter()
        try:
            with self.marks.lock:
                if hasattr(order, "prepared") and not hasattr(order, "carry_out"):
                    order = order.prepared(self.marks.document)
                order, pages = self.marks.carry_out(order)
        except CommandError as error:
            self._over.emit(None, None, what, str(error))
        except Exception as error:  # a page made in a way nobody thought of: said, never a dead screen
            self._over.emit(None, None, what, f"unexpected: {error!r}")
        else:
            print(f"Cambio de texto en {time.perf_counter() - started:.2f} s", flush=True)
            self._over.emit(order, pages, what, "")

    def _finished(self, order, pages, what, error):
        self._busy = False
        self.busyChanged.emit()
        if error:
            print(f"No se pudo cambiar el texto: {error}", flush=True)
            self.failed.emit(error)
            return
        self.forget()
        self.marks.carried_out(order, pages)
        look = getattr(order, "look", "")
        if isinstance(order, ReplaceText):
            print(f"Reemplazado en {order.done} sitios; sin cambiar, {len(order.missed)}", flush=True)
            self.replaced.emit(order.done, [
                {"count": count, "pages": ", ".join(str(page + 1) for page in those[:8]) + ("…" if those[8:] else ""),
                 "why": reason_said(why)} for why, count, those in missed_by_reason(order.missed)], look)
            return
        print(f"Texto {what} en la página {pages[0] + 1}{' con ' + look if look else ''}", flush=True)
        self.done.emit(what, look)

    # ---- What is being written, kept apart in case the app is closed. ----
    @Slot("QVariantMap")
    def draft(self, lines):
        if self.marks.journal is not None and self._base is not None and not self._busy:
            order = self._order(lines)
            if order is not None or self._drafted:
                self._drafted = order is not None
                self.marks.journal.write_draft(order)

    @Slot()
    def forget(self):
        """The editor is closed: nothing is being written any more."""
        if self._drafted:
            self.marks.journal.write_draft(None)
        self._start()
