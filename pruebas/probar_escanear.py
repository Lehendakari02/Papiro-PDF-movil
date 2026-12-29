"""Escanear: photos of paper into a PDF, with the finger.

    python pruebas/probar_escanear.py [folder for the screenshots]

The camera app is played by this file: it answers as the Java side does.
"""

import json
import sys
from pathlib import Path

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, main, wait
from PySide6.QtCore import QObject, QPoint, QPointF, QTimer, QUrl
from PySide6.QtGui import QColor, QImage, QPainter, QPolygonF, QTransform

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")


def photograph(name, page_number, corners, size=(1500, 2000)):
    """A sheet on a dark table, seen a little from the side, with a shadow."""
    with pymupdf.open(ROOT / "pruebas" / "boe.pdf") as doc:
        pix = doc[page_number].get_pixmap(dpi=150)
        paper = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()
    image = QImage(*size, QImage.Format.Format_RGB32)
    image.fill(QColor("#4a3b30"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    to = QPolygonF([QPointF(x * size[0], y * size[1]) for x, y in corners])
    painter.setTransform(QTransform.quadToQuad(
        QPolygonF([QPointF(0, 0), QPointF(paper.width(), 0), QPointF(paper.width(), paper.height()), QPointF(0, paper.height())]), to))
    painter.drawImage(0, 0, paper)
    painter.resetTransform()
    painter.fillRect(0, 0, size[0], size[1], QColor(30, 25, 10, 50))
    painter.end()
    file = DATA / name
    image.save(str(file), "JPEG", 92)
    return file


FIRST = [(0.14, 0.1), (0.85, 0.13), (0.92, 0.9), (0.07, 0.87)]
one = photograph("una.jpg", 4, FIRST)
two = photograph("dos.jpg", 5, [(0.1, 0.08), (0.9, 0.08), (0.9, 0.93), (0.1, 0.93)])


def camera(answer, photo=None):
    """What Android does with the order: the photo written in the file named, and how it went."""
    order = DATA / "papiro-camara.txt"

    def look():
        if not order.exists():
            QTimer.singleShot(50, look)
            return
        name = order.read_text()
        order.unlink()
        if photo:
            (DATA / "camara" / name).write_bytes(Path(photo).read_bytes())
        (DATA / "papiro-camara-hecha.txt").write_text(answer)
    look()


def scan():
    return s.reader.scan


def ready(count):
    return wait(12, lambda: len(scan().pages) == count and all(p["page"] for p in scan().pages) and scan().coming == 0)


# ---- One sheet, with the camera. ----
s.tap("abrir", 0.8)
check(s.seen("escanear") and s.whole("abrir-otro"), "«Escanear», al lado de «Abrir un PDF»")
s.shot("e1-documentos")
s.tap("escanear", 0.8)
check(s.popup("scanning") and s.whole("escanear-camara") and s.whole("escanear-fotos"), "la pantalla de escanear")
s.shot("e2-vacio")
camera("no")
s.tap("escanear-camara", 1.0)
check(not scan().pages, "si no se hace la foto, no pasa nada")
camera("sin")
s.tap("escanear-camara", 1.0)
check("cámara" in s.item("escanear-aviso").property("text"), "sin aplicación de cámara, se dice")
camera("si", one)
s.tap("escanear-camara", 0.3)
check(ready(1), "la foto llega y sale como hoja")
found = scan().pages[0]["corners"]
check(all(abs(a - b) < 0.03 for c, d in zip(found, FIRST) for a, b in zip(c, d)), f"con los bordes de la hoja encontrados {found}")
check(not (DATA / "camara").exists(), "y no queda la de la cámara")
s.shot("e3-una")

# ---- Its corners, by hand. ----
s.tap("escanear-bordes", 1.0)
s.shot("e4-bordes")
grip = s.middle(s.item("esquina-hoja-0"))
s.touch((0, "press", grip))
for step in range(1, 9):
    wait(0.03)
    s.touch((0, "move", grip + QPoint(4 * step, 5 * step)))
s.shot("e5-lupa")
s.touch((0, "release", grip + QPoint(32, 40)))
wait(0.3)
moved = s.item("esquina-hoja-0")
check((s.middle(moved) - grip).manhattanLength() > 50, "una esquina se mueve con el dedo")
s.tap("bordes-listo", 0.3)
check(wait(6, lambda: scan().pages[0]["corners"][0][0] > found[0][0] + 0.02) and ready(1), "y la hoja se rehace")
s.tap("escanear-bordes", 0.8)
s.tap("bordes-toda", 0.4)
s.tap("bordes-listo", 0.3)
check(wait(6, lambda: scan().pages[0]["corners"][2] == [1.0, 1.0]), "«Toda la foto»")
s.tap("escanear-bordes", 0.8)
s.back()
check(s.popup("scanning") and s.seen("escanear-girar"), "atrás deja los bordes como estaban")

# ---- Another, from the pictures; the look; turned. ----
scan().addPhotos([QUrl.fromLocalFile(str(two)).toString(), QUrl.fromLocalFile(str(ROOT / "README.md")).toString()])
check(ready(2), "otra, de las fotos del móvil")
check("leer" in s.item("escanear-aviso").property("text"), "y la que no es una foto, se dice")
wait(0.5)
check(s.window.findChild(QObject, "escaneadas").property("currentIndex") == 1, "se ve la recién llegada")
s.tap("escanear-girar", 0.2)
wait(6, lambda: scan().pages[1]["turns"] == 1)
wait(1.5)
s.shot("e6-girada")
for _ in range(3):
    s.tap("escanear-girar", 0.2)
s.tap("escanear-aspecto", 0.6)
s.shot("e7-aspecto")
s.tap("aspecto-gris", 0.5)
check(scan().look == "gris" and not s.popup("scanLook"), "el aspecto, el mismo para todas")
wait(2)
check(ready(2), "y se rehacen")

# ---- Android closes the app halfway: it is all there. ----
kept = json.loads((DATA / "escaneando" / "lista.json").read_text())
check(len(kept["pages"]) == 2 and kept["look"] == "gris", "lo escaneado queda apuntado")
(DATA / "camara").mkdir(exist_ok=True)
(DATA / "camara" / "foto-1.jpg").write_bytes(one.read_bytes())
s.open(main.sample())
check(s.popup("scanning") and ready(3), "si Android cierra Papiro con la cámara abierta, no se pierde nada")
s.shot("e8-vuelta")
s.tap("escanear-quitar", 0.5)
check(len(scan().pages) == 2, "«Quitar» una hoja")
s.tap("escanear-deshacer", 0.5)
check(ready(3), "y «Deshacer» la trae")
s.tap("escanear-quitar", 0.5)

# ---- The PDF. ----
s.back()
check(s.popup("scanLeave"), "atrás pregunta antes de descartar")
s.shot("e9-descartar")
s.back()
check(not s.popup("scanLeave") and s.popup("scanning"), "y se puede seguir")
s.tap("escanear-crear", 0.8)
check(s.popup("scanName"), "con su nombre")
s.shot("e10-nombre")
s.write("Factura: luz")
s.tap("escanear-nombre-si", 0.3)
check(wait(20, lambda: s.reader.name == "Factura luz"), "se crea y se abre")
s.fit()
check(s.reader.pageCount == 2 and not (DATA / "escaneando").exists(), "con sus dos hojas, y sin restos")
s.shot("e11-hecho")
with pymupdf.open(s.reader.path) as doc:
    page = doc[0]
    check(doc.page_count == 2 and abs(page.rect.width - 595) < 2 and page.get_images(), f"de tamaño A4 {page.rect}")

# ---- Into the PDF that is open. ----
s.tap("pagina", 0.8)
s.tap("paginas-anadir", 0.8)
s.tap("paginas-escanear", 0.8)
camera("si", two)
s.tap("escanear-camara", 0.3)
ready(1)
s.shot("e12-anadir")
s.tap("escanear-crear", 0.3)
check(wait(15, lambda: s.reader.pageCount == 3), "o se añade al PDF que se lee")
wait(1)
check(not s.popup("scanning") and not (DATA / "escaneando").exists(), "y se vuelve a las páginas")
s.shot("e13-anadida")
s.reader.marks.undo()
check(wait(5, lambda: s.reader.pageCount == 2), "«Deshacer» la quita")

finish()
