"""Leer: aloud, only the text, by itself, counting words and layers.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_leer.py [CARPETA]

The voice is a pretended one, that says a word every few looks: the phone's
own is tried in the emulator.
"""

import re
import sys
import tempfile
from pathlib import Path

import pymupdf
from pantalla import LOG, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QPoint, QPointF

import leer
from app.core import voices

SAID = []


class Pretended:
    pace = 1
    broken = False

    def __init__(self):
        self.words, self.looks = [], 0

    def voices(self):
        if Pretended.broken:
            raise voices.VoiceError("none")
        return [voices.Voice("es-a", "es-a", "es-ES"), voices.Voice("es-b", "es-b", "es-ES"),
                voices.Voice("en-a", "en-a", "en-US")]

    def speak(self, text, voice, speed):
        SAID.append((text, voice.id, speed))
        self.words = [(m.start(), len(m.group())) for m in re.finditer(r"\S+", text)]

    def poll(self):
        self.looks += 1
        if self.looks % Pretended.pace:
            return voices.Progress(voices.SPEAKING)
        if not self.words:
            return voices.Progress(voices.DONE)
        return voices.Progress(voices.SPEAKING, *self.words.pop(0))

    def pause(self): pass
    def resume(self): pass
    def stop(self): self.words = []
    def close(self): pass


leer.make_engine = lambda folder: Pretended()


def made():
    """Two columns, a header, page numbers; a page with only a picture; layers."""
    doc = pymupdf.open()
    for number in range(6):
        page = doc.new_page()
        if number == 3:
            page.draw_rect((100, 100, 400, 400), fill=(0.6, 0.7, 0.8))
            continue
        page.insert_text((60, 40), "Cabecera del temario", fontsize=9)
        page.insert_text((290, 815), str(number + 1), fontsize=9)
        page.insert_text((60, 90), f"Tema {number + 1}", fontsize=22)
        for column, x in enumerate((60, 310)):
            text = " ".join(f"Frase {n} de la columna {column + 1} en la hoja {number + 1}, que habla de las leyes y de los plazos."
                            for n in range(1, 9))
            page.insert_textbox((x, 110, x + 225, 700), text, fontsize=11)
    layer = doc.add_ocg("Cotas", on=True)
    doc.add_ocg("Muebles", on=False)
    doc[0].draw_rect((60, 720, 300, 760), fill=(1, 0, 0), oc=layer)
    path = Path(tempfile.mkdtemp()) / "temario.pdf"
    doc.save(path)
    return path


def menu(name, pause):
    """From the menu of the document, which scrolls on a phone on its side."""
    s.tap("documento", 0.8)
    for _ in range(4):
        if s.whole(name):
            break
        x, low = s.window.width() / 2, s.window.height() - 60
        s.drag([QPointF(x, low - 25 * i).toPoint() for i in range(8)])
        wait(0.5)
    s.tap(name, pause)


path = made()
s = Screen(sys.argv[1] if len(sys.argv) > 1 else "/tmp/leer", path)
reading = s.reader.reading
told = lambda words: any(words in line for line in LOG)  # noqa: E731

# ---- Aloud. ----
Pretended.pace = 3
s.tap("aspecto", 0.8)
for name in ("leer-voz", "solo-texto", "desplazar", "idioma"):
    check(s.whole(name), f"«{name}» entero en la pantalla")
s.shot("l1-lectura")
s.tap("leer-voz", 0.1)
check(wait(6, lambda: reading.property("state") == "lee"), "empieza a leer")
check(wait(4, lambda: bool(s.state("wordRects"))), "y marca la palabra")
check(SAID[0][0].startswith("Tema 1"), f"por el título, sin la cabecera ({SAID[0][0][:30]!r})")
check(wait(9, lambda: len(SAID) > 1), "sigue con el párrafo siguiente")
check(SAID[1][0].startswith("Frase 1 de la columna 1"), "por la primera columna")
wait(0.8)
for name in ("voz-antes", "voz-pausa", "voz-despues", "voz-cual", "voz-fin"):
    check(s.whole(name), f"«{name}» entero")
