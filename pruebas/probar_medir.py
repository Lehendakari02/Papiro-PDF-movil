"""«Medir en un plano»: the scale, distances, perimeters, areas, sticking to the lines and the list.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_medir.py [CARPETA]
"""

import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QObject, QPoint
from PySide6.QtGui import QGuiApplication

from app.core import measures

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "plano.pdf"
with pymupdf.open() as doc:
    for _ in range(2):  # a flat at 1:50, 1 m is 56.69 points; the second page is kept on its side
        page = doc.new_page()
        for box in ((60, 100, 60 + 283.46, 100 + 226.77), (60 + 283.46, 100, 530, 100 + 226.77), (60, 360, 530, 590)):
            page.draw_rect(box, color=(0.2, 0.2, 0.2), width=2)
        page.insert_text((150, 220), "SALÓN", fontsize=14)
        page.insert_text((400, 220), "COCINA", fontsize=14)
        page.insert_text((60, 630), "PLANTA BAJA   ESCALA 1:50", fontsize=12)
    doc[1].set_rotation(90)
    doc.save(work)
s.open(work)
marks = s.reader.marks
W, H = 595, 842


def there(page=0):
    with s.reader.lock:
        return measures.page_measures(marks.document, page)


def find(name):
    return s.window.findChild(QObject, name)


def line(first, last, page=0, wide=W, high=H, steps=8, off=6):
    """From one place to another, in points, missing each by a little: it sticks."""
    s.bring(page, first[0] / wide, min(first[1], last[1]) / high)
    a, b = s.scene(page, first[0] / wide, first[1] / high), s.scene(page, last[0] / wide, last[1] / high)
    s.drag([QPoint(round(a.x() + off + (b.x() - off - a.x()) * i / steps), round(a.y() + off + (b.y() - a.y()) * i / steps))
            for i in range(steps + 1)])
    wait(0.6)


def corner(x, y, page=0):
    p = s.scene(page, x / W, y / H)
    if not 70 < p.y() < s.window.height() - 80:  # on a phone on its side a room does not fit
        s.bring(page, x / W, y / H - 0.05)
        p = s.scene(page, x / W, y / H)
    s.tap_at(QPoint(round(p.x()) + 5, round(p.y()) - 5))


s.tap("documento", 0.8)
s.tap("menu-medir", 0.8)
check(s.state("measuring") and s.state("tool") == "distance", "el menú empieza a medir distancias")
s.shot("k1-medir")
line((60, 100), (343.46, 100))
check(s.popup("scalePanel"), "lo primero medido pregunta la escala")
s.shot("k2-escala")
panel = find("scalePanel")
find("escala-valor").setProperty("text", "1:50")
wait(0.3)
check("5,00 m" in find("escala-dice").property("text") or "5.00 m" in find("escala-dice").property("text"),
      f"la vista previa dice cuánto mide ({find('escala-dice').property('text')})")
find("escala-valor").setProperty("text", "uno")
wait(0.2)
check(not find("escala-ya").property("enabled"), "una escala que no lo es no se puede usar")
find("escala-valor").setProperty("text", "1:50")
s.tap("escala-ya", 1)
check(len(there()) == 1 and there()[0].text == "5,00 m", f"la pared mide 5 metros justos: se ha pegado a las esquinas ({[m.text for m in there()]})")
check(not s.popup("scalePanel"), "y el panel se cierra")
s.shot("k3-distancia")
line((60, 100), (60, 326.77))
check(there()[-1].text == "4,00 m", f"la siguiente ya no pregunta ({there()[-1].text})")

# ---- While the finger moves: the glass over it. ----
s.bring(0, 0.3, 0.12)
a, b = s.scene(0, 343.46 / W, 100 / H), s.scene(0, 530 / W, 100 / H)
s.touch((0, "press", QPoint(round(a.x()), round(a.y()))))
for i in range(1, 7):
    s.touch((0, "move", QPoint(round(a.x() + (b.x() - 4 - a.x()) * i / 6), round(b.y() + 4))))
    wait(0.05)
wait(0.3)
glass = find("lupa")
check(glass.property("visible") and glass.property("stuck") and glass.property("text") == "3,29 m",
      f"la lupa dice cuánto va y que se ha pegado ({glass.property('text')})")
s.shot("k4-lupa")
s.touch((0, "release", QPoint(round(b.x() - 4), round(b.y() + 4))))
wait(0.6)
check(not glass.property("visible") and len(there()) == 3, "al soltar se quita la lupa y se pone")

