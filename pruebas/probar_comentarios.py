"""«Anotar»: a wavy line, comments, answers to other people's notes, links and pictures.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_comentarios.py [CARPETA]
"""

import shutil
import sys

import pymupdf
from pantalla import DATA, LOG, ROOT, Screen, check, finish, wait
from PySide6.QtCore import Q_ARG, QMetaObject
from PySide6.QtGui import QColor, QImage, QPainter

from app.core.drawing import page_drawings
from app.core.notes import page_notes
from app.core.page_links import page_links

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "comentarios.pdf"
shutil.copy(ROOT / "pruebas" / "contrato.pdf", work)
# What another program wrote: a note, and a mark with something said on it.
with pymupdf.open(work) as doc:
    note = doc[0].add_text_annot((480, 60), "¿Esto está bien?")
    note.set_info(title="Ana", content="¿Esto está bien?", modDate="D:20261225103000+01'00'")
    note.update()
    doc.saveIncr()
s.open(work)
marks = s.reader.marks
r = marks.document[0].rect


def drawn(page=0):
    with s.reader.lock:
        return page_drawings(marks.document, page)


def notes(page=0):
    with s.reader.lock:
        return page_notes(marks.document, page)


def links(page=0):
    with s.reader.lock:
        return page_links(marks.document, page)


def call(name, *args):
    QMetaObject.invokeMethod(s.window, name, *(Q_ARG("QVariant", a) for a in args))
    wait(0.5)


def choose(count, first=0):
    """Selects some words of the page, as the finger does."""
    words = [w for w in marks.document[0].get_text("words") if len(w[4]) > 4]
    word = words[first]
    fx, fy = (word[0] + word[2]) / 2 / r.width, (word[1] + word[3]) / 2 / r.height
    s.bring(0, fx, max(0, fy - 0.1))
    there = marks.wordAt(0, fx, fy)
    call("setSelection", {"page": 0, "start": there["start"], "endPage": 0, "stop": there["start"] + count})
    wait(0.5)
    return fx, fy


# ---- The card of the selected text, and the wavy line. ----
choose(12)
check(all(s.whole(n) for n in ("color-0", "color-otro", "subrayar", "ondulado", "tachar", "nota", "enlace", "copiar")),
      "todo lo de lo elegido cabe")
s.shot("c1-elegido")
s.tap("ondulado", 0.8)
check(drawn()[-1].kind == "squiggly" and "Aviso: Ondulado" in LOG, "«Ondulado» lo subraya así")
choose(9, 2)
s.tap("color-otro", 0.8)
s.tap("color-tono", 0.4)
s.tap("color-usar", 0.8)
check(drawn()[-1].kind == "highlight" and len(drawn()) == 2, "y con «+», de cualquier color")

# ---- A comment on a mark of one's own. ----
mark = drawn()[-1]
x0, y0, x1, y1 = mark.rects[0]
place = (x0 + x1) / 2 / r.width, (y0 + y1) / 2 / r.height
s.tap_at(s.bring(0, *place), 0.9)
check(s.seen("comentar"), "una marca se puede comentar")
s.tap("comentar", 0.9)
check(s.popup("conversation"), "se abre donde escribirlo")
s.write("Preguntar esto")
s.shot("c2-comentar")
s.tap("comentario-guardar", 0.8)
check(drawn()[-1].comment == "Preguntar esto", "y queda en la marca")
check(s.state("picked") is not None and s.seen("comentario-pieza"), "se lee al tocarla")
s.shot("c3-comentada")
s.tap("comentar", 0.9)
s.write(" mañana")
check(s.back() and drawn()[-1].comment == "Preguntar esto mañana", "atrás guarda lo escrito")
marks.undo()
wait(0.4)
check(drawn()[-1].comment == "Preguntar esto", "«Deshacer» lo devuelve")
s.tap("comentar", 0.9)
s.tap("comentario-borrar", 0.8)
check(drawn()[-1].comment == "", "y se puede borrar")
s.back()

# ---- Somebody else's note: read, answered, corrected. ----
ana = notes()[0]
at = (ana.rect[0] + ana.rect[2]) / 2 / r.width, (ana.rect[1] + ana.rect[3]) / 2 / r.height
s.tap_at(s.bring(0, *at), 0.9)
check(s.popup("conversation") and s.seen("mensaje-0"), "la nota de otra persona se abre")
check("Ana" in str(s.reader.comments.read(0, ana.name)["messages"][0]["author"]), "dice de quién es")
s.tap("comentario-texto", 0.4)
s.write("Sí, lo está")
s.tap("comentario-nombre", 0.4)
s.write("Julia")
s.shot("c4-responder")
s.tap("comentario-guardar", 0.8)
thread = notes()[0].thread
check(len(thread) == 2 and thread[1].text == "Sí, lo está" and thread[1].author == "Julia", "se responde, con el nombre")
s.tap_at(s.bring(0, *at), 0.9)
check(s.seen("mensaje-1"), "la respuesta se ve debajo")
s.shot("c5-conversacion")
s.tap("mensaje-1", 0.6)
s.write(" ya")
s.tap("comentario-guardar", 0.8)
check(notes()[0].thread[1].text == "Sí, lo está ya", "una respuesta se corrige")
s.tap_at(s.bring(0, *at), 0.9)
s.tap("comentario-texto", 0.4)
s.write("nada")
s.tap("comentario-cancelar", 0.8)
check(len(notes()[0].thread) == 2, "«Cancelar» no pone nada")
s.tap_at(s.bring(0, *at), 0.9)
s.tap("mensaje-1", 0.6)
s.tap("comentario-borrar", 0.8)
check(len(notes()) == 1 and len(notes()[0].thread) == 1, "y se borra")

