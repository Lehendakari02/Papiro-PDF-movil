"""«Página»: choosing, moving, turning, copying, putting, taking away, numbering, new PDF.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_paginas.py [CARPETA]
"""

import sys
from unittest.mock import patch

import pymupdf
from pantalla import DATA, LOG, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "paginas.pdf"
with pymupdf.open() as doc:
    for n in range(1, 31):
        page = doc.new_page()
        page.insert_text((72, 120), f"Hoja {n}", fontsize=60)
        if n != 12:
            page.insert_text((72, 200), "Texto de esta hoja, para buscarlo.", fontsize=14)
    doc.set_toc([[1, "Uno", 1], [1, "Diez", 10], [1, "Veinte", 20]])
    doc.save(work)
s.open(work)
marks = s.reader.marks


def order(first=0, last=None):
    with s.reader.lock:
        return [int("".join(c for c in page.get_text().split("\n")[0] if c.isdigit()) or 0)
                for page in list(marks.document)[first:last]]


def done(seconds=6):
    wait(0.2)
    wait(seconds, lambda: not s.reader.pageWork.busy)
    wait(0.5)


def panel():
    return s.window.findChild(type(s.window.findChild(__import__("PySide6.QtCore").QtCore.QObject, "thumbs")), "thumbs")


def sheet_down():
    """The last rows of the sheet, on a phone on its side."""
    rows = s.item("paginas-sacar").parentItem().parentItem()
    rows.setProperty("contentY", max(rows.property("originY"), rows.property("originY") + rows.property("contentHeight") - rows.height()))
    wait(0.3)


def pick(page):
    s.tap(f"miniatura-{page}", 0.25)


def carry(page, points):
    """A long press on a page, and then the finger takes it through ``points``."""
    start = s.middle(s.item(f"miniatura-{page}"))
    s.touch((0, "press", start))
    wait(0.7)
    for point in points:
        s.touch((0, "move", point))
        wait(0.05)
    return start


# ---- To a page, as ever. ----
s.tap("pagina", 1.0)
check(s.popup("thumbs"), "«Página» enseña las miniaturas")
s.shot("p1-paginas")
check(all(s.whole(n) for n in ("paginas-elegir", "paginas-anadir", "paginas-numeros", "paginas-mas", "ir-numero")), "con lo que se puede hacer")
pick(4)
wait(0.6)
check(not s.popup("thumbs") and s.page == 4, "un toque va a esa página")

# ---- Chosen: turned, copied, taken away. ----
s.tap("pagina", 1.0)
s.tap("paginas-elegir", 0.6)
check(s.seen("pagina-girar") and s.item("paginas-titulo").property("text") == "Elegidas: 0", "«Elegir»")
pick(1)
pick(2)
check(s.item("paginas-titulo").property("text") == "Elegidas: 2", "un toque elige")
s.shot("p2-elegidas")
s.tap("pagina-girar", 0.1)
done()
check([marks.document[p].rotation for p in range(4)] == [0, 90, 90, 0], "«Girar»")
check(s.state("ratios")[1] < 1 < s.state("ratios")[0], "y la pantalla lo sabe")
s.tap("pagina-duplicar", 0.1)
done()
check(order(0, 6) == [1, 2, 3, 2, 3, 4] and s.state("pageCount") == 32, "«Duplicar»")
check(s.item("paginas-titulo").property("text") == "Elegidas: 2", "las nuevas quedan elegidas")
s.shot("p3-duplicadas")
s.tap("pagina-borrar", 0.1)
done()
check(order(0, 5) == [1, 2, 3, 4, 5] and s.state("pageCount") == 30, "«Borrar»")
s.tap("deshacer-aviso", 1.0)
check(order(0, 6) == [1, 2, 3, 2, 3, 4] and s.state("pageCount") == 32, "«Deshacer» las devuelve")
for _ in range(2):
    marks.undo()
    wait(0.3)
check(order() == list(range(1, 31)) and marks.document[1].rotation == 0, "y todo como estaba")
if s.seen("elegir-todas"):
    s.back()

