"""Links on words of the page: to a web, an e-mail or a place of the document.

Written with the desktop program's orders (``app.core.link_orders``): standard
links, that any reader opens, with a blue line under the words.

``take`` gets hold of the words (and of the link they have, if any); then
``toAddress``, ``toPage`` or ``remove`` say what becomes of them.
"""

from PySide6.QtCore import QObject, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import link_orders
from app.core.commands import Together, new_name
from app.core.page_links import page_links
from app.core.selection import selection_rects

REACH = 6.0  # around a link, for a finger, in points


def _cross(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 1 and min(a[3], b[3]) - max(a[1], b[1]) > (b[3] - b[1]) / 3


class Links(QObject):
    def __init__(self, marks):
        super().__init__()
        self.marks = marks
        self._areas = []  # [(page, rectangles)]: the words
        self._old = []    # [(page, PageLink)]: the links there

    def _on(self, page):
        with self.marks.lock:
            return [link for link in page_links(self.marks.document, page) if link.parts]

    def _told(self):
        """What the words lead to now: {"has", "address", "page" (-1: none)}."""
        first = self._old[0][1] if self._old else None
        return {"has": first is not None, "address": first.address if first else "",
                "page": first.page if first else -1}

    @Slot(int, int, int, int, result="QVariantMap")
    def take(self, p0, c0, p1, c1):
        (p0, c0), (p1, c1) = self.marks._span(p0, c0, p1, c1)
        self._areas, self._old = [], []
        for page in range(p0, p1 + 1):
            text = self.marks._text(page)
            rects = selection_rects(text, c0 if page == p0 else 0, c1 if page == p1 else len(text))
            if not rects:
                continue
            rects = tuple(tuple(float(n) for n in rect) for rect in rects)
            self._areas.append((page, rects))
            seen = set()
            for link in self._on(page):  # one of several lines comes once for each
                if link.parts not in seen and any(_cross(part, r) for _x, part in link.parts for r in rects):
                    seen.add(link.parts)
                    self._old.append((page, link))
        return self._told()

    @Slot(int, float, float, result=bool)
    def takeAt(self, page, fx, fy):
        """The link under a finger, to change it."""
        x, y = self.marks._point(page, fx, fy)
        near = None
        for link in self._on(page):
            x0, y0, x1, y1 = link.rect
            away = max(x0 - x, x - x1, y0 - y, y - y1, 0)
            if away <= REACH and (near is None or away < near[0]):
                near = (away, link)
        self._areas, self._old = [], []
        if near is None:
            return False
        self._old = [(page, near[1])]
        self._areas = [(page, tuple(rect for _xref, rect in near[1].parts))]
        return True

    @Slot(result="QVariantMap")
    def now(self):
        return self._told()

    def _put(self, **where):
        gone = [link_orders.remove(page, link.parts) for page, link in self._old]
        new = [link_orders.AddPageLink(page, rects, new_name(), **where) for page, rects in self._areas] \
            if where else []
        orders = (*gone, *new)
        if not orders or not self.marks._do(orders[0] if len(orders) == 1 else Together(orders)):
            return False
        self._areas, self._old = [], []
        return True

    @Slot(str, result=bool)
    def valid(self, typed):
        return link_orders.address_written(typed) is not None

    @Slot(str, result=bool)
    def toAddress(self, typed):
        address = link_orders.address_written(typed)
        if address is None or not self._put(address=address):
            return False
        print(f"Enlace puesto: {address}", flush=True)
        return True

    @Slot(int, float, result=bool)
    def toPage(self, page, top):
        """To a page of the document, ``top`` (0 to 1) down it."""
        if not 0 <= page < self.marks.document.page_count:
            return False
        with self.marks.lock:
            height = self.marks.document[page].rect.height
        if not self._put(target_page=page, target_top=top * height):
            return False
        print(f"Enlace puesto: página {page + 1}", flush=True)
        return True

    @Slot(result=bool)
    def remove(self):
        if not self._old or not self._put():
            return False
        print("Enlace quitado", flush=True)
        return True
