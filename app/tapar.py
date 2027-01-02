"""Tapar datos: what is covered is taken out of the page for real.

Finding the personal data of the document (ID numbers, telephones, accounts…)
and covering are the desktop program's (``app.core.personal_data`` and
``app.core.redaction``). Here: looking for it apart, page by page, so the
screen goes on; and from places on the screen to places on the page.
"""

import contextlib
import time

from PySide6.QtCore import Property, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from fallos import Apart
from app.core import personal_data
from app.core.redaction import cover_areas
from app.core.search import PageText, read_page_text

ORDER = (personal_data.TEXT, *personal_data.KINDS)


def _read(document, number):
    try:
        return read_page_text(document[number])
    except Exception:  # a damaged page: the others go on
        return PageText()


class Covering(QObject):
    foundChanged = Signal()
    _seen = Signal(int, list, int, bool)

    def __init__(self, reader):
        super().__init__()
        self.reader = reader
        self.marks = reader.marks
        self._found = []
        self._looking = False
        self._images = 0     # pages without text: nothing can be found in them
        self._asked = 0      # number of the search: an old one stops by itself
        self._apart = Apart("tapar")
        self._seen.connect(self._all_seen)

    @Property("QVariantList", notify=foundChanged)
    def found(self):
        """What there is to cover, each thing once: {"kind", "text", "sure",
        "doubt", "around", "pages", "areas": [[page, [x0, y0, x1, y1]], …]}."""
        return self._found

    @Property(bool, notify=foundChanged)
    def looking(self):
        return self._looking

    @Property(int, notify=foundChanged)
    def imagePages(self):
        return self._images

    @Slot(str)
    def look(self, query):
        """The personal data and, with ``query``, those words too."""
        self._asked += 1
        self._looking = True
        self.foundChanged.emit()
        self._apart.submit(self._look, self._asked, query.strip())

    @Slot()
    def stop(self):
        self._asked += 1
        self._looking = False

    def _look(self, asked, query):
        started = time.perf_counter()
        groups, images = {}, 0
        number, before, text = 0, None, None
        while asked == self._asked:
            with self.marks.lock:  # let go between pages: the screen draws them
                document = self.marks.document
                count = document.page_count
                if number >= count:
                    break
                if text is None:
                    text = _read(document, number)
                following = _read(document, number + 1) if number + 1 < count else None
                hits = []
                with contextlib.suppress(Exception):  # a damaged page: the others go on
                    hits = personal_data.page_data(query, text, number, following, before, document[number])
                    images += not len(text) and bool(document[number].get_images())
                    for hit in hits:
                        key = (hit.kind, hit.value or hit.match, hit.doubt)
                        one = groups.setdefault(key, {
                            "kind": hit.kind, "text": " ".join(hit.match.split()), "sure": hit.sure, "doubt": hit.doubt,
                            "around": " ".join(f"{hit.before[-24:]}{hit.match}{hit.after[:24]}".split()),
                            "pages": [], "areas": []})
                        if number + 1 not in one["pages"]:
                            one["pages"].append(number + 1)
                        for page, rect in hit.areas():
                            one["areas"].append([page, self.marks._fractions(page, [rect])[0]])
            before, text = text, following
            number += 1
            time.sleep(0)
        if asked != self._asked:
            return
        found = sorted(groups.values(), key=lambda one: (not one["sure"], ORDER.index(one["kind"]), one["pages"][0]))
        print(f"Datos: {len(found)} en {number} páginas, {time.perf_counter() - started:.2f} s", flush=True)
        self._seen.emit(asked, found, images, True)

    def _all_seen(self, asked, found, images, _whole):
        if asked != self._asked:
            return
        self._found, self._images, self._looking = found, images, False
        self.foundChanged.emit()

    @Slot("QVariantList", result=bool)
    def cover(self, areas):
        """``areas``: [page, x0, y0, x1, y1], as fractions of the page. The
        answer comes from ``pageWork`` (done «tapadas», or failed)."""
        boxes = []
        for page, *box in areas:
            x0, y0 = self.marks._point(int(page), float(box[0]), float(box[1]))
            x1, y1 = self.marks._point(int(page), float(box[2]), float(box[3]))
            boxes.append((int(page), (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))))
        if not boxes:
            return False
        order = cover_areas(boxes)
        return self.reader.pageWork._send(lambda _doc: order, "tapadas", boxes[0][0], len(boxes))

    def close(self):
        self.stop()
        self._apart.shutdown(wait=False, cancel_futures=True)