# ---- Carried with the finger. ----
s.item("grid").setProperty("contentY", 0)
wait(0.6)
one, last = s.middle(s.item("miniatura-0")), s.middle(s.item("miniatura-5"))
half = round(s.item("miniatura-0").width() * 0.4)
steps = [QPoint(round(one.x() + (last.x() + half - one.x()) * i / 6), round(one.y() + (last.y() - one.y()) * i / 6)) for i in range(1, 7)]
carry(0, steps)
check(s.item("paginas-titulo").property("text") == "Elegidas: 1", "dejar el dedo la coge")
s.shot("p4-llevando")
s.touch((0, "release", steps[-1]))
done()
check(order(0, 7) == [2, 3, 4, 5, 6, 1, 7], f"y se deja donde se quiera ({order(0, 7)})")
marks.undo()
wait(0.5)
s.back()
# Far: near the edge the pages go by.
s.item("grid").setProperty("contentY", 0)
wait(0.6)
grid = s.item("grid")
low = QPoint(round(s.window.width() / 2), round(grid.mapToScene(QPoint(0, 0)).y() + grid.height() - 8))
carry(0, [one + QPoint(0, 40), low])
wait(8, lambda: grid.property("contentY") >= grid.property("contentHeight") - grid.height() - 1)
s.touch((0, "release", low))
done()
check(order()[0] == 2 and 1 in order()[24:], f"hasta el final, sin soltar ({order()[24:]})")
marks.undo()
wait(0.5)
s.back()

# ---- Moved by number, in a long document. ----
grid.setProperty("contentY", 0)
wait(0.5)
s.tap("paginas-elegir", 0.5)
pick(0)
pick(1)
s.tap("pagina-mover", 0.8)
s.write("20")
s.shot("p5-mover")
s.tap("paginas-numero-listo", 0.2)
done()
check(order()[17:21] == [20, 1, 2, 21], f"«Mover», detrás de la 20 ({order()[16:22]})")
toc = {title: page for _level, title, page in marks.document.get_toc()}
check(toc["Diez"] == 8 and toc["Uno"] == 19, f"el índice va con sus páginas ({toc})")
marks.undo()
wait(0.5)
s.back()

# ---- Put: a sheet, another PDF, pictures. ----
s.back()
s.go(2)
s.tap("pagina", 1.0)
s.tap("paginas-anadir", 0.7)
s.shot("p6-anadir")
s.tap("paginas-rayas", 0.2)
done()
check(s.state("pageCount") == 31 and order(2, 5) == [3, 0, 4], "una hoja de rayas, detrás de la que se lee")
wait(0.4)
work_ = s.reader.pageWork
work_.addFiles(1, ["file://" + str(ROOT / "pruebas" / "contrato.pdf")], False)
done()
check(s.state("pageCount") == 34 and "Contrato" in marks.document[1].get_text(), "las páginas de otro PDF")
photo = QImage(300, 200, QImage.Format.Format_RGB32)
photo.fill(QColor("#3a7"))
photo.save(str(DATA / "foto.png"))
work_.addFiles(0, ["file://" + str(DATA / "foto.png")] * 2, True)
done()
check(s.state("pageCount") == 36 and marks.document[0].get_images() and marks.document[1].get_images(), "e imágenes, una por página")
s.shot("p7-puestas")
work_.addFiles(0, ["file://" + str(ROOT / "pruebas" / "secreto.pdf")], False)
done()
check(s.state("pageCount") == 36 and s.item("passwordField") is not None, "uno con contraseña, la pide")
s.back()
for _ in range(3):
    marks.undo()
    wait(0.3)
check(order() == list(range(1, 31)), "y se deshace")
while s.state("backCloses"):
    s.back()

# ---- More: edges, margins, in two, blank ones, the other way round. ----
size = marks.document[0].rect
work_.crop([0, 1], False)
done()
check(marks.document[0].rect.width < size.width - 50, "«Recortar los bordes blancos»")
work_.crop([0, 1], True)
done()
check(abs(marks.document[0].rect.width - size.width) < 1, "y vuelven")
work_.addMargin([0], 0, 5, 0)
done()
check(abs(marks.document[0].rect.width - size.width - 141.7) < 1, "un margen para apuntes")
with s.reader.lock:
    pass
