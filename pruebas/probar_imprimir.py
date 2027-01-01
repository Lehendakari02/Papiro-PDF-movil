"""«Imprimir»: which pages, how many on each sheet, and what is handed to Android.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_imprimir.py [CARPETA]
"""

import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QObject

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "para imprimir.pdf"
with pymupdf.open() as doc:
    for n in range(7):
        page = doc.new_page()
        page.insert_text((80, 120), f"HOJA {n + 1}", fontsize=40)
        page.draw_rect((60, 60, 535, 780), width=2)
    page = doc[1]
    page.set_rotation(90)  # kept on its side, written to be read as it is seen
    page.insert_text(pymupdf.Point(300, 300) * page.derotation_matrix, "TUMBADA", fontsize=40, rotate=90)
    field = pymupdf.Widget()
    field.field_name, field.field_type, field.rect = "nombre", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(80, 200, 300, 230)
    field.field_value = "Rellenado"
    doc[0].add_widget(field)
    doc.save(work)
s.open(work)
marks, printing = s.reader.marks, s.reader.printing
marks.addNote(0, 0.5, 0.5, "Una nota mía")
note = DATA / "papiro-imprimir.txt"


def sent():
    """What Android would be given: (path, sides), and the note is taken."""
    check(wait(20, note.exists), "sale hacia la impresora")
    path, count, trouble, *_ = note.read_text(encoding="utf-8").split("\n")
    note.unlink()
    check(trouble != "", "con lo que hay que decir si el móvil no puede")
    return path, int(count)


def ask():
    s.tap("documento", 0.8)
    s.tap("menu-imprimir", 0.8)
    check(s.popup("printPanel"), "el menú abre «Imprimir»")


def says():
    return s.window.findChild(QObject, "imprimir-dice").property("text")


ask()
check("7" in says(), f"dice cuánto papel sale ({says()})")
s.shot("p1-imprimir")
s.tap("imprimir-ya", 0.5)
path, count = sent()
wait(0.6)
check(not s.popup("printPanel"), "y el panel se quita")
with pymupdf.open(path) as out:
    check(count == out.page_count == 7 and path.endswith("para imprimir.pdf"), "todas, con el nombre del PDF")
    check("Rellenado" in out[0].get_text() and not list(out[0].widgets()) and not list(out[0].annots()),
          "lo rellenado y las marcas ya son parte de la página")
    drawn = out[0].get_pixmap().samples
check(marks.document[0].first_widget is not None and s.reader.pageCount == 7, "el PDF abierto no cambia")

ask()
s.tap("imprimir-notas", 0.4)
s.tap("imprimir-algunas", 0.6)
s.window.findChild(QObject, "imprimir-paginas").setProperty("text", "1-9")
wait(0.3)
s.tap("imprimir-ya", 0.6)
check(s.popup("printPanel") and "1-3, 7" in says(), "unas páginas que no hay se dicen")
s.window.findChild(QObject, "imprimir-paginas").setProperty("text", "1, 3-5")
wait(0.3)
s.tap("imprimir-ya", 0.5)
path, count = sent()
with pymupdf.open(path) as out:
    check([page.get_text().split("\n")[0] for page in out] == ["HOJA 1", "HOJA 3", "HOJA 4", "HOJA 5"], "solo las pedidas")
    check(out[0].get_pixmap().samples != drawn and "Rellenado" in out[0].get_text(), "sin mis marcas, pero con lo rellenado")
wait(0.6)

ask()
s.tap("imprimir-caben-4", 0.3)
s.tap("imprimir-marco", 0.3)
check("2" in says(), f"cuatro por cara: dos caras ({says()})")
s.shot("p2-cuatro")
s.tap("imprimir-ya", 0.5)
path, count = sent()
with pymupdf.open(path) as out:
    check(count == 2 and all(f"HOJA {n}" in out[0].get_text() for n in range(1, 5)), "las cuatro primeras, en la primera")
    turned = next(b for b in out[0].get_drawings() if 200 < b["rect"].width < 260 and b["rect"].height < b["rect"].width)
    check(turned["rect"].width > 1.3 * turned["rect"].height and "TUMBADA" in out[0].get_text(), "la que está tumbada, entera y derecha")
    out[0].get_pixmap(dpi=60).save(s.folder / "p3-hoja-de-cuatro.png")
wait(0.6)

ask()
s.tap("imprimir-folleto", 0.4)
check("4" in says(), f"un folleto de 7 páginas: 4 caras ({says()})")
s.shot("p4-folleto")
s.tap("imprimir-ya", 0.5)
path, count = sent()
with pymupdf.open(path) as out:
    check(count == 4 and out[0].rect.width > out[0].rect.height, "con el papel tumbado")
    check("HOJA 1" in out[0].get_text() and "HOJA 7" not in out[0].get_text() and "HOJA 7" in out[1].get_text(),
          "en la portada, la primera; el orden, el de doblarlo")
    out[1].get_pixmap(dpi=60).save(s.folder / "p5-hoja-de-folleto.png")
wait(0.6)
ask()
check(printing.options()["perSheet"] == 0, "recuerda cómo se imprimió la última vez")
s.tap("imprimir-caben-1", 0.3)
s.tap("imprimir-pares", 0.3)
check("3" in says(), f"solo las pares ({says()})")

# ---- A poster. ----
s.tap("imprimir-algunas", 0.6)
s.window.findChild(QObject, "imprimir-paginas").setProperty("text", "3")
s.window.findChild(QObject, "imprimir-paginas").setProperty("focus", False)
wait(0.3)
s.tap("imprimir-poster", 0.4)
check(s.seen("imprimir-hojas-3"), "el póster deja elegir cuántas hojas")
check("4" in says(), f"2 × 2: cuatro caras ({says()})")
s.shot("p9-poster")
s.tap("imprimir-ya", 0.5)
path, count = sent()
with pymupdf.open(path) as out:
    check(count == out.page_count == 4 and "3: 1-1" in out[0].get_text() and "3: 2-2" in out[3].get_text(), "cada hoja dice cuál es")
    out[0].get_pixmap(dpi=60).save(s.folder / "p10-hoja.png") if hasattr(s, "folder") else None
    spans = [x for b in out[0].get_text("dict")["blocks"] for l in b.get("lines", ()) for x in l["spans"] if "HOJA" in x["text"]]
    check(spans and spans[0]["size"] > 60, "y la letra sale mucho más grande")
finish()
