"""Crear formulario: fields put with the finger, moved, changed and found.

    python pruebas/probar_crear.py [folder for the screenshots]
"""

import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, plain, wait
from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject

DATA.mkdir(exist_ok=True)
doc = pymupdf.open()
for number in range(3):
    page = doc.new_page(width=595, height=842)
    turn = 90 if number == 2 else 0  # a page kept on its side, and shown upright
    page.set_rotation(turn)

    def put(x, y, words, size=12):
        page.insert_text(pymupdf.Point(x, y) * page.derotation_matrix, words, fontsize=size, rotate=turn)

    put(60, 90, f"Solicitud {number + 1}", 18)
    for row, words in enumerate(("Nombre: ______________________________", "DNI: ____________________", "Fecha: ____/____/______")):
        put(60, 150 + 40 * row, words)
    page.draw_rect(pymupdf.Rect(60, 260, 72, 272) * page.derotation_matrix)
    put(80, 270, "Acepto las condiciones")
doc.save(DATA / "impreso.pdf")
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", DATA / "impreso.pdf")
work = s.reader.designer


def spot(x, y, page=0):
    """That point of the page (in points, as shown), in the window."""
    with s.reader.marks.lock:
        size = s.reader.marks.document[page].rect
    return plain(QMetaObject.invokeMethod(s.window, "sceneOf", Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", page),
                                          Q_ARG("QVariant", x / size.width), Q_ARG("QVariant", y / size.height)))


def fields(page=0):
    with s.reader.marks.lock:
        return [(w.field_name, w.field_type_string, tuple(round(v) for v in w.rect)) for w in s.reader.marks.document[page].widgets()]


def see(x, y):
    """That point of the page in the middle of the window, if it is low (a phone on its side)."""
    at = spot(x, y)
    if not 90 < at.y() < s.window.height() - 110:
        s.pages.setProperty("contentY", s.pages.property("contentY") + at.y() - s.window.height() / 2)
        wait(0.6)