# ---- Links. ----
before = len(links())
fx, fy = choose(9, 4)
s.tap("enlace", 0.9)
check(s.popup("linkEditor"), "«Enlace»")
s.write("nada de nada")
s.tap("enlace-poner", 0.5)
check(s.popup("linkEditor") and len(links()) == before and s.item("enlace-queja").property("text") != "", "lo que no es una web, lo dice")
s.item("enlace-web").setProperty("text", "www.boe.es")
s.shot("c6-enlace")
s.tap("enlace-poner", 0.9)
made = links()
check(len(made) == before + 1 and made[-1].address.startswith("https://www.boe.es"), "una web, sin escribir https://")
s.shot("c7-con-enlace")
page = s.window.grabWindow()
spot = s.scene(0, made[-1].rect[0] / r.width, made[-1].rect[3] / r.height)
ratio = page.width() / s.window.width()
blue = any(QColor(page.pixel(int((spot.x() + 6) * ratio), int((spot.y() + d) * ratio))).blue()
           > QColor(page.pixel(int((spot.x() + 6) * ratio), int((spot.y() + d) * ratio))).red() + 60 for d in range(-3, 4))
check(blue, "se ve su raya azul")
s.tap_at(s.bring(0, fx, fy), 0.9)
check(s.popup("linkQuestion"), "al tocarlo, pregunta antes de salir")
s.tap("cambiar-enlace", 0.9)
check(s.popup("linkEditor") and s.seen("enlace-quitar"), "y de ahí se cambia")
s.tap("enlace-dentro", 0.6)
s.write("99")
s.tap("enlace-poner", 0.5)
check(s.popup("linkEditor"), "una página que no hay, lo dice")
last = marks.document.page_count
s.item("enlace-sitio").setProperty("text", str(last))
s.shot("c8-enlace-dentro")
s.tap("enlace-poner", 0.9)
check(len(links()) == before + 1 and links()[-1].page == last - 1 and not links()[-1].address, "ahora lleva a una página")
marks.undo()
wait(0.4)
check(links()[-1].address != "", "deshacer, de una vez")
marks.redo()
wait(0.4)
choose(9, 4)
s.tap("enlace", 0.9)
check(s.seen("enlace-quitar") and s.item("enlace-sitio").property("text") == str(last), "elegir sus palabras lo coge")
s.tap("enlace-quitar", 0.8)
check(len(links()) == before, "y se quita")

# ---- Pictures. ----
photo = QImage(400, 200, QImage.Format.Format_RGB32)
photo.fill(QColor("#3a7"))
painter = QPainter(photo)
painter.fillRect(0, 0, 100, 200, QColor("#d33"))
painter.end()
photo.save(str(DATA / "tumbada.jpg"))
# As a phone keeps it: lying down, with the note (EXIF) that it goes turned to the right.
data = (DATA / "tumbada.jpg").read_bytes()
exif = b"Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01\0\x06\0\0\0\0\0\0"
(DATA / "tumbada.jpg").write_bytes(data[:2] + b"\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif + data[2:])
s.tap("anotar", 0.6)
s.tap("herramienta", 0.7)
check(s.seen("herramienta-image"), "«Imagen» está con lo demás")
s.back()
count = len(drawn())
call("putImage", "file://" + str(DATA / "tumbada.jpg"))
wait(3, lambda: len(drawn()) > count)
wait(0.6)
put = drawn()[-1]
wide, high = put.rect[2] - put.rect[0], put.rect[3] - put.rect[1]
check(put.kind == "picture" and put.image and abs(high / wide - 2) < 0.05, "la foto queda en la página, derecha")
check(not s.state("drawing") and s.state("picked") is not None and s.seen("asa-0"), "y cogida, para colocarla")
check(all(s.whole(n) for n in ("girar-pieza", "duplicar", "borrar")), "con sus botones")
s.shot("c9-imagen")
s.tap("girar-pieza", 0.8)
put = drawn()[-1]
check(abs((put.rect[2] - put.rect[0]) / (put.rect[3] - put.rect[1]) - 2) < 0.05 and s.state("picked") is not None, "«Girar»")
(DATA / "rota.heic").write_bytes(b"esto no es una foto")
count = len(drawn())
call("putImage", "file://" + str(DATA / "rota.heic"))
wait(0.6)
check(len(drawn()) == count and any("no se puede leer" in one for one in LOG), "una que no se puede leer, lo dice")
s.back()

# ---- And all of it is in the file, for any other program. ----
s.reader.save()
wait(5, lambda: not marks.changed)
with pymupdf.open(work) as doc:
    kinds = [a.type[1] for a in doc[0].annots()]
check("Squiggly" in kinds and "Stamp" in kinds and "Text" in kinds, f"guardado como PDF de siempre ({kinds})")
finish()
