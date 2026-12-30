"""Reconocer texto: scanned pages read inside the phone.

    python pruebas/probar_reconocer.py [folder for the screenshots]
"""

import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QTimer

from app.core import search as finder

ORIGINAL = pymupdf.open(ROOT / "pruebas" / "boe.pdf")


def scan_of(name, pages, turn=0, dpi=150):
    """The pages as a scanner leaves them: pictures, without text."""
    doc = pymupdf.open()
    for number in pages:
        pix = ORIGINAL[number].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
        page = doc.new_page(width=595, height=842)
        page.insert_image(page.rect, stream=pix.tobytes("jpg", jpg_quality=80), rotate=turn)
    doc.save(DATA / name)
    return DATA / name


DATA.mkdir(exist_ok=True)
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", scan_of("escaneado.pdf", (4, 5, 6)))


def work():
    return s.reader.recognition


def words(page):
    with s.reader.marks.lock:
        return s.reader.marks.document[page].get_text().split()


# ---- Offered. ----
check(wait(8, lambda: s.item("notice") is not None and s.seen("deshacer-aviso")), "un escaneado ofrece reconocer su texto")
s.shot("o1-oferta")
s.tap("deshacer-aviso", 0.8)
check(s.popup("recognizePanel") and wait(5, lambda: work().known) and list(work().scanned) == [0, 1, 2], "y sabe qué páginas son")
wait(0.4)
check(s.whole("reconocer-si") and s.whole("reconocer-todas") and s.whole("reconocer-esta"), "qué páginas y en qué idioma")
s.shot("o2-panel")

# ---- Read, while the screen goes on. ----
beats = []
timer = QTimer(interval=10)
import time  # noqa: E402

timer.timeout.connect(lambda: beats.append(time.perf_counter()))
s.tap("reconocer-si", 0.3)
check(s.seen("reconociendo"), "arriba se ve cómo va")
timer.start()
s.shot("o3-reconociendo")
s.pages.setProperty("contentY", s.pages.property("contentY") + 300)
check(wait(60, lambda: work().total == 0), "acaba")
timer.stop()
longest = max(b - a for a, b in zip(beats, beats[1:]))
check(longest < 0.5, f"y la pantalla no se para mientras (lo más, {longest * 1000:.0f} ms)")
wait(0.4)
check(s.seen("deshacer-aviso") and not s.seen("reconociendo"), "lo dice al acabar")
s.shot("o4-hecho")
real = {w.lower() for w in ORIGINAL[4].get_text().split() if len(w) > 4}
read = {w.lower() for w in words(0)}
check(len(real & read) > 0.85 * len(real), f"con sus palabras ({len(real & read)} de {len(real)})")
found = [hits for _page, hits in finder.search_document(s.reader.marks.document, "nacionalidad", finder.Options()) if hits] \
    if hasattr(finder, "Options") else [w for w in words(0) if "nacionalidad" in w]
check(found, "y se puede buscar")
check(not any((DATA / "reconocido").glob("*.json")), "sin dejar restos")
shape = s.reader.marks.selectionRects(0, 0, 20, 0, 40)
check(bool(shape), "y subrayar")
s.reader.marks.undo()
check(wait(3, lambda: not words(0)), "«Deshacer» lo quita de una vez")
s.reader.marks.redo()
check(wait(3, lambda: words(2)), "y «Rehacer» lo devuelve")

# ---- Again, one page, in one language; stopped halfway. ----
s.tap("documento", 0.8)
s.tap("menu-reconocer", 0.8)
wait(3, lambda: work().known)
wait(0.4)
check(s.seen("reconocer-esta") and not s.seen("reconocer-todas"), "la que ya tiene texto se puede volver a leer")
s.tap("reconocer-cat", 0.4)
check(work().language() == "cat", "en el idioma que se diga")
s.tap("reconocer-auto", 0.3)
s.shot("o5-otra-vez")
s.tap("reconocer-si", 0.6)
s.tap("reconocer-parar", 0.2)
check(wait(4, lambda: work().total == 0) and words(0), "«Parar» para enseguida, y lo que había sigue")

# ---- Pages move while it reads; Android closes the app. ----
s.open(scan_of("otro.pdf", (7, 8, 9)))
wait(1)
work().start([0, 1, 2], False)
wait(0.3)
s.reader.pageWork.move([2], 0)
check(wait(60, lambda: work().total == 0 and not s.reader.pageWork.busy), "mover páginas mientras se reconoce")
wait(0.3)
for at, was in ((0, 9), (1, 7), (2, 8)):
    real = {w.lower() for w in ORIGINAL[was].get_text().split() if len(w) > 5}
    read = {w.lower() for w in words(at)}
    check(len(real & read) > 0.8 * len(real), f"cada una, con su texto ({len(real & read)} de {len(real)})")
third = scan_of("tercero.pdf", (10, 11, 12))
s.open(third)
work().start([0, 1, 2], False)
wait(30, lambda: work().pagesDone >= 1)
s.open(third)
wait(0.5)
kept = len(list((DATA / "reconocido").glob("*.json")))
check(kept >= 1, f"lo leído queda guardado si se cierra a medias ({kept})")

# ---- A PDF with its own text needs none. ----
s.open(ROOT / "pruebas" / "boe.pdf")
wait(3)
check(not s.seen("deshacer-aviso"), "a un PDF con texto no se le ofrece")
s.tap("documento", 0.8)
s.tap("menu-reconocer", 0.8)
wait(6, lambda: work().known)
wait(0.3)
check(s.popup("recognizePanel") and not s.seen("reconocer-si"), "y se dice que no hace falta")
s.shot("o6-no-hace-falta")
finish()
