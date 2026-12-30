"""Medir: distances, perimeters and areas on a plan, at its scale.

What a measure is, how it looks and where its scale is kept is the desktop
program's (``app.core.measures``): the same measure, then, here, on the
computer and in Acrobat. Here is what the finger needs: sticking to the lines
of the plan (``app.core.plan_lines``), saying how much it goes while it moves,
and keeping what was measured while the scale is asked for.
"""

import contextlib
import json
import math
import threading
from dataclasses import replace

from PySide6.QtCore import Property, QLocale, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import arrange, measures, plan_lines
from app.core.drawing import AREA, DISTANCE, fewest_corners, page_drawings
from app.core.notes import Replace
from app.core.properties import known_paper

SETTING = "medir"
STICKS = 14.0  # screen units around the finger that the lines of the plan pull from
MIN_TIMES, MAX_TIMES = 0.5, 4.0
KNOWN = "known"  # measured only to know the scale


def _inside(point, corners):
    """Whether a point is in the (turned) box of a number."""
    turns = [(b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])
             for a, b in zip(corners, [*corners[1:], corners[0]])]
    return all(t >= 0 for t in turns) or all(t <= 0 for t in turns)


class Measuring(QObject):
    changed = Signal()  # the measures or the scales may be others

    def __init__(self, reader):
        super().__init__()
        self.reader = reader
        self.marks = reader.marks
        self._pending = None  # (kind, page, points): waits for the scale
        self._lines = {}      # page -> (what it draws, PlanLines or None: being read)
        self._drawn = {}      # page -> its measures, until something changes
        self._reach = STICKS
        with contextlib.suppress(ValueError, TypeError):
            self._last = dict(json.loads(reader.settings.value(SETTING, "{}") or "{}"))
        if not hasattr(self, "_last"):
            self._last = {}
        self.marks.historyChanged.connect(self._forget)
        reader.pieces.snapper = self._stick

    def _forget(self):
        self._drawn.clear()
        self.changed.emit()

    @property
    def comma(self):
        return QLocale().decimalPoint() == ","

    def _keep(self, **values):
        self._last.update(values)
        self.reader.settings.setValue(SETTING, json.dumps(self._last))

    def _size(self, page):
        with self.marks.lock:
            rect = self.marks.document[page].rect
        return rect.width, rect.height

    def _measures(self, page):
        if page not in self._drawn:
            with self.marks.lock:
                document = self.marks.document
                bare = document.xref_get_key(document.page_xref(page), "Annots")[0] == "null"
                self._drawn[page] = [] if bare else [one for one in page_drawings(document, page) if one.measure is not None]
        return self._drawn[page]

    def _scale(self, page, point=None):
        with self.marks.lock:
            return measures.scale_at(measures.page_scales(self.marks.document, page), point)

    # ---- Sticking to the plan. ----
    def _plan(self, page):
        """The lines of a page, read apart the first time (a plan has tens of
        thousands): until they come, the finger goes free."""
        with self.marks.lock:
            document = self.marks.document
            this = document[page]
            draws = (id(document), this.xref, tuple(this.get_contents()), tuple(this.rect), this.rotation)
        kept = self._lines.get(page)
        if kept is None or kept[0] != draws:
            self._lines[page] = (draws, None)
            threading.Thread(target=self._read, args=(document, page, draws), daemon=True).start()
            return None
        return kept[1]

    def _read(self, document, page, draws):
        try:
            with self.marks.lock:
                if document is not self.marks.document:
                    return
                found = plan_lines.plan_lines(document, page)
        except Exception as error:  # a page that cannot be read is measured freely
            print(f"Líneas del plano: {error}", flush=True)
            found = plan_lines.PlanLines()
        self._lines[page] = (draws, found)
        print(f"Plano, página {page + 1}: {sum(len(cell) // 4 for cell in found.cells.values())} líneas", flush=True)

    def _stick(self, page, point, but=""):
        """Where a point goes by itself, and what it is ("" if it stays)."""
        near = [(math.dist(point, corner), corner) for one in self._measures(page)
                if one.strokes and one.name != but for corner in one.strokes[0]]
        plan = self._plan(page)
        stuck = plan.snap(point, self._reach) if plan else None
        if near and min(near)[0] <= self._reach:
            away, corner = min(near)
            if stuck is None or stuck[1] == plan_lines.ON_LINE or away <= math.dist(point, stuck[0]):
                return corner, plan_lines.END
        return stuck or (point, "")

    @Slot(int, float)
    def seenAt(self, page, scale):
        """How big a point of the page is now on the screen; and its lines are
        read, to have them when the finger comes."""
        self._reach = STICKS / max(scale, 0.01)
        if 0 <= page < self.reader.pageCount:
            self._plan(page)

    @Slot(int, float, float, result="QVariantList")
    def snap(self, page, fx, fy):
        wide, high = self._size(page)
        (x, y), what = self._stick(page, (fx * wide, fy * high))
        return [x / wide, y / high, what]

    # ---- Measuring. ----
    def _order(self, kind, page, points, scale):
        size = self._size(page)
        letters = measures.text_size_for(size) * self._last.get("times", 1.0)
        return measures.new_measure(kind, page, points, scale, width=max(1.0, letters / 11), size=letters, comma=self.comma)

    def _points(self, page, points):
        wide, high = self._size(page)
        return [(float(p[0]) * wide, float(p[1]) * high) for p in points]

    @Slot(int, str, "QVariantList", result=str)
    def live(self, page, kind, points):
        """How much it measures so far ("" if there is no scale yet)."""
        places = self._points(page, points)
        if len(places) < 2 or kind == KNOWN:
            return ""
        scale = self._scale(page, places[0])
        if scale is None:
            return ""
        kind = kind if len(places) >= fewest_corners(kind) else DISTANCE
        return measures.said(kind, places, scale, self.comma)

    @Slot(int, str, "QVariantList", result="QVariant")
    def put(self, page, kind, points):
        """Something was measured: {"name", "text", "crossed"} once on the
        page, {"ask": True} if the scale has to be given first, or None."""
        places = self._points(page, points)
        if self._order(DISTANCE if kind == KNOWN else kind, page, places, measures.PAPER) is None:
            return None  # a slip of the finger
        scale = None if kind == KNOWN else self._scale(page, places[0])
        if scale is None:
            self._pending = (kind, page, places)
            return {"ask": True}
        return self._put(kind, page, places, scale)

    def _put(self, kind, page, places, scale):
        order = self._order(kind, page, places, scale)
        if order is None or not self.marks._do(order):
            return None
        print(f"Medida en la página {page + 1}: {order.text}", flush=True)
        return {"name": order.name, "text": order.text, "crossed": kind == AREA and measures.crossed(order.points)}

    @Slot(int, float, float, result=str)
    def numberAt(self, page, fx, fy):
        """The measure whose number is touched: a corner can start anywhere else."""
        wide, high = self._size(page)
        for one in reversed(self._measures(page)):
            if one.removable and one.measure.label and _inside((fx * wide, fy * high), one.measure.label):
                return one.name
        return ""

    # ---- The scale. ----
    @Slot(int, result=str)
    def scaleOf(self, page):
        scale = self._scale(page) if 0 <= page < self.reader.pageCount else None
        return "" if scale is None or scale.on_paper else scale.title(self.comma)

    @Slot()
    def drop(self):
        """The scale was not given: what waited for it is let go."""
        self._pending = None

    def _length(self):
        if self._pending is None or self._pending[0] == AREA:
            return 0.0
        return measures.length_of(self._pending[2])

    @Slot(int, result="QVariantMap")
    def asking(self, page):
        """What the panel of the scale starts from."""
        if self._pending is not None:
            page = self._pending[1]
        now = self._scale(page, self._pending[2][0] if self._pending else None)
        size = self._size(page)
        sides = [measures.number_text(side * 2.54 / 72, 1, self.comma) for side in size]
        unit = self._last.get("unit", "m")
        start = {"ratio": self._last.get("ratio", "1:50"), "unit": unit if unit in measures.UNITS else "m",
                 "decimals": self._last.get("decimals", 2), "everyPage": bool(self._last.get("everyPage", False))}
        if now is not None and not now.on_paper:
            start |= {"ratio": now.title(self.comma), "unit": now.unit, "decimals": now.decimals}
        return start | {
            "page": page, "way": KNOWN if self._pending and self._pending[0] == KNOWN else
            "none" if now is not None and now.on_paper else "written",
            "paper": f"{sides[0]} × {sides[1]} cm", "paperName": known_paper(*size), "long": self._length() > 0,
            "measures": any(self._measures(number) for number in range(self.reader.pageCount))}

    @Slot(str, result=int)
    def usualDecimals(self, unit):
        return measures.UNITS[unit][1]

    def _chosen(self, wanted):
        """The scale the panel says, or None if it cannot be one."""
        unit, decimals = wanted["unit"], int(wanted["decimals"])
        try:
            if wanted["way"] == "none":
                return measures.PAPER
            if wanted["way"] == "written":
                ratio = measures.read_ratio(wanted["ratio"])
            else:
                real = measures.read_number(wanted["real"])
                ratio = measures.scale_from_known(self._length(), real, wanted["realUnit"]).ratio if real else None
            return measures.new_scale(ratio, unit, decimals) if ratio else None
        except ValueError:
            return None

    @Slot("QVariantMap", result="QVariantMap")
    def preview(self, wanted):
        """{"title": "1:50", "one": what 1 cm of the paper is, "measured": what
        waits}; empty if it is not a scale."""
        scale = self._chosen(wanted)
        if scale is None:
            return {}
        one = measures.number_text(scale.length(72 / 2.54), max(scale.decimals, 1), self.comma)
        length = self._length()
        return {"title": scale.title(self.comma), "one": f"{one} {scale.unit}",
                "measured": measures.amount_text(DISTANCE, scale.length(length), scale, self.comma) if length else ""}

    @Slot("QVariantMap", result="QVariantMap")
    def use(self, wanted):
        """The scale was given: it goes to the page (or to all of them), and
        what waited for it, too. {"ok": bool, "put": as ``put`` or None}."""
        scale = self._chosen(wanted)
        if scale is None:
            return {"ok": False}
        pending, self._pending = self._pending, None
        page = pending[1] if pending else int(wanted["page"])
        every = bool(wanted["everyPage"]) and self.reader.pageCount > 1
        pages = tuple(range(self.reader.pageCount)) if every else (page,)
        if every or self._scale(page, pending[2][0] if pending else None) != scale:
            order = measures.SetScale(pages, scale, bool(wanted["remeasure"]), self.comma)
            with self.marks.lock:
                order = order.prepared(self.marks.document)  # what there was, for Deshacer
            if not self.marks._do(order):
                return {"ok": False}
        if wanted["way"] != "none":
            self._keep(ratio=scale.title(self.comma), unit=scale.unit, decimals=scale.decimals, everyPage=bool(wanted["everyPage"]))
        print(f"Escala: {scale.title(self.comma)}, {scale.unit}", flush=True)
        return {"ok": True, "put": self._put(*pending, scale) if pending and pending[0] != KNOWN else None}

    # ---- The list. ----
    def _all(self):
        return [one for page in range(self.reader.pageCount) for one in self._measures(page)]

    @Slot(result="QVariantList")
    def rows(self):
        return [{"page": one.page, "name": one.name, "kind": one.measure.kind, "title": one.measure.title, "text": one.measure.text,
                 "around": one.measure.around_text if one.measure.kind == AREA else "", "ours": one.measure.ours and one.removable,
                 "top": max(0.0, one.rect[1] / self._size(one.page)[1])} for one in self._all()]

    @Slot(result="QVariantMap")
    def totals(self):
        return measures.totals([one.measure for one in self._all()])

    def _own(self, page, name):
        one = next((one for one in self._measures(page) if one.name == name), None)
        order = one.order() if one is not None else None
        return order if isinstance(order, measures.AddMeasure) else None

    @Slot(int, str, str, result=bool)
    def rename(self, page, name, title):
        order, title = self._own(page, name), measures.tidy_title(title)
        if order is None or title == order.title:
            return order is not None
        return self.marks._do(Replace(order, replace(order, title=title)))

    @Slot(int, str, float, result=bool)
    def grow(self, page, name, times):
        """The number bigger or smaller; the next ones are written like it."""
        order = self._own(page, name)
        change = arrange.with_number_sized(order, times) if order is not None else None
        if change is None or not self.marks._do(change):
            return False
        usual = measures.text_size_for(self._size(page))
        self._keep(times=max(MIN_TIMES, min(MAX_TIMES, change.new.size / usual)))
        return True

    @Slot("QVariantList", "QVariantMap")
    def copyList(self, heads, kinds):
        """The list as rows and columns: pasted in a spreadsheet it is a table."""
        def plain(value, reading):
            text = f"{value:.{reading.scale.decimals}f}"
            return text.replace(".", ",") if self.comma else text

        rows = [heads]
        for one in self._all():
            it = one.measure
            area = it.kind == AREA
            rows.append([str(one.page + 1), kinds[it.kind], it.title, plain(it.value, it),
                         it.scale.unit + (measures.SQUARED if area else ""), plain(it.around, it) if area else ""])
        QGuiApplication.clipboard().setText("\n".join("\t".join(map(str, row)) for row in rows))


