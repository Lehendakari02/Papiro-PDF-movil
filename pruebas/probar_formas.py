"""«Anotar»: shapes, and taking, moving, copying and changing what is on the page.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_formas.py [CARPETA]
"""

import shutil
import sys

import pymupdf
from pantalla import DATA, LOG, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QPoint

from app.core.drawing import SHAPES, page_drawings

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "formas.pdf"
shutil.copy(ROOT / "pruebas" / "contrato.pdf", work)
s.open(work)
marks = s.reader.marks


def there(page=0):
    with s.reader.lock:
        return page_drawings(marks.document, page)


def at(fx, fy):
    return s.bring(0, fx, fy)


def line(first, last, steps=8):
    at(first[0], min(first[1], last[1]))
    a, b = s.scene(0, *first), s.scene(0, *last)
    s.drag([QPoint(round(a.x() + (b.x() - a.x()) * i / steps), round(a.y() + (b.y() - a.y()) * i / steps))
            for i in range(steps + 1)])
    wait(0.5)


def take(kind):
    s.tap("herramienta", 0.6)
    s.tap(f"herramienta-{kind}", 0.6)
    check(s.state("tool") == kind, f"se elige «{kind}»")


s.tap("anotar", 0.6)
s.tap("herramienta", 0.7)
check(s.popup("toolTray"), "la herramienta abre lo que se puede poner")
s.shot("f1-herramientas")
check(s.back() and not s.popup("toolTray") and s.state("drawing"), "atrás la cierra")

# ---- Drawn from one end to the other. ----
places = {"arrow": ((0.1, 0.3), (0.4, 0.4)), "box": ((0.5, 0.28), (0.9, 0.36)), "oval": ((0.1, 0.45), (0.4, 0.55)),
          "cloud": ((0.5, 0.42), (0.9, 0.52)), "brace": ((0.1, 0.6), (0.15, 0.7)), "rhombus": ((0.5, 0.58), (0.8, 0.7))}
for count, (kind, (first, last)) in enumerate(places.items(), 1):
    take(kind)
    line(first, last)
    check(len(there()) == count and there()[-1].kind == kind, f"se pone ({[d.kind for d in there()]})")
s.shot("f2-puestas")
take("line")
line((0.1, 0.75), (0.8, 0.752))
start, end = there()[-1].strokes[0]
check(abs(start[1] - end[1]) < 0.01, "una línea casi recta sale recta")

# ---- Its look. ----
s.tap("lapiz-color", 0.7)
check(s.popup("penColours") and s.seen("dashed") and not s.seen("fill"), "el trazo: discontinuo, sin relleno en una línea")
s.shot("f3-trazo")
s.tap("lapiz-1", 0.3)
s.tap("grosor-2", 0.3)
s.tap("dashed", 0.4)
s.back()
line((0.1, 0.8), (0.6, 0.86))
last = there()[-1]
check(last.dashed and last.width == 4 and last.color[2] > 0.7, "con su color, su grosor y a rayas")
s.tap("lapiz-color", 0.7)
s.tap("lapiz-otro", 0.8)
check(s.popup("colourPanel"), "«+» deja elegir cualquier color")
s.tap("color-tono", 0.4)
s.shot("f4-otro-color")
s.tap("color-usar", 0.6)
check(not s.popup("colourPanel") and s.state("penColour") not in marks.penColors, f"y se usa ({s.state('penColour')})")
s.back()

# ---- Corner by corner. ----
take("polygon")
count = len(there())
at(0.5, 0.76)
for corner in ((0.55, 0.76), (0.9, 0.78), (0.8, 0.9), (0.5, 0.88)):
    s.tap_at(s.scene(0, *corner), 0.5)
check(len(there()) == count and s.seen("esquinas-terminar"), "las esquinas, una a una")
s.tap("esquina-quitar", 0.5)
s.shot("f5-esquinas")
s.tap("esquinas-terminar", 0.8)
check(len(there()) == count + 1 and len(there()[-1].strokes[0]) == 3, "«Terminar» lo pone, sin la que se quitó")
take("polyline")
s.tap_at(at(0.2, 0.2), 0.5)
check(s.back() and s.seen("herramienta") and s.state("drawing"), "atrás deja lo que se estaba poniendo")
s.tap("listo", 0.6)
check(not s.state("drawing") and len(there()) == count + 1, "«Listo» vuelve a leer")

# ---- Taken, moved, made bigger. ----
box = next(d for d in there() if d.kind == "box")
r = marks.document[0].rect