s.shot("l2-voz")
s.tap("voz-pausa", 0.4)
word = reading._word
wait(0.8)
check(reading.property("state") == "pausa" and reading._word == word, "se para")
s.tap("voz-pausa", 0.3)
check(reading.property("state") == "lee", "y sigue")
s.tap("voz-cual", 0.8)
check(s.popup("voicePanel") and s.whole("velocidad-1.5"), "la velocidad y la voz")
s.tap("velocidad-1.5", 0.5)
check(SAID[-1][2] == 1.5 and not SAID[-1][0].startswith("Frase 1"), "otra velocidad, desde donde iba")
s.tap("voz-1", 0.5)
check(SAID[-1][1] == "es-b", "otra voz")
s.shot("l3-cual")
s.back()
check(not s.popup("voicePanel") and reading.property("state") == "lee", "atrás cierra solo eso")
word = next(w for w in s.reader.marks.document[0].get_text("words") if w[4] == "5")
size = s.reader.marks.document[0].rect
s.tap("voz-pausa", 0.3)
before = len(SAID)
s.tap_at(s.bring(0, (word[0] + word[2]) / 2 / size.width, (word[1] + word[3]) / 2 / size.height), 1.0)
check(len(SAID) > before and SAID[before][0].startswith("Frase 5"), f"un toque en la página: desde esa frase ({SAID[-1][0][:20]!r})")
s.tap("voz-despues", 0.8)
s.tap("voz-despues", 0.8)
check(wait(4, lambda: reading._now is not None and reading._now.place.page == 1), "Siguiente llega a la otra página")
Pretended.pace = 40
s.tap("voz-antes", 0.6)
s.tap("voz-antes", 0.6)
s.tap("voz-antes", 0.6)
check(wait(4, lambda: reading._now.place.page == 0), "Anterior vuelve")
s.back()
check(reading.property("state") == "" and not s.state("saidRects") and s.whole("buscar"), "atrás la calla y vuelven los botones")

# ---- To the end: the page of pictures is skipped. ----
Pretended.pace = 1
s.go(2)
SAID.clear()
s.reader.reading.start(2, 0.0)
check(wait(60, lambda: told("Aviso: Se ha terminado de leer")), "lee hasta el final")
check(s.page >= 4, f"y la página va detrás de la voz ({s.page + 1})")
check(any("hoja 5" in text for text, *_ in SAID), "saltándose la hoja sin texto")
check(not any("Cabecera" in text for text, *_ in SAID), "sin cabeceras")

# ---- Only the text. ----
s.go(1)
s.tap("aspecto", 0.7)
s.tap("solo-texto", 1.2)
panel = s.item("soloTexto")
check(panel.property("opened") and panel.property("currentPage") == 1, f"solo el texto, en la misma página ({panel.property('currentPage') + 1})")
for name in ("letra-menos", "letra-mas", "letra-cual", "texto-voz", "texto-fin"):
    check(s.whole(name), f"«{name}» entero")
s.shot("l4-solo-texto")
size = panel.property("size")
s.tap("letra-mas", 0.4)
s.tap("letra-mas", 0.4)
check(panel.property("size") == size + 4 and panel.property("currentPage") == 1, "más grande, sin moverse de sitio")
s.tap("letra-cual", 0.4)
s.shot("l5-grande")
s.tap("letra-cual", 0.4)
Pretended.pace = 6
before = len(SAID)
s.tap("texto-voz", 1.5)
check(reading.property("state") == "lee" and len(SAID) > before, "y se lee en voz alta desde ahí")
s.shot("l6-texto-voz")
s.back()
check(reading.property("state") == "" and panel.property("opened"), "atrás calla la voz y sigue el texto")
view = s.item("soloTextoLista")
for _ in range(14):
    top, low = s.window.height() * 0.3, s.window.height() * 0.8
    s.drag([QPointF(150, low - (low - top) * i / 6).toPoint() for i in range(7)])
wait(1)
check(panel.property("last") == 5 and panel.property("currentPage") >= 3, f"va escribiendo las demás páginas ({panel.property('last') + 1})")
s.hold_at(QPointF(s.window.width() / 2, s.window.height() / 2).toPoint())
check(s.state("sel") is not None and s.seen("color-0") and s.whole("subrayar"), "dejar el dedo elige la palabra, y sale lo que se puede hacer")
s.shot("l6-elegida")
s.back()
check(s.state("sel") is None and panel.property("opened"), "atrás la suelta")
middle = QPointF(s.window.width() / 2, s.window.height() / 2).toPoint()
s.touch((0, "press", middle))
wait(1.2)
for i in range(8):
    s.touch((0, "move", middle + QPoint(8 * i, 5 * i)))
    wait(0.05)
