"""The reading screen, second part: PDF with a password or damaged, turning
the phone, links, how to search, another colour for a mark, and Android's Back
with every panel.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_lector.py [CARPETA]
"""

import sys

import pymupdf
from pantalla import DATA, LOG, ROOT, Screen, check, finish, main, wait
from PySide6.QtCore import QPoint, QUrl

folder = sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas"
s = Screen(folder)
boe = main.sample()


def pdf(name, pages=3, **options):
    doc = pymupdf.open()
    for number in range(pages):
        doc.new_page().insert_text((72, 120), f"Página {number + 1} de {name}", fontsize=22)
    path = DATA / name
    doc.save(path, **options)
    return path


# ---- A PDF with a password. ----
locked = pdf("secreto.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="clave1", owner_pw="clave2")
check(not s.opener.open(locked), "un PDF con contraseña no se abre sin ella")
wait(0.8)
check(s.popup("passwordDialog"), "la pide")
s.shot("l1-contrasena")
s.write("mala")
s.tap("abrir-contrasena", 1.2)
check(s.popup("passwordDialog") and s.reader.name != "secreto", "si no es, la vuelve a pedir")
s.shot("l2-contrasena-mal")
check(s.back(), "atrás la cierra")
check(not s.popup("passwordDialog"), "y no sale de la app")
s.opener.open(locked)
wait(0.8)
s.write("clave1")
s.enter()
check(wait(5, lambda: s.reader.name == "secreto"), "con la buena se abre")
s.fit()
s.shot("l3-abierto")
s.window.setProperty("searching", True)
s.write("")
number = s.reader.search("secreto")
found = []
s.reader.searchFound.connect(lambda n, h: found.extend(one["page"] for one in h))
check(wait(5, lambda: len(found) == 3), "se puede buscar en él")
s.window.setProperty("searching", False)
s.reader.marks.addNote(0, 0.5, 0.5, "Con clave")
s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "y se guarda")
with pymupdf.open(locked) as doc:
    check(doc.needs_pass and doc.authenticate("clave1") and "Con clave" in
          [a.info["content"] for a in doc[0].annots()], "sigue con su contraseña y con la nota")
check(s.open(locked), "abierto otra vez sin cerrar la app, no la vuelve a pedir")

# ---- What cannot be opened says why. ----
broken = DATA / "roto.pdf"
broken.write_bytes(b"%PDF-1.7\nnada de nada")
picture = DATA / "foto.pdf"
pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40))
pixmap.clear_with(200)
picture.write_bytes(pixmap.tobytes("png"))
for path, words in ((broken, "roto.pdf"), (picture, "foto.pdf"), (DATA / "no-esta.pdf", "No se encuentra")):
    LOG.clear()
    check(not s.opener.open(path), f"{path.name} no se abre")
    wait(0.6)
    check(any("Aviso:" in line and words in line for line in LOG), "y se dice")
s.shot("l4-no-se-abre")
check(s.reader.name == "secreto", "lo que había sigue abierto")

# At the start, with nothing on the screen yet.
main.settings().setValue("ultimo", str(locked))
fresh = main.Opener()
check(fresh.first(), "al abrir la app con el último protegido, sale una pantalla")
check(wait(4, lambda: any(p.objectName() == "passwordDialog" and p.property("opened")
                          for p in fresh.engine.rootObjects()[0].findChildren(main.QObject))), "que pide la contraseña")
check(main.settings().value("ultimo") == str(locked), "y sigue siendo el último")
fresh.inbox.stop()
fresh.engine.rootObjects()[0].close()

# ---- Turning the phone keeps the place. ----
s.open(boe)
s.go(19)
wait(0.6)
upright = s.window.width(), s.window.height()
for size in ((upright[1], upright[0]), upright, (upright[1], upright[0]), upright):
    s.fit(size)
    check(s.page == 19, f"al girar a {size[0]}x{size[1]} sigue en la página 20 (está en la {s.page + 1})")
    if size != upright:
        s.shot("l5-girado")

