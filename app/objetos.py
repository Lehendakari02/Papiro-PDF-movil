"""«Imágenes y líneas»: what the page itself draws (its pictures, the lines
and boxes of its tables), held in the hand like anything put with Papiro.

The changes are the desktop program's (``app.core.page_images`` and
``app.core.page_shapes``). Here is the phone's side: what is under the finger,
and the same ``hold`` / ``drag`` / ``drop`` as piezas.py, so the frame with its
handles is the same one. A page is read apart, the first time it is touched:
a plan can take a while.
"""

import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from anotar import PEN_COLORS, to_color
from app.core import page_images as images
from app.core import page_shapes as shapes
from app.core.annotation_list import color_key
from app.core.commands import CommandError

IMAGE, SHAPE = "image", "shape"
WHOLE = 0.8       # of the page: a picture this big is its background, the last one to be taken
SAME = 1.5        # points: how near its place a thing must be to be the same one
SLIDE, CORNERS = -1, 4
PALE = 0.85       # the fill given to a box that has none: its line's colour, this much lighter


def _far(one, other):
    return max(abs(a - b) for a, b in zip(one, other, strict=True))


def _inside(box, x, y, room=0.0):
    return box[0] - room <= x <= box[2] + room and box[1] - room <= y <= box[3] + room