s.touch((0, "release", middle + QPoint(56, 35)))
wait(0.6)
words = next(one for one in reversed(LOG) if "Seleccionado: «" in one).split("«")[1]
check(len(words.split()) > 2, f"sin levantarlo, más palabras («{words}»)")
s.shot("l6-varias")
shown = panel.property("currentPage")
marks = s.reader.marks
made = [marks.count(p) for p in range(marks.document.page_count)]
s.tap("color-0", 1.2)
check(sum(marks.count(p) for p in range(marks.document.page_count)) == sum(made) + 1, "un toque las resalta en la página")
s.shot("l6-resaltadas")
marks.undo()
wait(0.8)
at = panel.property("currentPage")
s.back()
check(not panel.property("opened") and abs(s.page - at) <= 1, f"al salir, en la página que se leía ({at + 1}, {s.page + 1})")

# Up from the middle: what comes before does not move what is read.
s.go(4)
s.tap("aspecto", 0.7)
s.tap("solo-texto", 1.5)
check(panel.property("first") < 4 and panel.property("currentPage") in (3, 4), "lo de antes se escribe sin mover lo que se lee")

# ---- By itself, on the text and on the pages. ----
s.back()
s.go(0)
s.tap("aspecto", 0.7)
s.tap("desplazar", 0.5)
for name in ("despacio", "desplaza-pausa", "deprisa", "desplaza-fin"):
    check(s.whole(name), f"«{name}» entero")
for _ in range(5):
    s.tap("deprisa", 0.2)
begun = s.pages.property("contentY")
wait(1.5)
moved = s.pages.property("contentY") - begun
check(moved > 10, f"la página baja sola ({moved:.0f} puntos)")
s.shot("l7-desplazar")
s.tap("desplaza-pausa", 0.3)
begun = s.pages.property("contentY")
wait(0.6)
check(s.pages.property("contentY") == begun, "se para")
s.back()
check(not s.state("scrolling"), "atrás lo quita")

# ---- Words and layers. ----
menu("menu-palabras", 0.4)
check(wait(8, lambda: told("Palabras: ")), "cuenta las palabras")
wait(0.5)
s.shot("l8-palabras")
s.back()
menu("menu-capas", 0.8)
check(s.popup("layersPanel") and s.whole("capa-0"), "las capas")
s.shot("l9-capas")
s.tap("capa-0", 0.6)
wait(0.5)
s.shot("l10-sin-cotas")
pixel = s.window.grabWindow().pixelColor(s.scene(0, 0.3, 0.88))
check(pixel.green() > 150 or s.window.height() < 500, "una capa menos, y la página se dibuja sin ella")
s.tap("capas-asi", 0.6)
check(s.state("unsaved"), "«Que se abra así» cambia el PDF")
s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "se guarda")
with pymupdf.open(path) as doc:
    check([each["on"] for each in doc.get_ocgs().values()] == [False, False], "y se abre así en cualquier programa")

# ---- A scan, and a phone without voices. ----
scan = pymupdf.open()
for _ in range(3):
    scan.new_page().draw_rect((100, 100, 300, 300), fill=(0.5, 0.5, 0.5))
scan.save(path.with_name("escaneado.pdf"))
s.open(path.with_name("escaneado.pdf"))
s.tap("aspecto", 0.7)
s.tap("leer-voz", 1.2)
check(told("Aviso: Aquí no hay texto que leer") and s.reader.reading.property("state") == "", "un escaneado: lo dice")
Pretended.broken = True
s.open(ROOT / "pruebas" / "boe.pdf")
s.tap("aspecto", 0.7)
s.tap("leer-voz", 1.5)
check(told("Aviso: Este móvil no tiene voces"), "un móvil sin voces: dice cómo ponerlas")
bad = [line for line in LOG if "TypeError" in line or "ReferenceError" in line or "Leer: " in line]
check(not bad, f"sin fallos por dentro {bad[:3]}")
finish()
