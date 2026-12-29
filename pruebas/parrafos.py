"""What the tests of «Editar texto» share: opening it, its paragraphs, touching them."""

import shutil
import sys

from pantalla import DATA, ROOT, Screen, wait
from PySide6.QtCore import Q_ARG, QMetaObject

from app.core.paragraphs import page_paragraphs

EXAMPLES = ROOT / "papiro" / "tests" / "ejemplos"
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")


def use(name, folder=EXAMPLES):
    work = DATA / f"editar-{name}"
    shutil.copy(folder / name, work)
    s.open(work)
    return work


def start():
    s.tap("documento", 0.8)
    s.tap("menu-editar", 0.8)
    wait(5, lambda: s.reader.edits.known(s.page))


def paragraphs(page=0):
    with s.reader.lock:
        return page_paragraphs(s.reader.marks.document, page)[0]


def text(page=0):
    return "\n".join(one.text for one in paragraphs(page))


def the(words, page=0):
    return next(one for one in paragraphs(page) if words in one.text)


def middle(one):
    r = s.reader.marks.document[one.page].rect
    x0, y0, x1, y1 = one.box
    return s.bring(one.page, (x0 + min(x1, x0 + 60)) / 2 / r.width, (y0 + min(y1, y0 + 14)) / 2 / r.height)


def touch(one, pause=1.0):
    s.tap_at(middle(one), pause)


def settled():
    """The change is made and the page read again."""
    done = wait(10, lambda: not s.reader.edits.busy)
    wait(5, lambda: s.reader.edits.known(s.page))
    wait(0.5)
    return done


def area():
    return s.item("texto-parrafo")


def select(first, last):
    QMetaObject.invokeMethod(area(), "select", Q_ARG(int, first), Q_ARG(int, last))
    wait(0.2)
