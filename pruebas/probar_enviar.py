"""Preparar para enviar: the copy, lighter, fixed, with a password or PDF/A.

    python pruebas/probar_enviar.py [folder for the screenshots]
"""

import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, plain, wait
from PySide6.QtCore import QObject, QUrl

EXAMPLES = ROOT / "papiro" / "tests" / "ejemplos"


def heavy(name):
    """A letter with a big photo, a note and a field filled in."""
    doc = pymupdf.open()
    for number in range(3):
        page = doc.new_page(width=595, height=842)
        big = pymupdf.open(ROOT / "pruebas" / "boe.pdf")[number].get_pixmap(dpi=400)
        page.insert_image(page.rect, stream=big.tobytes("jpg", jpg_quality=95))
        page.insert_text((60, 60), f"Hoja {number + 1}")
    doc[0].add_text_annot((100, 100), "Una nota").update()
    field = pymupdf.Widget()
    field.field_name, field.field_type, field.rect = "nombre", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(100, 200, 300, 225)
    field.field_value = "Lucía"
    doc[0].add_widget(field)
    doc.set_metadata({"author": "Lucía", "title": "Carta"})
    doc.save(DATA / name)
    return DATA / name


DATA.mkdir(exist_ok=True)
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", heavy("Petición de beca (ñ).pdf"))
before = (DATA / "Petición de beca (ñ).pdf").read_bytes()
answers = []


def ask():
    s.tap("documento", 0.8)
    s.tap("menu-enviar", 0.8)
    global work
    work = s.reader.sending
    check(s.popup("sendPanel") and wait(8, lambda: work.found), "«Preparar para enviar» mira el documento")
    wait(0.5)


def reach(name, pause=0.4):
    """On a small screen the panel scrolls."""
    body = s.item("enviar-cuerpo")
    for _ in range(12):
        if s.whole(name):
            if s.middle(s.item(name)).y() < s.middle(s.item("enviar-preparar")).y() - 40:
                break
        body.setProperty("contentY", min(body.property("contentY") + 90, max(0, body.property("contentHeight") - body.height())))
        wait(0.15)
    s.tap(name, pause)


def panel():
    return s.window.findChild(QObject, "sendPanel")


def make(seconds=30):
    s.tap("enviar-preparar", 0.1)
    ok = wait(seconds, lambda: plain(panel().property("done")) is not None or panel().property("trouble"))
    wait(0.5)
    return plain(panel().property("done")) if ok else None


def copy(name):
    target = DATA / name
    target.unlink(missing_ok=True)
    check(work.save(QUrl.fromLocalFile(str(target)).toString()) and target.exists(), "se guarda donde se diga")
    return pymupdf.open(target)


# ---- As it comes: fixed, without hidden data and lighter. ----
ask()
check(work.found["fields"] == 1 and work.found["annotations"] == 1 and work.found["hidden"] >= 1, "dice lo que tiene")
check(s.whole("enviar-preparar"), "con su botón a la vista")
s.shot("v1-preparar")
how = make()
check(how and how["after"] < how["before"] / 2, f"pesa mucho menos ({how})")
check(s.whole("enviar-guardar") and s.whole("enviar-compartir"), "guardar o compartir")
s.shot("v2-lista")
doc = copy("enviada.pdf")
first = doc[0]
check(not list(first.widgets()) and not list(first.annots()) and "Lucía" in first.get_text(), "lo rellenado queda en la página")
check(not doc.metadata["author"] and doc.page_count == 3, "sin el autor, y con todas las hojas")
check(work.name == "Peticion_de_beca_n.pdf", f"con un nombre que admite cualquier sede ({work.name})")
s.tap("enviar-compartir", 0.6)
check(not s.popup("sendPanel") and (DATA / "compartir" / work.name).exists(), "«Compartir» la presta a la otra app")
wait(0.5)
check(not list((DATA / "enviar").glob("*.pdf")), "y no se queda ninguna copia en el móvil")
check((DATA / "Petición de beca (ñ).pdf").read_bytes() == before, "el PDF abierto no cambia")

# ---- No more than 1 MB, asking for a password. ----
ask()
reach("enviar-peso-1")
reach("enviar-clave-1", 0.8)
check(not s.item("enviar-preparar").isEnabled(), "sin escribir la contraseña no se puede")
s.shot("v3-clave")
s.write("piña7")
check(s.item("enviar-preparar").isEnabled() and s.seen("enviar-palabra"), "se escribe a la vista")
s.shot("v4-escrita")
how = make()
check(how and how["after"] <= 1_048_576 and not how["over"], f"cabe en 1 MB ({how})")
doc = copy("cerrada.pdf")
check(doc.needs_pass and not doc.authenticate("otra") and doc.authenticate("piña7"), "y pide su contraseña")
s.back()
wait(0.4)
ask()
check(panel().property("weight") == 1 and panel().property("lock") == 0, "recuerda lo elegido, menos la contraseña")

# ---- Anyone opens it, but not everything may be done. ----
reach("enviar-clave-2", 0.8)
reach("enviar-no-print")
s.shot("v5-limites")
reach("enviar-palabra", 0.6)
s.write("clave")
make()
doc = copy("limitada.pdf")
check(not doc.needs_pass and not doc.permissions & pymupdf.PDF_PERM_PRINT and not doc.permissions & pymupdf.PDF_PERM_COPY
      and doc.permissions & pymupdf.PDF_PERM_FORM, "se abre, sin dejar imprimir ni copiar")
s.back()

# ---- PDF/A; and what comes with a password goes without it. ----
s.open(EXAMPLES / "boe.pdf")
ask()
reach("enviar-pdfa")
check(not s.seen("enviar-clave-1"), "un PDF/A no lleva contraseña")
s.shot("v6-pdfa")
how = make(60)
check(how and (how["pdfa"] or how["missing"]), f"PDF/A, o dice por qué no ({how})")
s.shot("v7-pdfa-lista")
s.back()
s.open(EXAMPLES / "formulario-xfa-dinamico.pdf")
ask()
make()
check(panel().property("trouble") != "" and not work.busy, "un formulario de Adobe no se puede, y lo dice")
s.shot("v8-no-se-puede")
check(wait(5, lambda: not list(work.folder.iterdir())), "de la copia no queda nada en el móvil")
finish()
