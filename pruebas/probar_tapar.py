"""Tapar datos: the boxes, the personal data, and nothing left in the file.

    python pruebas/probar_tapar.py [folder for the screenshots]
"""

import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, plain, wait
from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject

LINES = ("Solicitante: Lucía Martín Ferrer", "DNI: 12345678Z", "Teléfono: 612 345 678", "Correo: lucia@ejemplo.es",
         "Cuenta: ES91 2100 0418 4502 0005 1332", "Referencia: 12345678A", "Esto se queda como está")


def letter(name, turn=0):
    doc = pymupdf.open()
    for number in range(3):
        page = doc.new_page(width=595, height=842)
        for row, line in enumerate(LINES if number != 1 else LINES[1:2]):
            page.insert_text((60, 260 + 34 * row), line, fontsize=15)
        page.set_rotation(turn)
    doc.save(DATA / name)
    return DATA / name


DATA.mkdir(exist_ok=True)
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", letter("carta.pdf"))


def text(page):
    with s.reader.marks.lock:
        return s.reader.marks.document[page].get_text()


def covers():
    return s.state("covers")


def place(words, page=0):
    """Both corners of those words, in the window."""
    with s.reader.marks.lock:
        sheet = s.reader.marks.document[page]
        rect, size = sheet.search_for(words)[0], sheet.rect
        if sheet.rotation:
            rect = (rect * sheet.rotation_matrix).normalize()
    return [plain(QMetaObject.invokeMethod(s.window, "sceneOf", Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", page),
                                           Q_ARG("QVariant", x / size.width), Q_ARG("QVariant", y / size.height)))
            for x, y in ((rect.x0, rect.y0), (rect.x1, rect.y1))]


def across(words):
    a, b = place(words)
    if b.y() > s.window.height() - 90:  # on its side: the line is further down
        s.pages.setProperty("contentY", s.pages.property("contentY") + b.y() - s.window.height() / 2)
        wait(0.5)
        a, b = place(words)
    s.drag([(a + (b - a) * n / 12).toPoint() for n in range(13)])
    wait(0.3)


# ---- With the finger. ----
s.tap("documento", 0.8)
s.tap("menu-tapar", 0.8)
check(s.state("covering") and s.whole("tapar-buscar") and s.whole("tapar-listo"), "«Tapar datos» tiene su barra")
s.shot("t1-tapar")
across("Lucía Martín Ferrer")
check(len(covers()) == 1 and s.seen("tapar-caja"), "el dedo marca una caja")
across("612 345 678")
check(len(covers()) == 2 and "Lucía" in text(0), "y otra; todavía no se ha tapado nada")
s.shot("t2-cajas")
a, b = place("612 345 678")
s.tap_at(((a + b) / 2).toPoint())
check(len(covers()) == 1, "un toque en una la quita")
s.tap("tapar-listo", 0.6)
check(s.popup("coverQuestion"), "salir con cajas sin tapar, avisa")
s.shot("t3-aviso")
s.tap("tapar-si", 0.4)
check(wait(5, lambda: "Lucía" not in text(0)) and "Solicitante" in text(0), "«Tapar» lo borra de verdad, y solo eso")
wait(0.6)
check(not covers(), "y las cajas pasan a la página")
s.shot("t4-tapado")

# ---- Buscar datos. ----
s.tap("tapar-buscar", 0.8)
work = s.reader.covering
check(wait(5, lambda: not work.looking and work.found), "«Buscar datos» los encuentra")
wait(0.4)
kinds = [(one["kind"], one["sure"], one["pages"]) for one in work.found]
check([k for k, sure, _ in kinds if sure] == ["id", "phone", "email", "account"], f"DNI, teléfono, correo y cuenta ({kinds})")
check(next(p for k, _s, p in kinds if k == "id") == [1, 2, 3], "cada uno una vez, con sus páginas")
check(not work.found[-1]["sure"], "y lo dudoso, al final")
s.shot("t5-datos")
check(s.whole("tapar-elegidos"), "con su botón a la vista")
s.tap("tapar-texto", 0.4)
s.write("Referencia")
check(wait(5, lambda: not work.looking and work.found and work.found[0]["kind"] == "text"), "también lo que se escriba")
wait(0.5)
s.shot("t6-escrito")
s.tap("dato-0", 0.3)  # not that
s.tap("tapar-elegidos", 0.8)
check(len(covers()) == 3 + 2 + 2 + 2, f"lo elegido queda marcado para mirarlo ({len(covers())})")
s.shot("t7-elegidos")
s.tap("tapar-ya", 0.4)
check(wait(6, lambda: not covers()), "y se tapa todo de una vez")
left = " ".join(text(n) for n in range(3))
check(not any(w in left for w in ("12345678Z", "612 345", "lucia@", "ES91")) and "Referencia" in left and "como está" in left,
      "fuera los datos; lo demás sigue")
s.reader.marks.undo()
check(wait(4, lambda: "12345678Z" in text(2)), "«Deshacer» lo devuelve de una vez")
s.reader.marks.redo()
check(wait(4, lambda: "12345678Z" not in text(2)), "y «Rehacer» lo vuelve a tapar")
s.tap("tapar-listo", 0.5)
check(not s.state("covering"), "«Listo» sale")

# ---- In the file, nothing is left; and it can be drawn after. ----
s.reader.save()
check(wait(8, lambda: not s.reader.marks.changed), "se guarda")
raw = pymupdf.open(DATA / "carta.pdf")
everything = b"".join(raw.xref_stream(x) or b"" for x in range(1, raw.xref_length()) if raw.xref_is_stream(x))
read = "".join(page.get_text() for page in raw)
check("12345678Z" not in read and b"12345678Z" not in everything and b"Luc" not in everything, "y en el archivo no queda ni rastro")
check(raw[0].get_pixmap().pixel(100, 100) == (255, 255, 255), "con la página entera")
s.shot("t8-guardado")

# ---- A page turned round. ----
s.open(letter("girada.pdf", 90))
wait(0.8)
s.tap("documento", 0.8)
s.tap("menu-tapar", 0.8)
across("612 345 678")
s.tap("tapar-ya", 0.4)
check(wait(5, lambda: "612 345 678" not in text(0)) and "12345678Z" in text(0) and "lucia@" in text(0),
      "en una página girada, tapa donde se marca")
s.shot("t9-girada")
finish()