# ---- Corner by corner. ----
s.tap("medir-area", 0.6)
for x, y in ((60, 100), (343.46, 100), (343.46, 326.77), (60, 326.77)):
    corner(x, y)
check(len(s.state("corners").toVariant() if hasattr(s.state("corners"), "toVariant") else s.state("corners")) == 4, "cada toque pone una esquina")
s.shot("k5-esquinas")
s.tap("esquinas-terminar", 0.8)
check(there()[-1].kind == "area" and there()[-1].text == "20,00 m²", f"la superficie del salón ({there()[-1].text})")
s.tap("medir-perimeter", 0.6)
for x, y in ((60, 360), (530, 360), (530, 590)):
    corner(x, y)
s.tap("esquinas-terminar", 0.8)
check(there()[-1].kind == "perimeter" and len(there()) == 5, f"un recorrido por esquinas ({there()[-1].text})")

# ---- In the hand: its number takes it, a corner sticks. ----
label = there()[3].label((W, H))
s.tap_at(s.bring(0, label.middle[0] / W, label.middle[1] / H))
check(s.state("picked") is not None, "un toque en su número la coge")
s.shot("k6-en-la-mano")
s.tap("medida-pieza", 0.8)
check(s.popup("measuresPanel"), "«Medida» abre la lista en ella")
find("medida-nombre")
name = there()[3].name
check(s.reader.measuring.rename(0, name, "  Salón "), "se le pone nombre")
wait(0.4)
check(next(m for m in there() if m.name == name).title == "Salón", "y queda")
before = next(m for m in there() if m.name == name).size
s.tap("medida-mayor", 0.6)
check(next(m for m in there() if m.name == name).size > before, "el número, más grande")
s.shot("k7-lista")
totals = s.reader.measuring.totals()
check(totals["area"] == "20,00 m²" and totals["distance"] == "12,29 m", f"los totales ({totals})")
s.tap("medidas-copiar", 0.6)
rows = QGuiApplication.clipboard().text().split("\n")
check(len(rows) == 6 and "Salón\t20,00\tm²\t18,00" in QGuiApplication.clipboard().text(), f"la lista se copia para una hoja de cálculo ({rows[-1]})")

# ---- Another scale changes what there is; and undoing brings it back. ----
s.tap("medir-escala", 0.8)
check(s.popup("scalePanel") and find("escala-valor").property("text") == "1:50", "«Escala» enseña la que hay")
s.tap("escala-1:100", 0.4)
s.tap("escala-ya", 0.8)
check("10,00 m" in [m.text for m in there()], f"las medidas puestas cambian con ella ({[m.text for m in there()]})")
marks.undo()
wait(0.6)
check("5,00 m" in [m.text for m in there()], "Deshacer las devuelve")

# ---- On the page kept on its side, from something known. ----
s.go(1)
s.tap("medir-escala", 0.8)
s.tap("escala-conocida", 0.4)
s.shot("k8-conocida")
s.tap("escala-medir", 0.8)
check(s.state("knowing"), "se mide algo conocido")
# (60, 100)-(343, 100) of the sheet is, seen, at x = 842 - y.
line((742, 60), (742, 343.46), page=1, wide=H, high=W)
check(s.popup("scalePanel") and find("scalePanel").property("way") == "known", "y pregunta cuánto mide")
find("escala-real").setProperty("text", "10")
wait(0.3)
check("1:100" in find("escala-dice").property("text"), f"la escala sale sola ({find('escala-dice').property('text')})")
s.shot("k9-sale")
s.tap("escala-ya", 0.8)
check(len(there(1)) == 0, "lo medido para saberla no se queda")
line((742, 60), (742, 343.46), page=1, wide=H, high=W)
check(len(there(1)) == 1 and there(1)[0].text == "10,00 m", f"y ya mide ({[m.text for m in there(1)]})")
s.shot("k10-tumbada")
s.tap("medir-listo", 0.6)
check(not s.state("drawing"), "Listo sale")

# ---- In the PDF, as the standard says. ----
s.reader.save()
wait(5, lambda: not s.reader.saving and not marks.changed)
with pymupdf.open(work) as saved:
    kinds = [saved.xref_get_key(a.xref, "IT")[1] for p in saved for a in p.annots()]
    check(sorted(kinds) == ["/LineDimension"] * 4 + ["/PolyLineDimension", "/PolygonDimension"], f"guardadas como medidas del estándar ({kinds})")
    check(saved.xref_get_key(saved[0].xref, "VP")[0] != "null", "con la escala en la página")
finish()
