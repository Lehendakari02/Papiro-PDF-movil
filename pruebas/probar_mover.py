"""«Editar texto»: moving paragraphs, new text, and what cannot be changed.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_mover.py [CARPETA]
"""

import pymupdf
from pantalla import LOG, ROOT, check, finish, wait
from parrafos import area, middle, paragraphs, s, settled, start, text, the, touch, use
from PySide6.QtCore import QObject, QPointF

from app.core.notes import page_notes

work = use("contrato.pdf", ROOT / "pruebas")
start()
# ---- Moving. ----
one = the("Llega a Papiro")
s.hold_at(middle(one))
check(s.state("moving") is not None and s.seen("mover"), "con el dedo puesto se coge")
at = s.middle(s.item("mover"))
s.drag([at, at + QPointF(0, 30).toPoint(), at + QPointF(0, 60).toPoint(), at + QPointF(0, 90).toPoint()])
s.shot("e9-mover")
s.tap("mover-poner", 0.2)
settled()
check(the("Llega a Papiro").box[1] > one.box[1] + 30, "y se deja más abajo")
check(s.state("moving") is None, "y se suelta")
touch(the("Llega a Papiro"))
s.write(" Y sigue.")
s.tap("texto-mover", 0.6)
check(not s.popup("textEditor") and s.seen("mover"), "«Mover» desde el editor")
s.tap("mover-cancelar", 0.8)
check(s.popup("textEditor") and "Y sigue." in area().property("text"), "«Cancelar» vuelve a lo escrito")
s.tap("texto-listo", 0.2)
settled()
check("Y sigue." in text(), "que se guarda")

# ---- Taking away, and writing where there is nothing. ----
touch(the("Contrato de prueba"))
s.tap("texto-quitar", 0.2)
settled()
check("Contrato de prueba" not in text(), "se quita un párrafo")
s.reader.marks.undo()
settled()
s.tap_at(s.bring(0, 0.3, 0.6), 0.9)
check("Aquí no hay texto" in "\n".join(LOG[-5:]), "donde no hay texto lo dice")
s.tap("deshacer-aviso", 0.9)
check(s.popup("textEditor") and not s.seen("lineas"), "y deja escribir ahí")
s.write("Texto nuevo")
s.shot("e10-nuevo")
s.tap("texto-listo", 0.2)
settled()
with s.reader.lock:
    boxes = s.reader.marks._note
from app.core.notes import page_notes  # noqa: E402

notes = page_notes(s.reader.marks.document, 0)
check([n.text for n in notes] == ["Texto nuevo"], f"queda puesto ({[n.text for n in notes]})")
r = s.reader.marks.document[0].rect
x0, y0, x1, y1 = notes[0].rect
s.tap_at(s.bring(0, (x0 + x1) / 2 / r.width, (y0 + y1) / 2 / r.height), 1.0)
check(s.popup("textEditor") and area().property("text") == "Texto nuevo", "y se vuelve a abrir")
s.tap("letra-negrita", 0.3)
s.write(" mío")
s.tap("texto-listo", 0.2)
settled()
note = page_notes(s.reader.marks.document, 0)[0]
check(note.text == "Texto nuevo mío" and note.bold, "para cambiarlo")
s.shot("e11-nuevo-puesto")

# ---- Closed by force while writing. ----
touch(the("Contrato de prueba"))
s.write(" a medias")
wait(2.6)
s.open(work)
check("a medias" in text(), "cerrada a la fuerza, vuelve lo que se estaba escribiendo")
s.reader.marks.undo()
check("a medias" not in text(), "y se puede deshacer")
s.reader.marks.redo()
s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "se guarda")
with pymupdf.open(work) as doc:
    check("a medias" in doc[0].get_text(), "y está en el PDF")

# ---- Where there is no text yet, it is read; and out of there, nothing opens by itself. ----
use("escaneado.pdf")
start()
s.tap_at(s.bring(0, 0.5, 0.4), 0.9)
check(s.reader.recognition.total == 1 or s.popup("textEditor"), "una página escaneada se pone a leer su texto")
s.tap("editar-listo", 0.5)
check(not s.state("editing"), "«Listo» termina")
wait(60, lambda: s.reader.recognition.total == 0)
wait(1.5)
check(not s.popup("textEditor"), "y no se abre nada después")

# ---- A signed one: it warns, and the change is kept. ----
work = use("firmado.pdf")
start()
check("la firma dejará de valer" in "\n".join(LOG), "un PDF firmado avisa")
touch(the("Artículo 1."))
s.shot("e12-firmado")
s.write(" bis")
s.tap("texto-listo", 0.2)
settled()
s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "se guarda")
with pymupdf.open(work) as doc:
    check("Artículo 1. bis" in doc[0].get_text(), "con el cambio")

# ---- A full page: what does not fit is not lost. ----
use("boe.pdf")
start()
s.shot("e13-boe")
s.go(4)
wait(5, lambda: s.reader.edits.known(4))
wait(0.5)
one = max(paragraphs(4), key=lambda p: len(p.text))
touch(one)
s.shot("e14-parrafo-largo")
check(s.whole("texto-listo"), "un párrafo largo cabe con sus botones")
s.write(" Una frase más para probar que las líneas se rehacen solas.")
s.tap("texto-listo", 0.2)
settled()
s.shot("e15-parrafo-largo-cambiado")
print([line for line in LOG if "No se pudo" in line or "Texto " in line][-3:])
if s.popup("textEditor"):
    check(s.window.findChild(QObject, "textEditor").property("complaint") != "", "si no cabe, dice por qué")
    s.back()
else:
    check("las líneas se rehacen solas" in text(4), "las líneas se rehacen")
    check(s.page == 4, "y la página se queda donde estaba")
finish()