class Things(QObject):
    """The pictures, lines and boxes of the open PDF's pages."""

    # A page has been read: where its pictures are (fractions) and whether it
    # draws too much to pick its lines one by one (a map, a plan).
    found = Signal(int, "QVariantList", bool)
    _read = Signal(int, object, object, int)

    def __init__(self, marks):
        super().__init__()
        self.marks = marks
        self._known = {}     # page -> (its pictures, its shapes or None)
        self._times = {}     # page -> how many times it has changed
        self._asked = set()
        self._apart = None
        self._page = -1      # what is held: its page, which kind, and the thing or things
        self._kind = ""
        self._held = ()
        self._whole = False  # with everything that touches it
        self._cropping = False
        self._next = None    # where the finger is taking it (a box, as seen)
        self._read.connect(self._came)
        marks.pageChanged.connect(self._page_changed)
        marks.pagesChanged.connect(self._pages_changed)

    # ---- What a page has. ----
    def _look(self, page):
        with self.marks.lock:
            document = self.marks.document
            return images.page_images(document, page), shapes.page_shapes(document, page)

    @Slot(int, result=bool)
    def known(self, page):
        return page in self._known

    @Slot(int)
    def ask(self, page):
        """Reads a page apart; it comes with ``found``."""
        if page in self._known:
            self._tell(page)
        elif page not in self._asked and 0 <= page < self.marks.document.page_count:
            self._asked.add(page)
            if self._apart is None:
                self._apart = ThreadPoolExecutor(1, thread_name_prefix="objetos")
            self._apart.submit(self._read_page, page, self._times.get(page, 0))

    def _read_page(self, page, times):
        started = time.perf_counter()
        try:
            pictures, lines = self._look(page)
        except Exception as error:  # a page made in a way nobody thought of has nothing to take
            print(f"No se pudo leer lo que dibuja la página {page + 1}: {error!r}", flush=True)
            pictures, lines = [], []
        print(f"Objetos de la página {page + 1}: {len(pictures)} imágenes, "
              f"{'demasiadas' if lines is None else len(lines)} líneas, en {time.perf_counter() - started:.2f} s", flush=True)
        self._read.emit(page, pictures, lines, times)

    def _came(self, page, pictures, lines, times):
        self._asked.discard(page)
        if times != self._times.get(page, 0):  # it changed meanwhile
            self.ask(page)
            return
        self._known[page] = (pictures, lines)
        self._tell(page)

    def _tell(self, page):
        pictures, lines = self._known[page]
        self.found.emit(page, self.marks._fractions(page, [one.box for one in pictures]), lines is None)

    def _pages_changed(self, _places):
        for page in {*self._known, *self._asked, *self._times}:
            self._page_changed(page)

    def _page_changed(self, page):
        self._times[page] = self._times.get(page, 0) + 1
        self._known.pop(page, None)

    def _now(self, page):
        """What the page has at this moment, read here if it changed."""
        if page not in self._known:
            self._known[page] = self._look(page)
            self._tell(page)
        return self._known[page]

    # ---- In the hand. ----
    def _size(self):
        with self.marks.lock:
            rect = self.marks.document[self._page].rect
        return rect.width, rect.height

    def _drop_it(self):
        self._page, self._kind, self._held = -1, "", ()
        self._whole = self._cropping = False
        self._next = None

    @Slot(int, float, float, float, result="QVariant")
    def take(self, page, fx, fy, reach):
        """What is under the finger (``reach``, in points, is as far as it
        still touches a line), or None."""
        self._drop_it()
        if page not in self._known:
            return None
        x, y = self.marks._point(page, fx, fy)
        pictures, lines = self._known[page]
        self._page = page
        width, height = self._size()
        under = [one for one in pictures if _inside(one.box, x, y)]
        under.sort(key=lambda one: ((one.box[2] - one.box[0]) * (one.box[3] - one.box[1]), -one.index))
        picture = under[0] if under else None
        background = picture is not None and (
            (picture.box[2] - picture.box[0]) * (picture.box[3] - picture.box[1]) > WHOLE * width * height)
        drawn = shapes.shapes_at(lines or (), x, y, reach) if picture is None or background else []
        if drawn:
            self._kind, self._held = SHAPE, tuple(shapes.whole_line(lines, drawn[0]))
        elif picture is not None:
            self._kind, self._held = IMAGE, (picture,)
        else:
            self._page = -1
            return None
        print(f"Cogido en la página {page + 1}: {self._kind}, {len(self._held)}", flush=True)
        return self._told()

    @Slot(result="QVariant")
    def joined(self):
        """With everything that touches it: a whole table."""
        if self._kind != SHAPE:
            return None
        lines = self._now(self._page)[1] or []
        self._held = tuple(shapes.all_joined(lines, self._held[0]))
        self._whole = True
        print(f"Cogido entero: {len(self._held)}", flush=True)
        return self._told()

    @Slot(result="QVariant")
    def crop(self):
        """From now on (or no more) the handles cut the picture."""
        if self._kind != IMAGE:
            return None
        self._cropping = not self._cropping
        return self._told()

    def _box(self):
        return self._held[0].box if self._kind == IMAGE else shapes.around(self._held)

    def _look_of(self):
        """The colour, the thickness and the fill there is."""
        one = self._held[0]
        if one.rule:
            x0, y0, x1, y1 = one.box
            return one.fill, {"width": round(x1 - x0 if one.upright else y1 - y0, 2)}
        look = {"width": round(one.width, 2)} if one.stroked else {}
        if one.kind != shapes.LINE and one.stroked:
            look["fill"] = one.filled
        return one.color, look

    def _told(self):
        """What the screen needs to show it held, as piezas.py says it."""
        color, look, colors = None, {}, []
        if self._kind == SHAPE:
            color, look = self._look_of()
            colors = PEN_COLORS
        joins = self._kind == SHAPE and not self._whole and len(
            shapes.all_joined(self._known[self._page][1] or [], self._held[0])) > len(self._held)
        return self._shape(self._box()) | {
            "page": self._page, "name": "", "thing": self._kind, "kind": "picture" if self._kind == IMAGE else "box",
            "text": "", "editable": False, "sayable": False, "comment": "", "answers": 0, "movable": True,
            "rects": self.marks._fractions(self._page, (self._box(),)),
            "color": color_key(color) if color else "", "colors": colors, "look": look,
            "turns": self._kind == IMAGE and not self._cropping, "joins": joins, "cropping": self._cropping}

    def _flat(self):
        """Which way what is held is a line: "x" (level), "y" (upright) or ""."""
        if self._kind != SHAPE or any(one.kind != shapes.LINE or one.slanted for one in self._held):
            return ""
        ways = {one.upright for one in self._held}
        return "" if len(ways) > 1 else "y" if ways.pop() else "x"

    def _grips(self, box):
        x0, y0, x1, y1 = box
        flat = self._flat()
        if flat and len(self._held) and not self._whole:  # a line, by its two ends
            return [(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)] if flat == "x" else [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)]
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def _shape(self, box):
        wide, high = self._size()
        x0, y0, x1, y1 = box
        grips = self._grips(box)
        return {"box": [x0 / wide, y0 / high, x1 / wide, y1 / high], "lines": [], "middles": [],
                "handles": [[x / wide, y / high] for x, y in grips], "framed": len(grips) == CORNERS}

    @Slot(int, float, float, float, float, result="QVariant")
    def drag(self, handle, from_x, from_y, x, y):
        """How it would be with a handle (or all of it: -1) taken from one
        place to another. The PDF is as it was until ``drop``."""
        if not self._held:
            return None
        size = self._size()
        dx, dy = (x - from_x) * size[0], (y - from_y) * size[1]
        box = self._box()
        if handle == SLIDE:
            if self._cropping:  # the window goes over the picture, which stays
                whole = self._held[0].whole or box
                dx = max(whole[0] - box[0], min(whole[2] - box[2], dx))
                dy = max(whole[1] - box[1], min(whole[3] - box[3], dy))
                self._next = (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)
            else:
                self._next = images.moved_box(box, dx, dy, size)
            return self._shape(self._next)
        grips = self._grips(box)
        if not 0 <= handle < len(grips):
            return None
        point = (max(0.0, min(size[0], grips[handle][0] + dx)), max(0.0, min(size[1], grips[handle][1] + dy)))
        x0, y0, x1, y1 = box
        least = images.SMALLEST
        if len(grips) == 2:  # the end of a line, along it
            if self._flat() == "x":
                x0, x1 = (min(point[0], x1 - least), x1) if handle == 0 else (x0, max(point[0], x0 + least))
            else:
                y0, y1 = (min(point[1], y1 - least), y1) if handle == 0 else (y0, max(point[1], y0 + least))
            self._next = (x0, y0, x1, y1)
        elif self._cropping or self._kind == SHAPE:
            left, top = handle in (0, 3), handle in (0, 1)
            px, py = point
            if self._cropping:
                whole = self._held[0].whole or box
                px, py = max(whole[0], min(whole[2], px)), max(whole[1], min(whole[3], py))
            self._next = (min(px, x1 - least) if left else x0, min(py, y1 - least) if top else y0,
                          x1 if left else max(px, x0 + least), y1 if top else max(py, y0 + least))
        else:  # a picture keeps its shape
            fixed = grips[(handle + 2) % CORNERS]
            self._next = images.resized_box(box, fixed, point, size)
        return self._shape(self._next)

    @Slot(result=bool)
    def drop(self):
        """What the finger was making goes to the page."""
        box, self._next = self._next, None
        if box is None or not self._held:
            return False
        if self._kind == SHAPE:
            order = shapes.place_shapes(self._page, self._held, box)
        elif self._cropping:
            order = images.crop_image(self._held[0], self._page, box)
        else:
            order = images.move_image(self._held[0], self._page, box)
        if self._kind == SHAPE and order is not None:
            sx, _b, _c, sy, e, f = shapes._stretch(self._box(), box)
            places = [(one.box[0] * sx + e, one.box[1] * sy + f, one.box[2] * sx + e, one.box[3] * sy + f) for one in self._held]
        else:
            places = [box]
        return self._carry_out(order, "Recortado" if self._cropping else "Movido", places)

    def _do(self, order):
        """``order`` with what it needs to be undone, made."""
        try:
            with self.marks.lock:
                order = order.prepared(self.marks.document)
        except CommandError as error:
            print(f"No se pudo: {error}", flush=True)
            return False
        return self.marks._do(order)

    def _carry_out(self, order, what, places, last=True):
        """Makes the change and finds the same thing in the page as it is now:
        its number may be another. ``places``: where each one should be."""
        if order is None or not self._do(order):
            return False
        print(f"{what} en la página {self._page + 1}: {self._kind}", flush=True)
        self._find(places, last)
        return True

    def _find(self, places, last=True):
        pictures, lines = self._now(self._page)
        there = pictures if self._kind == IMAGE else lines or []
        found = []
        for place in places:
            near = [one for one in there if one not in found and _far(one.box, place) < SAME
                    and (self._kind == IMAGE or one.kind == self._held[0].kind or len(places) > 1)]
            if near:
                # Several in the same place: the one on top, or the one under them all.
                best = min(_far(one.box, place) for one in near)
                near = [one for one in near if _far(one.box, place) < best + 0.1]
                found.append(near[-1 if last else 0])
        if found:
            self._held = tuple(found)
        else:
            self._held = ()

    @Slot(result="QVariant")
    def again(self):
        """What is held, as it is now (after a change, or Deshacer); None if it
        is not there any more."""
        if not self._held or not 0 <= self._page < self.marks.document.page_count:
            self._drop_it()
            return None
        self._find([one.box for one in self._held])
        if not self._held:
            self._drop_it()
            return None
        return self._told()

    # ---- What can be done with it. ----
    @Slot(result=bool)
    def remove(self):
        if not self._held:
            return False
        order = images.remove_image(self._held[0], self._page) if self._kind == IMAGE \
            else shapes.remove_shapes(self._page, self._held)
        done = self._do(order)
        if done:
            print(f"Quitado de la página {self._page + 1}: {self._kind}", flush=True)
            self._drop_it()
        return done

    @Slot(str, result=bool)
    def turn(self, how):
        """A quarter turn to the right ("right") or as in a mirror ("mirror")."""
        if self._kind != IMAGE or how not in (images.RIGHT, images.MIRROR):
            return False
        order, box = images.turn_image(self._held[0], self._page, how, self._size())
        return self._carry_out(order, "Girado" if how == images.RIGHT else "Espejo", [box])

    @Slot(bool, result=bool)
    def order(self, front):
        """Over everything else of its page, or under it."""
        if self._kind != IMAGE:
            return False
        order = images.order_image(self._held[0], self._page, images.FRONT if front else images.BACK)
        return self._carry_out(order, "Delante" if front else "Detrás", [self._box()], last=front)

    def swap(self, picture):
        """Another picture in its place, whole inside it."""
        if self._kind != IMAGE or not self._held:
            return False
        before = self._held[0]
        if not self._do(images.swap_image(before, self._page, picture)):
            return False
        print(f"Cambiado en la página {self._page + 1}: {self._kind}", flush=True)
        pictures = self._now(self._page)[0]
        x, y = (before.box[0] + before.box[2]) / 2, (before.box[1] + before.box[3]) / 2
        near = [one for one in pictures if abs((one.box[0] + one.box[2]) / 2 - x) < SAME
                and abs((one.box[1] + one.box[3]) / 2 - y) < SAME]
        self._held = tuple(sorted(near, key=lambda one: abs(one.index - before.index))[:1])
        return True

    @Slot(str, result=bool)
    def recolor(self, color):
        if self._kind != SHAPE:
            return False
        one, ink = self._held[0], to_color(color)
        line = ink if one.stroked else None
        return self._carry_out(shapes.paint_shapes(self._page, self._held, line, None if one.stroked else ink),
                               f"Color {color}", [each.box for each in self._held])

    @Slot(str, "QVariant", result=bool)
    def restyle(self, name, value):
        if self._kind != SHAPE:
            return False
        places = [one.box for one in self._held]
        if name == "width":
            places = [self._as_wide(one, float(value)) for one in self._held]
            order = shapes.paint_shapes(self._page, self._held, width=float(value))
        elif name == "fill":
            ink = self._held[0].line or (0.0, 0.0, 0.0)
            pale = tuple(part + (1 - part) * PALE for part in ink)
            order = shapes.paint_shapes(self._page, self._held, fill=pale if value else shapes.NONE)
        else:
            return False
        return self._carry_out(order, f"Aspecto {name}", places)

    @staticmethod
    def _as_wide(one, width):
        if not one.rule:
            return one.box
        x0, y0, x1, y1 = one.box
        if one.upright:
            return ((x0 + x1 - width) / 2, y0, (x0 + x1 + width) / 2, y1)
        return (x0, (y0 + y1 - width) / 2, x1, (y0 + y1 + width) / 2)
