"""Convertir: the PDF as Word, slides, a spreadsheet, text and pictures.

    python pruebas/probar_convertir.py [folder for the screenshots]
"""

import sys
import zipfile
from pathlib import Path

import openpyxl
import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QUrl

DATA.mkdir(exist_ok=True)
doc = pymupdf.open()
for number in range(3):
    page = doc.new_page(width=595, height=842)
    page.insert_text((60, 90), f"Informe {number + 1}", fontsize=20)
    page.insert_text((60, 130), "Un párrafo cualquiera de este informe, con su tilde y su eñe.", fontsize=11)
    if number == 1:
        for row, cells in enumerate((("Pieza", "Precio"), ("Tornillo", "1,50"), ("Tuerca", "12,25"))):
            for column, words in enumerate(cells):
                box = pymupdf.Rect(60 + 150 * column, 180 + 24 * row, 210 + 150 * column, 204 + 24 * row)
                page.draw_rect(box)
                page.insert_text((box.x0 + 6, box.y1 - 7), words, fontsize=11)
    if number == 2:
        page.insert_image(pymupdf.Rect(60, 200, 260, 400), filename=ROOT / "android" / "icono.png")
doc.save(DATA / "informe.pdf")
photo = pymupdf.open()
page = photo.new_page(width=595, height=842)
page.insert_image(page.rect, stream=doc[0].get_pixmap(dpi=100).tobytes("jpg"))
photo.save(DATA / "foto.pdf")
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", DATA / "informe.pdf")
before = (DATA / "informe.pdf").read_bytes()
answers, troubles = [], []
work = s.reader.converting
work.made.connect(lambda what: answers.append(dict(what)))
work.failed.connect(troubles.append)


def ask():
    s.tap("documento", 0.8)
    s.tap("menu-convertir", 0.8)
    check(s.popup("convertPanel") and s.whole("convertir-ya"), "«Convertir» se abre")


def make(kind):
    """Its file, saved."""
    ask()
    s.tap("convertir-" + kind, 0.3)
    answers.clear()
    if kind == "images":
        s.shot("c2-imagenes")
    s.tap("convertir-ya", 0.1)
    check(wait(20, lambda: answers), f"se convierte: {kind} ({troubles})")
    wait(0.5)
    if kind in ("excel", "images"):
        s.shot("c3-" + kind)
    check(s.whole("convertir-guardar") and s.whole("convertir-compartir"), "se puede guardar o compartir")
    target = Path(s.folder) / answers[0]["name"]
    check(work.save(QUrl.fromLocalFile(str(target)).toString()), "y se guarda")
    s.back()
    return target


def inside(path, part):
    with zipfile.ZipFile(path) as pack:
        return pack.read(part).decode()


ask()
s.shot("c1-convertir")
s.back()
check("párrafo cualquiera" in inside(make("word"), "word/document.xml"), "el Word tiene el texto")
check("Informe 1" in inside(make("powerpoint"), "ppt/slides/slide1.xml"), "el PowerPoint, sus páginas")
book = openpyxl.load_workbook(make("excel"))
check([[c.value for c in row] for row in book.worksheets[0].rows][1:] == [["Tornillo", 1.5], ["Tuerca", 12.25]], "el Excel, la tabla con números de verdad")
check("Informe 3" in make("text").read_text(encoding="utf-8"), "el texto, entero")
with zipfile.ZipFile(make("images")) as pack:
    names = pack.namelist()
check(len(names) == 3 and all(name.endswith(".jpg") for name in names), f"cada página en su imagen, en un .zip ({names})")
check(make("photos").suffix == ".png", "la única foto sale sola, sin .zip")

# ---- Some pages; what cannot be. ----
ask()
s.tap("convertir-esta", 0.3)
s.tap("convertir-images", 0.3)
answers.clear()
s.tap("convertir-ya", 0.1)
check(wait(10, lambda: answers) and answers[0]["files"] == 1, f"solo esta página ({answers})")
wait(0.3)
check(work.share() and s.popup("convertPanel"), "se comparte")
s.tap("convertir-otra", 0.5)
s.tap("convertir-algunas", 0.3)
s.item("convertir-paginas").setProperty("text", "2-9")
s.tap("convertir-ya", 0.5)
check(troubles == ["pages"], "unas páginas que no hay: lo dice")
s.item("convertir-paginas").setProperty("text", "1")
s.tap("convertir-excel", 0.3)
s.tap("convertir-ya", 0.1)
check(wait(10, lambda: troubles[1:] == ["nothing"]), f"sin tablas, lo dice ({troubles})")
wait(0.3)
s.shot("c4-sin-tablas")
s.back()
check(not s.popup("convertPanel") and wait(3, lambda: not (DATA / "nada").exists() and not work.folder.exists()), "al cerrar no queda nada en el móvil")
check((DATA / "informe.pdf").read_bytes() == before and not s.reader.marks.changed, "y el PDF abierto no cambia")

# ---- A scan has no words yet. ----
s.open(DATA / "foto.pdf")
work = s.reader.converting
work.failed.connect(troubles.append)
troubles.clear()
ask()
s.tap("convertir-word", 0.3)
s.tap("convertir-ya", 0.1)
check(wait(10, lambda: troubles), f"un escaneado manda a reconocer antes ({troubles})")
wait(0.4)
s.shot("c5-escaneado")
s.tap("convertir-reconocer", 0.8)
check(s.popup("recognizePanel"), "y lleva a «Reconocer texto»")
finish()
