"""«Anotar»: texts and callouts, and highlighting where there is no text to select.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_textos.py [CARPETA]
"""

import shutil
import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QPoint

from app.core.drawing import page_drawings
from app.core.notes import page_notes

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "textos.pdf"
shutil.copy(ROOT / "pruebas" / "contrato.pdf", work)
s.open(work)


def notes():
    with s.reader.lock:
        return page_notes(s.reader.marks.document, 0)


def take(kind):
    s.tap("herramienta", 0.6)
    s.tap(f"herramienta-{kind}", 0.6)


def settled():
    wait(8, lambda: not s.reader.edits.busy)
    wait(0.8)


def drag(first, last, steps=8):
    s.bring(0, first[0], min(first[1], last[1]))
    a, b = s.scene(0, *first), s.scene(0, *last)
    s.drag([QPoint(round(a.x() + (b.x() - a.x()) * i / steps), round(a.y() + (b.y() - a.y()) * i / steps))
            for i in range(steps + 1)])
    wait(0.6)


r = s.reader.marks.document[0].rect

# ---- A text. ----
s.tap("anotar", 0.6)
take("text")
s.tap_at(s.bring(0, 0.2, 0.3), 1.0)
check(s.popup("textEditor") and s.state("drawing"), "un toque con «Texto» deja escribir ahí")
s.write("Revisar esto")
s.tap("letra-tipo", 0.4)
s.shot("t1-escribir")
s.tap("tipo-serif", 0.3)
s.tap("letra-mayor", 0.3)
s.tap("texto-listo", 0.3)
settled()
one = notes()[0]
check(one.text == "Revisar esto" and one.font == "serif" and one.size > 12, f"queda puesto, con su letra ({one.font} {one.size})")
check(not s.popup("textEditor") and s.state("tool") == "text", "y se puede poner otro")
s.tap_at(s.bring(0, 0.2, 0.4), 1.0)
s.write("Otro")
s.tap("texto-listo", 0.3)
settled()
check(notes()[1].font == "serif", "con la misma letra")

# ---- A callout: from what it points at to where it is written. ----
take("callout")
drag((0.25, 0.14), (0.5, 0.55))
check(s.popup("textEditor"), "arrastrar con «Globo» deja escribir")
s.write("Aquí falta la fecha")
s.tap("texto-listo", 0.3)
settled()
call = notes()[-1]
check(call.tip is not None and abs(call.tip[0] - 0.25 * r.width) < 6 and abs(call.tip[1] - 0.14 * r.height) < 6,
      "la flecha señala donde se empezó")
s.shot("t2-globo")

# ---- Highlighting a zone. ----
take("zone")
s.tap("lapiz-color", 0.7)
check(s.seen("lapiz-1") and not s.seen("grosor-0"), "«Resaltar» tiene los colores de resaltar")
s.tap("lapiz-1", 0.4)
s.back()
drag((0.12, 0.13), (0.5, 0.135))
with s.reader.lock:
    marked = [d for d in page_drawings(s.reader.marks.document, 0) if d.kind == "highlight"]
check(len(marked) == 1 and marked[0].color[1] > marked[0].color[0], "y resalta por donde pasa el dedo")
s.shot("t3-zona")
s.tap("listo", 0.6)

# ---- Taken, written again, with and without its arrow. ----
x0, y0, x1, y1 = one.rect
s.tap_at(s.bring(0, (x0 + x1) / 2 / r.width, (y0 + y1) / 2 / r.height), 1.0)
check(s.state("picked") is not None and s.seen("escribir-pieza") and s.seen("asa-4"), "un texto se coge")
s.shot("t4-texto-cogido")
grip = s.middle(s.item("asa-4"))
s.drag([grip, grip + QPoint(-10, 0), grip + QPoint(-25, 0)])
wait(0.6)
check(notes()[-1].rect[3] - notes()[-1].rect[1] > (y1 - y0) * 1.5 or
      any(n.name == one.name and n.width > 0 for n in notes()), "por su lado se estrecha y hace más líneas")
s.tap("aspecto-pieza", 0.7)
s.tap("arrow", 0.5)
now = next(n for n in notes() if n.name == one.name)
check(now.tip is not None, "«Con una flecha» lo hace globo")
s.shot("t5-con-flecha")
s.back()
s.tap("escribir-pieza", 1.0)
check(s.popup("textEditor"), "«Escribir» lo abre")
s.write(" hoy")
s.tap("texto-listo", 0.3)
settled()
check(any(n.text == "Revisar esto hoy" and n.tip is not None for n in notes()), "y se cambia, sin perder su flecha")
s.shot("t6-cambiado")

s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "se guarda")
with pymupdf.open(work) as doc:
    kinds = [a.type[1] for a in doc[0].annots()]
    check(kinds.count("FreeText") == 3 and "Highlight" in kinds, f"todo estándar ({kinds})")
finish()
