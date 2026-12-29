"""Shapes, and what is already on the page held in the hand: the phone's side.

A shape (an arrow, a box, a cloud…) goes on the PDF with the desktop program's
own orders (``app.core.drawing``); moving, making bigger, copying and changing
the look of what is there, with ``app.core.arrange``. The same result, then,
as on the computer.

``hold`` takes something of the page in the hand: the screen shows its handles.
``drag`` says how it would be with a handle (or all of it) taken somewhere
else, without touching the PDF, as often as the finger moves; ``drop`` makes it
so. As in anotar.py, the screen speaks in fractions of the page.
"""

import math

from PySide6.QtCore import QObject, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from anotar import COLORS, PEN_COLORS, to_color
from comentarios import about
from app.core import arrange, pictures
from app.core.annotation_list import color_key
from app.core.callouts import head, leader
from app.core.commands import HIGHLIGHT, CommandError, new_name
from app.core.drawing import (ARROW, BRACE, CLOSED_PATHS, CLOUD, DOUBLE_ARROW, ELBOW, LINE, LINE_SHAPES,
                              MEASURES, MIN_SHAPE, OVAL, PATH_SHAPES, SHAPES, cloud_outline, frame_corners, new_path,
                              new_shape, page_drawings, shape_points)
from app.core.measures import AddMeasure
from app.core.notes import CALLOUT, NOTE, TEXT_BOX, AddTextBox, Replace, page_notes
from app.core.zone_marks import MarkZone

ZONE = "zone"       # highlighting where there is no text to select
ALL = -1            # drag: the whole of it, not a handle
NEW_CORNER = 1000   # drag: from here on, the middle of a side (a corner is born there)
STRAIGHT = math.radians(5)  # a line this near level or upright is meant to be so
EVEN = 0.07         # and a frame this near square, a square