def edge(piece):
    x0, y0, x1, y1 = piece.rect
    return at((x0 + (x1 - x0) * 0.3) / r.width, y0 / r.height)


def find(name):
    return next((d for d in there() if d.name == name), None)


s.tap_at(edge(box), 1.0)
check(s.state("picked") is not None and s.item("marco").isVisible() and s.seen("asa-0") and s.seen("borrar"), "un toque lo coge")
check("Elegido: Recuadro" in LOG, "y dice qué es")
s.shot("f6-cogido")
middle = s.middle(s.item("asa-2"))
s.drag([middle, middle + QPoint(-10, 10), middle + QPoint(-20, 25), middle + QPoint(-30, 40)])
wait(0.6)
now = find(box.name)
check(now.rect[2] < box.rect[2] - 10 and now.rect[3] > box.rect[3] + 10 and abs(now.rect[0] - box.rect[0]) < 1,
      "un asa lo estira")
check(s.state("picked") is not None, "y sigue cogido")
x0, y0, x1, y1 = now.rect
centre = at((x0 + x1) / 2 / r.width, (y0 + y1) / 2 / r.height)
s.drag([centre, centre + QPoint(-10, 5), centre + QPoint(-25, 12), centre + QPoint(-40, 20)])
wait(0.6)
after = find(box.name)
check(after.rect[0] < now.rect[0] - 10 and abs((after.rect[2] - after.rect[0]) - (now.rect[2] - now.rect[0])) < 1,
      "por dentro se mueve")
marks.undo()
wait(0.4)
check(abs(find(box.name).rect[0] - now.rect[0]) < 0.5 and s.state("picked") is not None, "«Deshacer» lo devuelve")

# ---- Another look, a copy, out. ----
s.tap("aspecto-pieza", 0.7)
check(s.popup("pieceLook") and s.seen("fill"), "«Aspecto»")
s.shot("f7-aspecto")
s.tap("fill", 0.4)
s.tap("grosor-3", 0.4)
s.tap("aspecto-3", 0.6)
now = find(box.name)
check(now.fill and now.width == 8 and now.color[1] > now.color[0], "relleno, grueso y verde")
check(s.back() and not s.popup("pieceLook") and s.state("picked") is not None, "atrás cierra solo el aspecto")
count = len(there())
s.shot("f7-antes-de-duplicar")
s.tap("duplicar", 0.8)
check(len(there()) == count + 1 and s.state("picked")["name"] != box.name, "«Duplicar» pone otro igual al lado")
s.shot("f8-duplicado")
s.tap("borrar", 0.8)
check(len(there()) == count and s.state("picked") is None and find(box.name) is not None, "«Borrar» quita la copia")

# ---- The ends of an arrow, a stroke, a note. ----
arrow = next(d for d in there() if d.kind == "arrow")
(ax, ay), (bx, by) = arrow.strokes[0]
s.tap_at(at((ax + bx) / 2 / r.width, (ay + by) / 2 / r.height), 1.0)
grip = s.middle(s.item("asa-1"))
s.drag([grip, grip + QPoint(10, -20), grip + QPoint(20, -45)])
wait(0.6)
now = find(arrow.name)
check(now.strokes[0][1][1] < by - 15 and now.strokes[0][0] == (ax, ay), "la punta de la flecha se lleva a otro sitio")
s.back()
marks.draw(0, [[0.2, 0.9], [0.3, 0.92], [0.4, 0.9]], "#d32f2f", 1, [])
stroke = there()[-1]
s.tap_at(at(0.3, 0.915), 1.0)
check(s.state("picked") is not None and s.seen("asa-3"), "un dibujo también se coge")
s.back()
marks.addNote(0, 0.7, 0.15, "Una nota")
s.hold_at(at(0.7, 0.15))
check(s.state("picked") is not None and not s.popup("noteEditor") and not s.seen("asa-0"), "una nota, con el dedo puesto")
spot = at(0.7, 0.15)
s.drag([spot, spot + QPoint(-15, 10), spot + QPoint(-40, 30)])
wait(0.6)
check(marks.markAt(0, 0.7, 0.15) is None, "se lleva a otro sitio")
s.shot("f9-nota")
s.back()

# ---- Everything is standard, and comes back from the file. ----
s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "se guarda")
with pymupdf.open(work) as doc:
    kinds = {a.type[1] for a in doc[0].annots()}
    check({"Line", "Square", "Circle", "Polygon", "PolyLine", "Ink", "Text"} <= kinds, f"formas estándar ({kinds})")
check(set(places) <= set(SHAPES), "las del programa de ordenador")
finish()
