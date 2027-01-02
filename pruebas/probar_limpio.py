"""Ocultar anotaciones, copia sin ellas, propiedades, capturar una zona y los sellos propios.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_limpio.py [CARPETA]
"""

import shutil
import sys
from pathlib import Path

import pymupdf
from pantalla import DATA, LOG, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage, QPainter

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "limpio.pdf"
shutil.copy(ROOT / "pruebas" / "contrato.pdf", work)
s.open(work)
marks = s.reader.marks


def menu(name, pause=0.9):
    s.tap("documento", 0.8)
    s.tap(name, pause)


def drawn():
    """How many strong yellow points the page on the screen has."""
    image = s.window.grabWindow()
    return sum(1 for y in range(0, image.height(), 3) for x in range(0, image.width(), 3)
               if (c := image.pixelColor(x, y)).red() > 200 and c.green() > 180 and c.blue() < 170)


# ---- The menu says when it goes on below. ----
s.tap("documento", 0.8)
last = s.item("menu-guardar-solo")
hidden = last.mapToScene(QPointF(0, last.height())).y() > s.window.height()
check(s.seen("menu-sigue") or not hidden, "el menú dice si sigue por debajo")
s.shot("l0-menu")
s.back()
wait(0.6)

# ---- Hidden, and back. ----
s.bring(0, 0.5, 0.2)
marks.addNote(0, 0.5, 0.18, "Una nota")
wait(1)
with_note = drawn()
check(with_note > 0 and marks.markAt(0, 0.5, 0.18), "la nota se ve")
menu("menu-ocultar", 1.5)
check(drawn() < with_note and not marks.markAt(0, 0.5, 0.18), "«Ocultar anotaciones»: ni se ve ni se toca")
s.shot("l1-ocultas")
s.tap("deshacer-aviso", 1.5)
check(drawn() == with_note and not s.state("marksHidden"), "«Mostrar», y vuelve")
menu("menu-ocultar", 1.2)
marks.addNote(0, 0.7, 0.2, "Otra")
wait(1.2)
check(not s.state("marksHidden") and drawn() > with_note, "al poner algo, se ven otra vez")

# ---- A copy without them. ----
menu("menu-limpia", 1.5)
check(wait(5, lambda: s.reader.cleaning.found.get("own") == 2), f"mira lo que hay ({s.reader.cleaning.found})")
wait(0.5)
check(s.whole("limpia-guardar"), "el botón, a la vista")
s.shot("l2-copia")
copy = DATA / "sin.pdf"
s.reader.cleaning.make(copy.as_uri(), False, False, True)
check(wait(6, lambda: copy.exists() and not s.reader.cleaning.busy), "se hace la copia")
wait(0.6)
with pymupdf.open(copy) as clean:
    check(not list(clean[0].annots()) and clean[0].get_text().strip(), "sin notas y con su texto")
check(not s.popup("cleanPanel") and len(list(marks.document[0].annots())) >= 2, "y el PDF abierto, igual")

# ---- Properties. ----
menu("menu-propiedades", 1.0)
s.tap("propiedad-titulo", 0.4)
s.window.activeFocusItem().setProperty("text", "")
s.write("Alquiler 2027")
s.shot("l3-propiedades")
s.tap("propiedades-cambiar", 1.0)
check(marks.document.metadata["title"] == "Alquiler 2027", "el título, cambiado")
s.tap("deshacer-aviso", 0.6)
check(marks.document.metadata["title"] != "Alquiler 2027", "y se deshace")

# ---- A zone, as a picture. ----
menu("menu-capturar", 1.0)
check(s.popup("captureDialog") and s.whole("captura-compartir") and s.whole("captura-guardar"), "«Capturar una zona»")
corner = s.middle(s.item("recorte-esquina-3"))
s.drag([corner, corner - (corner - s.middle(s.item("recorte-esquina-0"))) / 2])
wait(0.4)
s.shot("l4-capturar")
s.tap("captura-compartir", 1.0)
pictures = list(DATA.rglob("*.png"))
lent = [p for p in pictures if p.name.startswith("limpio - 1")]
check(lent and QImage(str(lent[0])).width() > 900, f"se comparte, con nitidez ({[QImage(str(p)).width() for p in lent]})")
check(not s.popup("captureDialog"), "y se cierra")

# ---- Stamps of one's own. ----
menu("menu-sellos", 1.0)
s.shot("l5-sellos")
before = s.reader.stamps.received["next"]
s.tap("sello-recibido", 1.0)
s.shot("l6-recibido")
s.tap("firma-poner", 1.0)
check(len(list(marks.document[s.page].annots())) >= 1 and s.reader.stamps.received["next"] == before + 1, "«Recibido» se pone y el número pasa al siguiente")
if s.state("signing"):
    s.tap("firma-cancelar", 0.5)
menu("menu-sellos", 1.0)
s.tap("sello-recibido-ajustes", 0.8)
rows = s.item("recibido-cuerpo")
rows.setProperty("contentY", max(0, rows.property("contentHeight") - rows.height()))
wait(0.3)
s.tap("recibido-siguiente", 0.3)
s.window.activeFocusItem().setProperty("text", "")
s.write("57")
s.shot("l7-ajustes")
s.tap("recibido-guardar", 0.8)
check(s.reader.stamps.received["shown"].endswith("0057"), f"se cambia el número ({s.reader.stamps.received['shown']})")


def reveal(name):
    rows = s.item("sellos-lista")
    rows.setProperty("contentY", max(0, rows.property("contentHeight") - rows.height()))
    wait(0.3)
    s.tap(name, 0.9)


reveal("sello-nuevo")
s.tap("sello-hecho-0", 0.4)
s.tap("sello-color-azul", 0.3)
s.shot("l8-palabras")
s.tap("sello-guardar", 0.9)
check([one["name"] for one in s.reader.stamps.own] == ["PAGADO"], "un sello con palabras")
seal = QImage(400, 300, QImage.Format.Format_RGB32)
seal.fill(QColor("#f4f1ea"))
painter = QPainter(seal)
painter.setPen(QColor("#2233aa"))
for n in range(12):
    painter.drawEllipse(60 + n, 50 + n, 280 - 2 * n, 200 - 2 * n)
painter.end()
seal.save(str(DATA / "sello.png"))
s.reader.stamps.addPicture((DATA / "sello.png").as_uri(), "Sello")
check(wait(6, lambda: len(s.reader.stamps.own) == 2), "y uno con la foto de un sello")
wait(0.8)
rows = s.item("sellos-lista")
rows.setProperty("contentY", max(0, rows.property("contentHeight") - rows.height()))
wait(0.6)
s.shot("l9-propios")
s.tap("sello-propio-1", 1.0)
s.tap("firma-poner", 1.0)
check(any("Puesto imagen:" in one for one in LOG), "se pone en la página")
s.shot("l10-puesto")
if s.state("signing"):
    s.tap("firma-cancelar", 0.5)
menu("menu-sellos", 1.0)
reveal("sello-quitar-0")
check([one["name"] for one in s.reader.stamps.own] == ["Sello"], "y se quita")
s.back()
finish()