def settled(kind, start, end):
    """Where the finger's ``end`` goes: a line almost level is level, a frame
    almost square is square (a finger cannot do it better)."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    if kind in (LINE, ARROW, DOUBLE_ARROW):
        angle = math.atan2(dy, dx)
        if abs(math.sin(angle)) < math.sin(STRAIGHT):
            return (end[0], start[1])
        if abs(math.cos(angle)) < math.sin(STRAIGHT):
            return (start[0], end[1])
    elif kind not in (ELBOW, BRACE) and dx and dy and abs(abs(dx) - abs(dy)) < EVEN * max(abs(dx), abs(dy)):
        return (end[0], start[1] + math.copysign(dx, dy))
    return end


def _arrow_head(tip, back, width):
    """The two strokes of an arrow, as the PDF engine draws them."""
    angle, leg = math.atan2(back[1] - tip[1], back[0] - tip[0]), 9 * max(1.0, width)
    return [[tip[0] + leg * math.cos(angle + turn), tip[1] + leg * math.sin(angle + turn)]
            for turn in (-math.pi / 6, math.pi / 6)]


def lines_of(kind, points, width):
    """The lines a shape is drawn with, to show it while the finger moves."""
    if kind in PATH_SHAPES or kind in MEASURES:
        corners = cloud_outline(points, width) if kind == CLOUD else list(points)
        closed = kind in CLOSED_PATHS and len(corners) > 2
        return [[*map(list, corners), *([list(corners[0])] if closed else [])]]
    start, end = points
    if kind == OVAL:
        x, y, a, b = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2,
                      (end[0] - start[0]) / 2, (end[1] - start[1]) / 2)
        return [[[x + a * math.cos(i * math.pi / 24), y + b * math.sin(i * math.pi / 24)] for i in range(49)]]
    corners = [list(p) for p in shape_points(kind, start, end)]
    if kind not in (*LINE_SHAPES, BRACE):
        return [[*corners, corners[0]]]
    lines = [corners]
    if kind in (ARROW, DOUBLE_ARROW, ELBOW) and math.dist(corners[-2], corners[-1]) > 0.01:
        left, right = _arrow_head(corners[-1], corners[-2], width)
        lines.append([left, corners[-1], right])
    if kind == DOUBLE_ARROW and math.dist(corners[0], corners[1]) > 0.01:
        left, right = _arrow_head(corners[0], corners[1], width)
        lines.append([left, corners[0], right])
    return lines


class Pieces(QObject):
    """Putting shapes; taking, moving and changing what is on the page."""

    def __init__(self, marks):
        super().__init__()
        self.marks = marks
        self._order = None   # what is held, as it is on the page
        self._size = (1.0, 1.0)
        self._change = None  # what the finger is making of it
        self.snapper = None  # medir.py: where a corner of a measure sticks

    # ---- Putting shapes. ----
    @Slot(str, float, float, float, float, float, float, result="QVariantList")
    def outline(self, kind, x0, y0, x1, y1, width, scale):
        """A shape from one place of the window to another, as lines of the
        window. ``width`` in points; ``scale``, how big a point is there."""
        start, end = (x0 / scale, y0 / scale), (x1 / scale, y1 / scale)
        if kind == CALLOUT:  # the arrow goes from where the finger went down to the text
            line = leader((end[0], end[1] - 8, end[0] + 60, end[1] + 8), start)
            lines = [line, head(line, width)] if line else []
            return [[[x * scale, y * scale] for x, y in one] for one in lines]
        if kind == ZONE:
            return [[[x, y] for x, y in (*frame_corners((x0, y0), (x1, y1)), (min(x0, x1), min(y0, y1)))]]
        end = settled(kind, start, end)
        points = frame_corners(start, end) if kind in PATH_SHAPES else (start, end)
        return [[[x * scale, y * scale] for x, y in line] for line in lines_of(kind, points, width)]

    @Slot(int, str, "QVariantList", str, float, float, bool, bool, result=str)
    def put(self, page, kind, points, color, width, opacity, fill, dashed):
        """A shape on a page: from its first point to its last or, one of
        several corners, through all of them. Returns its name, or ""."""
        if kind not in SHAPES or not 0 <= page < self.marks.document.page_count or len(points) < 2:
            return ""
        places = [self.marks._point(page, float(p[0]), float(p[1])) for p in points]
        look = (to_color(color), width, opacity, fill, dashed)
        if kind in PATH_SHAPES:
            if len(places) == 2:  # a cloud, drawn from corner to corner
                if math.dist(*places) < MIN_SHAPE:
                    return ""
                places = frame_corners(places[0], settled(kind, *places))
            order = new_path(kind, page, places, *look)
        else:
            order = new_shape(kind, page, places[0], settled(kind, places[0], places[-1]), *look)
        if order is None or not self.marks._do(order):
            return ""
        print(f"Forma en la página {page + 1}: {kind}", flush=True)
        return order.name

    @Slot(int, float, float, float, float, str, result=bool)
    def markZone(self, page, x0, y0, x1, y1, color):
        """Highlights what the finger went over, with no text to select (a
        scanned page): the lines of writing under it, or its box."""
        if not 0 <= page < self.marks.document.page_count:
            return False
        order = MarkZone(HIGHLIGHT, page, self.marks._point(page, x0, y0), self.marks._point(page, x1, y1),
                         to_color(color))
        try:
            with self.marks.lock:
                order = order.prepared(self.marks.document)
        except CommandError as error:
            print(f"No se pudo: {error}", flush=True)
            return False
        if not self.marks._do(order):
            return False
        print(f"Zona resaltada en la página {page + 1}: {len(order.marks[0].rects)} líneas", flush=True)
        return True

    def putImage(self, page, picture, fx, fy, what, wide=1.0, high=1.0):
        """A picture centred on a place of a page, whole inside it. Returns its
        name, or ""."""
        if not 0 <= page < self.marks.document.page_count:
            return ""
        with self.marks.lock:
            rect = self.marks.document[page].rect
        size = (rect.width, rect.height)
        across, down = pictures.size_of_picture(picture)
        width = min(pictures.first_size(picture, size), wide * size[0], high * size[1] * across / max(1, down))
        x0, y0, x1, y1 = pictures.fitted(picture, fx * size[0], fy * size[1], width)
        dx = max(-x0, min(size[0] - x1, 0.0))
        dy = max(-y0, min(size[1] - y1, 0.0))
        order = pictures.AddPicture(page, (x0 + dx, y0 + dy, x1 + dx, y1 + dy), picture, new_name(), what,
                                    signs=False, image=True)
        if not self.marks._do(order):
            return ""
        print(f"Imagen en la página {page + 1}", flush=True)
        return order.name

    @Slot(result=bool)
    def turn(self):
        """What is held (a picture), a quarter turn to the right."""
        if not isinstance(self._order, pictures.AddPicture):
            return False
        return self.marks._do(Replace(self._order, pictures.quarter_turned(self._order, self._size)))

    # ---- What is on the page, in the hand. ----
    def _find(self, page, name):
        marks = self.marks
        if not name or not 0 <= page < marks.document.page_count:
            return None
        with marks.lock:
            return next((one for one in (*page_notes(marks.document, page), *page_drawings(marks.document, page))
                         if one.name == name), None)

    @Slot(int, str, result="QVariant")
    def hold(self, page, name):
        """Takes something of a page: what it is, where, its handles and what
        can be done with it. None if it is not there."""
        self._order = self._change = None
        item = self._find(page, name)
        if item is None or not item.removable:
            return None
        order = item.order()
        with self.marks.lock:
            rect = self.marks.document[page].rect
        self._size = (rect.width, rect.height)
        self._order = order
        look = arrange.look_of(order)
        if item.kind == TEXT_BOX and isinstance(order, AddTextBox):
            look = {"arrow": order.tip is not None} | ({"width": order.line_width} if order.tip is not None else {})
        colors = []
        if arrange.can_recolor(order):
            colors = COLORS if item.kind == HIGHLIGHT else PEN_COLORS
        color = arrange.color_of(order)
        rects = getattr(item, "rects", ()) or (item.rect,)
        return self._shape_of(order) | {
            "page": page, "name": name, "kind": item.kind, "text": getattr(item, "text", ""),
            "editable": item.kind in (NOTE, TEXT_BOX) and hasattr(order, "text"), "movable": arrange.can_move(order),
            "rects": self.marks._fractions(page, rects),
            "color": color_key(color) if color else "", "colors": colors, "look": look,
            "turns": isinstance(order, pictures.AddPicture)} | about(item)

    def _shape_of(self, order):
        """Where something is and how it is drawn, in fractions of the page."""
        wide, high = self._size

        def small(points):
            return [[x / wide, y / high] for x, y in points]

        lines, kind = [], getattr(order, "kind", "")
        if hasattr(order, "strokes"):
            lines = order.strokes
        elif kind in SHAPES and kind not in PATH_SHAPES:
            lines = lines_of(kind, (order.start, order.end), order.width)
        elif kind in PATH_SHAPES or kind in MEASURES:
            lines = lines_of(kind, order.points, order.width)
        elif isinstance(order, AddTextBox) and order.tip is not None:
            x0, y0, x1, y1 = arrange.bounds(order, wide)
            line = leader((x0, y0, x1, y1), order.tip)
            lines = [line, head(line, order.line_width)] if line else []
        movable = arrange.can_move(order)
        measures = {"measure": order.text} if isinstance(order, AddMeasure) else {}
        x0, y0, x1, y1 = arrange.bounds(order, wide)
        return {"box": [x0 / wide, y0 / high, x1 / wide, y1 / high], "lines": [small(line) for line in lines],
                "handles": small(arrange.handles(order, wide)) if movable else [],
                "middles": small(arrange.side_middles(order)) if movable else [],
                "framed": not (kind in LINE_SHAPES or arrange.corner_by_corner(order))} | measures

    @Slot(int, float, float, float, float, result="QVariant")
    def drag(self, handle, from_x, from_y, x, y):
        """How what is held would be with one of its handles (or all of it:
        -1; or the middle of a side: 1000 and on) taken from one place to
        another. The PDF is as it was until ``drop``."""
        if self._order is None:
            return None
        order, size = self._order, self._size
        dx, dy = (x - from_x) * size[0], (y - from_y) * size[1]
        if handle == ALL:
            change = arrange.moved(order, dx, dy, size)
        else:
            corner = handle - NEW_CORNER
            grips = arrange.handles(order, size[0]) if corner < 0 else arrange.side_middles(order)
            at = handle if corner < 0 else corner
            if not 0 <= at < len(grips):
                return None
            point = (grips[at][0] + dx, grips[at][1] + dy)
            if corner >= 0:
                change = arrange.with_corner(order, corner, point, size)
            else:
                if isinstance(order, AddMeasure) and self.snapper is not None:
                    point = self.snapper(order.page, point, order.name)[0]
                elif getattr(order, "kind", "") in LINE_SHAPES:
                    point = settled(order.kind, grips[1 - at], point)
                change = arrange.resized(order, at, point, size)
        self._change = change
        return self._shape_of(change.new if change is not None else order)

    @Slot(result=bool)
    def drop(self):
        """What the finger was making goes to the page."""
        change, self._change = self._change, None
        if change is None or not self.marks._do(change):
            return False
        print(f"Movido en la página {change.new.page + 1}", flush=True)
        return True

    @Slot(int, result=bool)
    def removeCorner(self, corner):
        change = arrange.without_corner(self._order, corner) if self._order is not None else None
        return change is not None and self.marks._do(change)

    @Slot(str, "QVariant", result=bool)
    def restyle(self, name, value):
        """Another thickness, opacity… for what is held (see ``arrange.look_of``)."""
        order = self._order
        if isinstance(order, AddTextBox) and name == "width":
            name = "line_width"
        if isinstance(order, AddTextBox) and name == "arrow":
            change = arrange.with_arrow_changed(order, self._size) if value != (order.tip is not None) else None
        elif order is None or name not in arrange.look_of(order):
            return False
        else:
            change = arrange.with_look(order, self._size, **{name: value})
        if change is None:
            return True
        if not self.marks._do(change):
            return False
        print(f"Aspecto cambiado: {name} {value}", flush=True)
        return True

    @Slot(str, result=bool)
    def recolor(self, color):
        if self._order is None or not arrange.can_recolor(self._order):
            return False
        change = arrange.recolored(self._order, to_color(color))
        if change is not None and not self.marks._do(change):
            return False
        print(f"Color cambiado en la página {self._order_page() + 1}: {color}", flush=True)
        return True

    def _order_page(self):
        return self._order.pages()[0]

    @Slot(result=str)
    def duplicate(self):
        """A copy next to it. Returns its name, or ""."""
        if self._order is None:
            return ""
        copy = arrange.copy_of(self._order, self._order_page(), self._size)
        if copy is None or not self.marks._do(copy):
            return ""
        print("Duplicado", flush=True)
        return copy.name