def drag(a, b):
    see((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    a, b = spot(*a), spot(*b)
    s.drag([(a + (b - a) * n / 12).toPoint() for n in range(13)])
    wait(0.4)


def touch(x, y):
    see(x, y)
    s.tap_at(spot(x, y).toPoint())
    wait(0.4)


# ---- With the finger. ----
s.tap("documento", 0.8)
s.tap("menu-crear", 0.8)
check(s.state("designing") and s.whole("campo-tipo") and s.whole("campo-huecos") and s.whole("campo-fin"), "«Crear formulario» tiene su barra")
s.shot("f1-crear")
drag((110, 330), (400, 360))
check(len(fields()) == 1 and fields()[0][1] == "Text" and abs(fields()[0][2][2] - 400) < 5, f"arrastrar hace un campo a medida ({fields()})")
check(work.held is not None and s.whole("campo-cambiar") and s.whole("campo-quitar"), "queda cogido, con qué hacer con él")
s.shot("f2-puesto")
drag((250, 345), (250, 445))
check(abs(fields()[0][2][1] - 430) < 5 and len(fields()) == 1, f"el dedo lo mueve ({fields()})")
drag((400, 460), (450, 500))
check(abs(fields()[0][2][2] - 450) < 6 and abs(fields()[0][2][1] - 430) < 5, f"y de una esquina lo agranda ({fields()})")
s.tap("campo-duplicar", 0.5)
check(len(fields()) == 2 and len({f[0] for f in fields()}) == 2, "«Duplicar» pone otro debajo, con su nombre")
s.tap("campo-quitar", 0.5)
check(len(fields()) == 1 and work.held is None, "«Quitar» lo quita")

# ---- How it is. ----
touch(300, 460)
check(work.held is not None, "un toque lo coge")
s.tap("campo-cambiar", 0.8)
check(s.popup("fieldPanel") and s.whole("campo-hecho"), "«Cómo es»")
s.shot("f3-como-es")
s.item("campo-nombre").setProperty("text", "Nombre y apellidos")
s.tap("campo-obligatorio", 0.3)
s.item("campo-mas").clicked.emit()
wait(0.4)
s.shot("f4-mas")
s.tap("campo-hecho", 0.6)
check(not s.popup("fieldPanel") and fields()[0][0] == "Nombre y apellidos" and work.held["required"], f"se cambia ({fields()})")
s.window.goBack()
wait(0.4)
check(work.held is None and s.state("designing"), "Atrás lo suelta, sin salir")

# ---- One of each, with a touch. ----
s.tap("campo-tipo", 0.6)
check(s.popup("fieldTray") and s.whole("tipo-signature"), "la bandeja de tipos")
s.shot("f5-tipos")
s.tap("tipo-check", 0.5)
touch(66, 266)
check(any(f[0].startswith("Acepto las condiciones") for f in fields()), f"una casilla coge el nombre de lo que tiene al lado ({fields()})")
s.shot("f6-casilla")
s.window.goBack()
wait(0.3)
s.tap("campo-tipo", 0.6)
s.tap("tipo-radio", 0.5)
touch(100, 560)
touch(200, 560)
touch(300, 560)
options = [f for f in fields() if f[1] == "RadioButton"]
check(len(options) == 3 and len({f[0] for f in options}) == 1, f"las opciones seguidas son de la misma pregunta ({options})")
s.window.goBack()
wait(0.3)
for kind, x, y in (("combo", 100, 610), ("list", 300, 610), ("date", 100, 700), ("signature", 300, 700)):
    s.tap("campo-tipo", 0.6)
    s.tap("tipo-" + kind, 0.5)
    touch(x, y)
    check(work.held is not None and work.held["kind"] == kind, f"un toque pone: {kind}")
    if kind == "combo":
        s.tap("campo-cambiar", 0.8)
        s.item("campo-opciones").setProperty("text", "Bilbao\nOrtuella\n\nBilbao")
        s.item("campo-nombre").setProperty("text", "Nombre y apellidos")
        s.tap("campo-hecho", 0.5)
        check(s.popup("fieldPanel"), "un nombre repetido no vale, y lo dice")
        s.shot("f7-repetido")
        s.item("campo-nombre").setProperty("text", "Pueblo")
        s.tap("campo-hecho", 0.6)
        check(work.held["choices"] == "Bilbao\nOrtuella", "las opciones, una por línea")
    s.tap("campo-fin", 0.4)
s.shot("f8-todos")
count = len(fields())

# ---- Out of the mode, it is filled in as any other. ----
s.tap("campo-fin", 0.8)
check(not s.state("designing") and s.state("hasForm"), "«Listo» sale, y ya es un formulario que se rellena")
see(66, 266)
s.tap_at(spot(66, 266).toPoint())
wait(0.6)
with s.reader.marks.lock:
    ticked = [w.field_value for w in s.reader.marks.document[0].widgets() if w.field_type_string == "CheckBox"]
check(ticked and ticked[0] not in ("Off", False), f"la casilla se marca ({ticked})")

# ---- Every gap at once. ----
s.tap("documento", 0.8)
s.tap("menu-crear", 0.8)
s.tap("campo-huecos", 0.3)
check(wait(20, lambda: work.toSearch == 0 and len(fields(1)) >= 4), f"«Buscar huecos» los pone en todas las páginas ({fields(1)})")
check(len(fields(2)) >= 4, f"también en una girada ({fields(2)})")
check(len({f[0] for page in range(3) for f in fields(page) if f[1] != "RadioButton"}) ==
      len([f for page in range(3) for f in fields(page) if f[1] != "RadioButton"]), "cada uno con su nombre")
QMetaObject.invokeMethod(s.pages, "positionViewAtIndex", Q_ARG("int", 1), Q_ARG("int", 0))
wait(1)
s.shot("f9-huecos")
s.tap("campo-deshacer", 0.6)
check(not fields(1) and not fields(2) and len(fields()) == count, "un solo «Deshacer» los quita todos")

# ---- Over one already filled in: the name does not cover what it holds. ----
with s.reader.marks.lock:
    first = s.reader.marks.document[0]  # (held: a field dies with its page)
    text = next(w for w in first.widgets() if w.field_type_string == "Text")
    name, text.field_value = text.field_name, "Ane"
    text.update()
work._forget(None)
wait(0.5)
QMetaObject.invokeMethod(s.pages, "positionViewAtIndex", Q_ARG("int", 0), Q_ARG("int", 0))
wait(0.8)
s.shot("f10-relleno")
filled = [f["title"] for f in work.fields(0) if f["filled"]]
check(filled == [name.split(".")[-1]], f"solo el relleno calla su nombre ({filled}, {name})")
finish()