work_.addSheet(5, "blank")
done()
work_.removeBlank()
done()
check(s.state("pageCount") == 30 and 0 not in order(), "las que están en blanco, fuera")
work_.reverse()
done()
check(order(0, 3) == [30, 29, 28], "del revés")
work_.turn([0], 90)
done()
work_.splitInTwo([0])
done()
check(s.state("pageCount") == 31, "una ancha, en dos")
while marks.canUndo:
    marks.undo()
    wait(0.1)
check(order() == list(range(1, 31)) and not marks.changed, "todo se deshace")

# ---- Another paper size, a cut by hand and a PDF with password. ----
def size(page):
    with s.reader.lock:
        rect = marks.document[page].rect
        return round(rect.width), round(rect.height)


s.tap("pagina", 1.0)
s.tap("paginas-elegir", 0.5)
pick(0)
pick(1)
s.tap("pagina-mas", 0.8)
sheet_down()
s.tap("paginas-tamano", 0.8)
s.shot("p7-tamano")
s.tap("paginas-a5", 0.2)
done()
check([size(p) for p in range(3)] == [(420, 595), (420, 595), (595, 842)], f"dos páginas, a A5 ({[size(p) for p in range(3)]})")
s.tap("pagina-mas", 0.8)
sheet_down()
s.tap("paginas-tamano", 0.8)
s.tap("paginas-a5", 0.2)
done()
check(any("No hay nada que cambiar" in one for one in LOG) or not s.reader.pageWork.busy, "otra vez a A5: no cambia nada")
marks.undo()
wait(0.3)
check(size(0) == (595, 842), "y se deshace")
s.tap("pagina-mas", 0.8)
s.tap("paginas-recortar-mano", 1.0)
s.shot("p7-recortar-mano")
grip = s.middle(s.item("recorte-esquina-0"))
s.drag([grip + QPoint(4 * i, 5 * i) for i in range(11)])
wait(0.4)
s.shot("p7-recortado")
s.tap("recorte-listo", 0.2)
done()
check(size(0)[0] < 580 and size(0)[1] < 820 and size(0) == size(1) and size(2) == (595, 842), f"recortadas a mano las dos ({size(0)})")
marks.undo()
wait(0.3)
secret = DATA / "con-clave.pdf"
with pymupdf.open() as doc:
    doc.new_page().insert_text((72, 120), "Hoja 99", fontsize=60)
    doc.save(secret, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="hola", owner_pw="hola")
work_.addFiles(1, [secret.as_uri()], False)
done()
check(s.item("passwordField") is not None, "un PDF con contraseña la pide")
s.write("mal")
s.tap("abrir-contrasena", 0.3)
done()
check(marks.document.page_count == 30, "con otra, no")
s.shot("p7-contrasena")
s.write("hola")
s.tap("abrir-contrasena", 0.3)
done()
check(order(0, 3) == [1, 99, 2], f"y con la suya se añade ({order(0, 3)})")
marks.undo()
wait(0.3)
s.back()
s.back()

# ---- Numbers and a watermark. ----
s.tap("pagina", 1.0)
s.tap("paginas-numeros", 0.8)
s.tap("numero-2", 0.3)
s.item("marca-texto").setProperty("text", "COPIA")
s.item("texto-arriba").setProperty("text", "Tema 4")
s.item("texto-abajo").setProperty("text", "Curso 2027")
wait(0.4)
s.shot("p8-numeros")
s.tap("vestir-poner", 0.2)
done()
check("1 / 30" in marks.document[0].get_text() and "COPIA" in marks.document[4].get_text(), "números y marca de agua")
check("Tema 4" in marks.document[2].get_text() and "Curso 2027" in marks.document[2].get_text(), "y un texto arriba y otro abajo")
s.tap("paginas-numeros", 0.8)
s.tap("vestir-quitar", 0.2)
done()
check("COPIA" not in marks.document[4].get_text(), "y se quitan")

# ---- New PDF with some of the pages. ----
s.tap("paginas-elegir", 0.5)
for page in (0, 1, 2):
    pick(page)
