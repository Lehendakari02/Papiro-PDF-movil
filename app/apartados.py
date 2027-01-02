"""«Cambiar el índice»: the document's own sections put, renamed, moved and
taken away, with the desktop program's orders (``app.core.outline_orders``)."""

from PySide6.QtCore import QObject, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core.commands import CommandError
from app.core.outline import read_outline
from app.core.outline_orders import AddSection, ChangeSection, MoveSection, RemoveSection, place_for, places_near

STEPS = ("up", "down", "in", "out")


class Contents(QObject):
    def __init__(self, marks):
        super().__init__()
        self.marks = marks

    def _entries(self):
        with self.marks.lock:
            return read_outline(self.marks.document)

    def _do(self, order, what):
        try:
            if hasattr(order, "prepared"):
                with self.marks.lock:
                    order = order.prepared(self.marks.document)
        except CommandError as error:
            print(f"No se pudo: {error}", flush=True)
            return False
        if not self.marks._do(order):
            return False
        print(f"Índice cambiado: {what}", flush=True)
        return True

    @Slot(result="QVariantList")
    def sections(self):
        """All of them, with where each one can be moved one step («can»):
        also those that lead nowhere, which are not in the list to read."""
        entries = self._entries()
        return [{"level": e.level, "title": e.title, "page": e.page, "place": list(e.place),
                 "can": [step for step in STEPS if step in places_near(entries, e.place)]}
                for e in entries if e.place and not e.group and not e.bookmark]

    def _point(self, page, fy):
        return self.marks._point(page, 0.0, fy)[1]

    @Slot(int, float, str, result=bool)
    def add(self, page, fy, title):
        """A section that leads to a height of a page (a fraction), in its place."""
        title = title.strip()
        if not title or not 0 <= page < self.marks.document.page_count:
            return False
        top = self._point(page, fy)
        return self._do(AddSection(place_for(self._entries(), page, top), title, page, top), "puesto")

    @Slot("QVariantList", str, str, result=bool)
    def rename(self, place, title, new):
        new = new.strip()
        if not new or new == title:
            return False
        return self._do(ChangeSection(tuple(int(n) for n in place), title, new), "nombre")

    @Slot("QVariantList", str, int, float, result=bool)
    def lead(self, place, title, page, fy):
        """It leads now to the page being read."""
        return self._do(ChangeSection(tuple(int(n) for n in place), title, page=page, top=self._point(page, fy)), "destino")

    @Slot("QVariantList", str, str, result="QVariantList")
    def move(self, place, title, step):
        """One step up, down, inside the one before or out of the one that
        holds it. Returns its new place (empty: it cannot)."""
        place = tuple(int(n) for n in place)
        target = places_near(self._entries(), place).get(step)
        if target is None or not self._do(MoveSection(place, target, title), step):
            return []
        return list(target)

    @Slot("QVariantList", str, result=bool)
    def remove(self, place, title):
        """With those inside it; the pages stay."""
        return self._do(RemoveSection(tuple(int(n) for n in place), title), "quitado")