# ---- Links of the PDF. ----
s.go(0)
page = s.reader.document[0]
link = next(l for l in page.get_links() if l["from"].width > 100 and l["page"] > 1)
box, target = link["from"], link["page"]
at = s.bring(0, (box.x0 + 60) / page.rect.width, (box.y0 + box.y1) / 2 / page.rect.height)
before = s.pages.property("contentY")
s.tap_at(at, 1.2)
check(s.page == target or s.page == target - 1, f"tocar un enlace lleva a su sitio ({s.page + 1}, esperada {target + 1})")
check(s.state("barsShown"), "sin ocultar las barras")
s.shot("l6-enlace")
s.tap("deshacer-aviso", 1)
check(s.page == 0 and abs(s.pages.property("contentY") - before) < 3, "«Volver» devuelve al sitio de antes")
web = DATA / "web.pdf"
doc = pymupdf.open()
doc.new_page().insert_text((72, 300), "https://www.boe.es", fontsize=20)
doc[0].insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(72, 280, 260, 306), "uri": "https://www.boe.es/"})
doc.save(web)
s.open(web)
s.tap_at(s.bring(0, 150 / 595, 293 / 842), 1.2)
check(s.popup("linkQuestion"), "un enlace a una web pregunta antes de salir de la app")
s.shot("l7-enlace-web")
check(s.back() and not s.popup("linkQuestion"), "atrás lo cierra")

# ---- Searching: whole word, accents and capitals. ----
s.open(boe)
s.go(0)
s.tap("buscar")
s.write("articulo")
s.enter()
check(wait(20, lambda: s.state("searchDone")), "busca «articulo»")
loose = len(s.state("hits"))
s.shot("l8-buscar-opciones")
check(s.whole("palabra-completa") and s.whole("tildes-mayusculas"), "las dos opciones se ven enteras")
s.tap("palabra-completa", 0.3)
check(wait(20, lambda: s.state("searchDone")), "busca otra vez")
whole = len(s.state("hits"))
check(0 < whole < loose, f"«Palabra completa» deja fuera «artículos» ({loose} → {whole})")
s.tap("tildes-mayusculas", 0.3)
wait(20, lambda: s.state("searchDone"))
wait(0.3)
exact = len(s.state("hits"))
check(exact < whole, f"«Tildes y mayúsculas» no encuentra «Artículo» con «articulo» ({exact})")
s.tap("palabra-completa", 0.2)
s.tap("tildes-mayusculas", 0.2)
s.tap("volver")

# ---- Another colour for something marked. ----
s.go(19)
wait(0.6)
LOG.clear()
marks = s.reader.marks
place = marks.wordCentre(19, 0.5, 0.3)
word = marks.wordAt(19, *place)
marks.markText("highlight", 19, word["start"], 19, word["stop"], "#ffeb3b")
name = marks.markAt(19, *place)["name"]
wait(0.8)
s.tap_at(s.bring(19, *place), 1.2)
check(s.seen("cambiar-1"), "tocar lo resaltado ofrece otros colores")
check(s.whole("markMenu"), "el menú cabe entero en la pantalla")
s.shot("l9-cambiar-color")
s.tap("cambiar-1", 1)
now = s.reader.pieces.hold(19, name)
check(now["color"] == "#81c784" and now["name"] == name, "un toque lo cambia")
check(marks.count(19) == 1, "sin dejar el de antes")
marks.undo()
check(s.reader.pieces.hold(19, name)["color"] == "#ffeb3b", "y se puede deshacer")
marks.undo()

# ---- Android's Back closes every panel, and never the app. ----
for button, panel in (("indice", "outlinePanel"), ("pagina", "thumbs"), ("aspecto", "tones"),
                      ("documento", "docMenu"), ("pageButton", "goTo")):
    s.tap(button, 0.9)
    check(s.popup(panel), f"«{button}» abre su panel")
    check(s.back(), f"atrás con «{panel}» abierto no saca de la app")
    check(not s.popup(panel), "y lo cierra")
s.tap("anotar", 0.6)
s.tap("lapiz-color", 0.6)
check(s.popup("penColours") and s.back() and not s.popup("penColours") and s.state("drawing"),
      "atrás cierra los colores y se sigue dibujando")
check(s.back() and not s.state("drawing"), "y otra vez deja de dibujar")

# ---- What is written in a note is never lost by closing it. ----
blank = s.scene(19, 0.03, 0.45)
s.hold_at(QPoint(max(6, blank.x()), s.window.height() // 2))
check(s.popup("noteEditor"), "nota nueva")
s.write("No me pierdas")
s.back()
wait(0.5)
check(marks.count(19) == 1, "atrás guarda lo escrito en la nota")
marks.undo()
s.hold_at(QPoint(max(6, blank.x()), s.window.height() // 2))
s.write("Fuera")
cancel = next(i for i in s.items() if i.isVisible() and i.property("text") == "Cancelar")
s.tap_at(s.middle(cancel), 1)
check(marks.count(19) == 0, "«Cancelar» no la pone")

finish()