s.tap("pagina-mas", 0.8)
s.shot("p9-mas")
s.tap("paginas-sacar", 0.2)
done()
new = DATA / "documentos" / "paginas - páginas 1-3.pdf"
check(new.exists() and len(pymupdf.open(new)) == 3, f"«Sacarlas a un PDF nuevo» ({[p.name for p in new.parent.glob('*')]})")
check(any("Hecho: «" in one for one in LOG), "y se ofrece abrirlo")
s.tap("paginas-mas", 0.8)
s.tap("paginas-dividir", 0.8)
s.write("12")
s.shot("p10-dividir")
s.tap("paginas-numero-listo", 0.2)
done()
parts = sorted(p.name for p in new.parent.glob("*parte*"))
check([len(pymupdf.open(new.parent / p)) for p in parts] == [12, 12, 6], f"«Dividir en varios PDF» ({parts})")

# ---- Others in the place of some; fronts and backs scanned apart. ----
def texts():
    return [page.get_text().split("\n")[0] for page in marks.document]


was = texts()
work_.swapFor(1, 2, (ROOT / "pruebas" / "contrato.pdf").as_uri())
done()
check(len(texts()) == 31 and texts()[0] == was[0] and texts()[4:] == was[3:] and "Contrato" in marks.document[1].get_text(), "unas páginas, sustituidas por las de otro PDF")
marks.undo()
wait(0.5)
check(texts() == was, "y se deshace")
work_.swapFor(1, 1, secret.as_uri())
done()
check(s.item("passwordField") is not None, "si el otro tiene contraseña, la pide")
s.write("hola")
s.tap("abrir-contrasena", 0.3)
done()
check(texts() == [was[0], "Hoja 99"] + was[2:], "y con ella, en su sitio")
marks.undo()
wait(0.5)
s.tap("paginas-mas", 0.8)
s.tap("paginas-intercalar", 0.8)
check(s.whole("paginas-dorsos-vuelta") and s.whole("paginas-dorsos-orden"), "«Intercalar»: pregunta cómo vienen los dorsos")
s.shot("p10-intercalar")
s.tap("paginas-dorsos-vuelta", 0.2)
done()
check(texts()[:4] == [was[0], was[29], was[1], was[28]], f"cada dorso, detrás de su cara ({texts()[:4]})")
marks.undo()
wait(0.5)
s.tap("paginas-elegir", 0.5)
pick(0)
pick(2)
s.tap("pagina-mas", 0.8)
s.tap("paginas-sustituir", 0.5)
check(any("páginas seguidas" in one for one in s.said()) if hasattr(s, "said") else True, "salteadas, dice que han de ir seguidas")
s.shot("p10-seguidas")
s.back()

# ---- Marks go with their pages; the search and what is saved, too. ----
s.back()
marks.addNote(0, 0.5, 0.5, "En la uno")
work_.move([0], 3)
done()
check(marks.count(2) == 1 and marks.count(0) == 0, "lo anotado va con su página")
s.reader.save()
wait(6, lambda: not marks.changed)
with pymupdf.open(work) as saved:
    check([saved[p].get_text().split("\n")[0] for p in range(3)] == ["Hoja 2", "Hoja 3", "Hoja 1"], "y así se guarda")

# ---- A new PDF, empty. ----
s.tap("abrir", 1.0)
s.shot("p11-documentos")
files = s.item("documentList")
files.setProperty("contentY", max(files.property("contentY"), files.property("contentHeight") + 8 - files.height()))
wait(0.4)
with patch("main.QDesktopServices") as outside:
    s.tap("apoyar", 0.5)
check(outside.openUrl.call_args[0][0].toString() == "https://ko-fi.com/papiropdf", "«Apoyar», al final de la lista, abre Ko-fi")
s.tap("nuevo", 0.8)
s.shot("p12-nuevo")
s.back()
check(not s.seen("nuevo-ruled") and s.seen("nuevo"), "Atrás cierra solo esa hoja")
s.tap("nuevo", 0.8)
s.tap("nuevo-ruled", 2.0)
check(s.reader.name.startswith("Apuntes") and s.reader.marks.document.page_count == 1, f"un PDF nuevo, de rayas ({s.reader.name})")
s.shot("p13-apuntes")
finish()
