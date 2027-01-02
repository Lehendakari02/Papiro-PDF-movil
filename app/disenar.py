"""Crear formulario: putting fields on any PDF, with the finger.

What a field is and how it is written in the PDF are the desktop program's
(``app.core.form_design``, standard fields that any reader fills in), and so
is finding the gaps of a printed form (``app.core.form_detect``). Here: what
the finger takes, where it leaves it, and the search page by page apart from
the screen.
"""

import contextlib
import time
from dataclasses import replace

from PySide6.QtCore import Property, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from fallos import Apart
from app.core import form_design as design
from app.core import form_detect
from app.core.commands import Together

SQUARE = (design.CHECK, design.RADIO)
KEPT = ("name", "label", "required", "read_only", "multiline", "max_length", "comb", "font_size", "align", "editable", "on",
        "date_format", "border")
CELLS = 9  # letters of a DNI: what a field of cells starts with
NEAR = 22    # pixels round a corner that count as it, for a finger
SMALL = 44   # pixels: a field smaller than this has its corners further out, to leave room to move it


class Designer(QObject):
    changed = Signal()              # other fields, or another in the hand
    searchChanged = Signal()
    found = Signal(int)             # the gaps looked for: how many fields were put
    _in_screen = Signal(object)

    def __init__(self, reader):
        super().__init__()
        self.marks = reader.marks
        self._pages = {}            # page → its fields, as read last
        self._taken = None          # names in the document
        self._names = {}            # how each kind is called, in the person's language
        self._now = None            # (page, xref) of the one in the hand
        self._grab = None           # what the finger is doing
        self._done = self._total = 0
        self._asked = 0
        self._apart = Apart("huecos")
        self.marks.pageChanged.connect(self._forget)
        self.marks.pagesChanged.connect(lambda _places: self._forget(None))
        self._in_screen.connect(lambda work: work())

    def _forget(self, page):
        if page is None:
            self._pages.clear()
            self._now = None
        else:
            self._pages.pop(page, None)
        self._taken = None
        self.changed.emit()

    def _fields(self, page):
        if page not in self._pages:
            with self.marks.lock:
                if not 0 <= page < self.marks.document.page_count:
                    return []
                self._pages[page] = design.page_design_fields(self.marks.document, page)
        return self._pages[page]

    def _names_taken(self):
        if self._taken is None:
            with self.marks.lock:
                self._taken = set(design.field_names(self.marks.document))
        return self._taken

    def _size(self, page):
        with self.marks.lock:
            r = self.marks.document[page].rect
        return r.width, r.height

    @Slot("QVariantMap")
    def setNames(self, names):
        self._names = dict(names)

    # ---- What is seen. ----
    @Slot(int, result="QVariantList")
    def fields(self, page):
        return [{"kind": f.spec.kind, "title": f.spec.title, "filled": bool(f.spec.value), "box": self.marks._fractions(page, [f.spec.rect])[0],
                 "held": (page, f.xref) == self._now, "locked": f.locked} for f in self._fields(page)]

    def _held(self):
        if self._now is None:
            return None
        return next((f for f in self._fields(self._now[0]) if f.xref == self._now[1]), None)

    @Property("QVariant", notify=changed)
    def held(self):
        """What is in the hand, or None: all that can be changed of it."""
        field = self._held()
        if field is None:
            return None
        spec = field.spec
        return {name: getattr(spec, name) for name in KEPT} | {
            "page": field.page, "kind": spec.kind, "choices": "\n".join(spec.choices),
            "canChange": field.editable, "locked": field.locked}

    @Slot()
    def letGo(self):
        self._now = self._grab = None
        self.changed.emit()

    def _take(self, page, spec):
        """The one just put or changed, in the hand."""
        self._now = next(((page, f.xref) for f in self._fields(page) if f.spec.name == spec.name and
                          all(abs(a - b) < 1 for a, b in zip(f.spec.rect, spec.rect))), None)
        self.changed.emit()

    def _under(self, page, x, y, reach):
        """The field under a finger: the smallest of those near, as a box inside another."""
        near = [f for f in self._fields(page) if f.spec.rect[0] - reach <= x <= f.spec.rect[2] + reach
                and f.spec.rect[1] - reach <= y <= f.spec.rect[3] + reach]

        def away(field):
            x0, y0, x1, y1 = field.spec.rect
            return (max(0, x0 - x, x - x1) + max(0, y0 - y, y - y1), (x1 - x0) * (y1 - y0))
        return min(near, key=away, default=None)

    # ---- The finger. ----
    @Slot(int, float, float, float, str, result=str)
    def press(self, page, fx, fy, scale, kind):
        """The finger goes down (``scale``: pixels to a point): "corner" or "move" (the one in the hand), or "new"."""
        x, y = self.marks._point(page, fx, fy)
        field = self._held()
        self._grab = {"page": page, "from": (x, y), "kind": kind, "rect": None}
        if field is not None and field.page == page and not field.locked:
            x0, y0, x1, y1 = field.spec.rect
            corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            at = min(range(4), key=lambda i: abs(corners[i][0] - x) + abs(corners[i][1] - y))
            small = min(x1 - x0, y1 - y0) * scale < SMALL
            around, reach = (10 / scale, 30 / scale) if small else (8 / scale, NEAR / scale)
            inside = x0 - around <= x <= x1 + around and y0 - around <= y <= y1 + around
            close = abs(corners[at][0] - x) <= reach and abs(corners[at][1] - y) <= reach
            long_way = small and max(x1 - x0, y1 - y0) * scale >= 3 * SMALL  # a line of text: its ends are corners
            if close and (not small or not inside or long_way and abs(corners[at][0] - x) <= around):
                self._grab |= {"what": "corner", "fixed": corners[(at + 2) % 4], "field": field,
                               "off": (corners[at][0] - x, corners[at][1] - y)}
                return "corner"
            if inside:
                self._grab |= {"what": "move", "field": field}
                return "move"
        self._grab["what"] = "new"
        return "new"

    @Slot(float, float, result="QVariantList")
    def follow(self, fx, fy):
        """Where it would be now, as fractions of the page."""
        grab = self._grab
        if grab is None:
            return []
        page, size = grab["page"], self._size(grab["page"])
        x, y = self.marks._point(page, fx, fy)
        if grab["what"] == "move":
            x0, y0, x1, y1 = grab["field"].spec.rect
            dx, dy = x - grab["from"][0], y - grab["from"][1]
            rect = design.fitted_rect((x0 + dx, y0 + dy, x1 + dx, y1 + dy), size)
        else:
            if grab["what"] == "corner":
                fixed, kind = grab["fixed"], grab["field"].spec.kind
                x, y = x + grab["off"][0], y + grab["off"][1]
            else:
                fixed, kind = grab["from"], grab["kind"]
            if kind in SQUARE:
                side = max(abs(x - fixed[0]), abs(y - fixed[1]), design.SMALLEST)
                x = fixed[0] + (side if x >= fixed[0] else -side)
                y = fixed[1] + (side if y >= fixed[1] else -side)
            rect = design.fitted_rect((*fixed, x, y), size)
        grab["rect"] = rect
        return self.marks._fractions(page, [rect])[0]

    @Slot(result=bool)
    def drop(self):
        grab, self._grab = self._grab, None
        if grab is None or grab["rect"] is None:
            return False
        if grab["what"] == "new":
            x0, y0, x1, y1 = grab["rect"]
            if max(x1 - x0, y1 - y0) < 8:
                return False
            return self._put(grab["page"], grab["kind"], grab["rect"])
        field = grab["field"]
        if not self.marks._do(design.MoveField(field.page, field.xref, field.spec, tuple(grab["rect"]))):
            return False
        self._take(field.page, replace(field.spec, rect=tuple(grab["rect"])))
        return True

    @Slot(int, float, float, float, str, result=str)
    def tap(self, page, fx, fy, scale, kind):
        """A touch: "held" (one is taken), "free" (the one in the hand is left) or "put"."""
        self._grab = None
        x, y = self.marks._point(page, fx, fy)
        field = self._under(page, x, y, 12 / scale)
        if field is not None and not field.locked:
            again = self._now == (page, field.xref)
            self._now = None if again else (page, field.xref)
            self.changed.emit()
            return "free" if again else "held"
        if self._now is not None and kind != design.RADIO:
            self.letGo()  # the first touch outside only leaves it
            return "free"
        usual = design.new_spec(kind, "x", x, y, self._size(page)).rect
        width, height = usual[2] - usual[0], usual[3] - usual[1]
        if kind in SQUARE:  # its middle, under the finger
            usual = design.fitted_rect((x - width / 2, y - height / 2, x + width / 2, y + height / 2), self._size(page))
        return "put" if self._put(page, kind, usual) else ""

    def _spec(self, page, kind, rect):
        with self.marks.lock:
            words = form_detect.page_words(self.marks.document[page])
        label = form_detect.printed_label(words, rect, kind)
        values = {"border": True}
        if kind == design.DATE:
            values["date_format"] = design.DATE_FORMATS[0]
        if kind in (design.COMBO, design.LIST):
            values["choices"] = tuple(f"{self._names.get('choice', 'Opción')} {n}" for n in (1, 2, 3))
        if kind == design.TEXT and rect[3] - rect[1] > 40:
            values |= {"multiline": True, "font_size": 10.0}
        if kind == design.CHECK:
            values["on"] = design.default_on(kind)
        if kind == design.RADIO:
            held = self._held()
            if held is not None and held.spec.kind == kind:  # one more of the same question
                return design.FieldSpec(kind, held.spec.name, tuple(rect), on=self._free_option(held.spec.name), **values)
            values["on"] = "1"
        plain = self._names.get("group" if kind == design.RADIO else kind, kind.title())
        return design.FieldSpec(kind, design.free_name(label or f"{plain} 1", self._names_taken()), tuple(rect), **values)

    def _group(self, name):
        """The options of a question, wherever they are."""
        with self.marks.lock:
            doc = self.marks.document
            pages = [n for n in range(doc.page_count) if doc.xref_get_key(doc.page_xref(n), "Annots")[0] != "null"]
        return [f for page in pages for f in self._fields(page) if f.spec.name == name]

    def _other_kind(self, name):
        return name in self._names_taken() and any(f.spec.kind != design.RADIO for f in self._group(name))

    def _free_option(self, name):
        used = {f.spec.on for f in self._group(name)}
        number = 1
        while str(number) in used:
            number += 1
        return str(number)

    def _put(self, page, kind, rect):
        spec = self._spec(page, kind, tuple(rect))
        if not self.marks._do(design.AddField(page, spec)):
            return False
        print(f"Campo puesto en la página {page + 1}: {kind}", flush=True)
        self._take(page, spec)
        return True

    # ---- What is in the hand. ----
    @Slot(result=bool)
    def remove(self):
        field = self._held()
        if field is None or field.locked:
            return False
        self._now = None
        return self._do_prepared(design.RemoveField(field.page, field.xref, field.spec))

    def _do_prepared(self, order):
        with self.marks.lock:
            order = order.prepared(self.marks.document)
        return self.marks._do(order)

    @Slot(result=bool)
    def duplicate(self):
        """Another just below, with a name of its own; an option, in its group."""
        field = self._held()
        if field is None or not field.editable:
            return False
        x0, y0, x1, y1 = field.spec.rect
        step = y1 - y0 + 6
        rect = design.fitted_rect((x0, y0 + step, x1, y1 + step), self._size(field.page))
        if field.spec.kind == design.RADIO:
            copy = replace(field.spec, rect=rect, on=self._free_option(field.spec.name))
        else:
            copy = replace(field.spec, rect=rect, name=design.free_name(field.spec.name, self._names_taken()), label="", value="")
        if not self.marks._do(design.AddField(field.page, copy)):
            return False
        self._take(field.page, copy)
        return True

    @Slot("QVariantMap", result=str)
    def change(self, wanted):
        """How the one in the hand is. "" if done; else why not: "name" (taken) or "other"."""
        field = self._held()
        if field is None or not field.editable:
            return "other"
        wanted, old = dict(wanted), field.spec
        kind = old.kind
        name = str(wanted["name"]).strip()
        if name != old.name:
            name = design.clean_name(name) or old.name
            # An option with the name of another goes into its group.
            if kind != design.RADIO and name in self._names_taken() or kind == design.RADIO and self._other_kind(name):
                return "name"
        lines = str(wanted["choices"]).split("\n")
        choices = tuple(dict.fromkeys(line.strip() for line in lines if line.strip())) or old.choices
        comb = kind == design.TEXT and bool(wanted["comb"])
        longest = max(0, int(wanted["max_length"] or 0))
        on = str(wanted["on"]).strip()
        spec = replace(
            old, name=name, label=str(wanted["label"]).strip(), required=bool(wanted["required"]),
            read_only=bool(wanted["read_only"]) and kind != design.SIGNATURE, comb=comb,
            multiline=kind == design.TEXT and bool(wanted["multiline"]) and not comb,
            max_length=(longest or (CELLS if comb else 0)) if kind in (design.TEXT, design.DATE) else 0,
            align=int(wanted["align"]) if kind in (design.TEXT, design.DATE) else 0,
            font_size=float(wanted["font_size"]), border=bool(wanted["border"]) or comb,
            date_format=str(wanted["date_format"]) if kind == design.DATE else "",
            choices=choices if kind in (design.COMBO, design.LIST) else (),
            editable=kind == design.COMBO and bool(wanted["editable"]),
            on=(old.on if on == old.on else design.state_name(on)) if kind in SQUARE else "")
        if spec == old:
            return ""
        if not self._do_prepared(design.EditField(field.page, field.xref, old, spec)):
            return "other"
        self._take(field.page, spec)
        return ""

    # ---- Gaps. ----
    @Property(int, notify=searchChanged)
    def searched(self):
        return self._done

    @Property(int, notify=searchChanged)
    def toSearch(self):
        """0: not looking."""
        return self._total

    @Slot()
    def search(self):
        """The gaps of every page, as one change."""
        if self._total:
            return
        self._asked += 1
        with self.marks.lock:
            count = self.marks.document.page_count
        self._progress(0, count)
        self._apart.submit(self._search, self._asked, count)

    @Slot()
    def stop(self):
        self._asked += 1
        self._progress(0, 0)

    def _progress(self, done, total):
        self._done, self._total = done, total
        self.searchChanged.emit()

    def _search(self, asked, count):
        started, gaps = time.perf_counter(), []
        for page in range(count):
            if asked != self._asked:
                return
            with self.marks.lock, contextlib.suppress(Exception):  # let go between pages; a damaged one: the others go on
                if page < self.marks.document.page_count:
                    gaps += [(page, gap) for gap in form_detect.find_gaps(self.marks.document, page)]
            self._in_screen.emit(lambda done=page + 1: asked == self._asked and self._progress(done, count))
            time.sleep(0)
        print(f"Huecos: {len(gaps)} en {count} páginas, {time.perf_counter() - started:.2f} s", flush=True)
        self._in_screen.emit(lambda: self._searched(asked, gaps))

    def _searched(self, asked, gaps):
        if asked != self._asked:
            return
        self._progress(0, 0)
        orders = tuple(design.AddField(page, spec) for page, spec in form_detect.specs_for(gaps, self._names_taken(), self._names))
        done = bool(orders) and self.marks._do(orders[0] if len(orders) == 1 else Together(orders))
        self.found.emit(len(orders) if done else 0)

    def close(self):
        self._asked += 1
        self._apart.shutdown(wait=False, cancel_futures=True)
