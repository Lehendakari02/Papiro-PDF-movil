"""Traducir: the page and what is selected, with an engine and downloads made up
(the real engine: android/traducir/probar.py, and the emulator).

    python pruebas/probar_traducir.py [folder for the screenshots]
"""

import sys
import time

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait

DATA.mkdir(exist_ok=True)
ENGLISH = ["The rent is paid in advance on the first day of the month.", "This agreement is for the use of the house, and not for any other use.",
           "The keys are to be given back when it ends."]
doc = pymupdf.open()
for number in range(4):
    page = doc.new_page(width=595, height=842)
    if number == 3:
        continue  # nothing written: as a scan
    for row, words in enumerate(ENGLISH):
        page.insert_text((60, 100 + 60 * row), f"{words} ({number + 1})", fontsize=14)
doc.save(DATA / "contrato-en.pdf")
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", DATA / "contrato-en.pdf")

import traducir  # noqa: E402  (the app's, once the screen has put it at hand)
from app.core import translation  # noqa: E402

slow = 0.0


class Made:
    def __init__(self, folder):
        self.name = folder.name

    def translate(self, sentences, prefix=""):
        time.sleep(slow)
        return [f"{self.name}: {sentence}" for sentence in sentences]


down, broken = [], False


def download(folder, model, progress=None, cancelled=None):
    for part in range(1, 11):
        time.sleep(slow / 4)
        if cancelled():
            raise translation.TranslationCancelled("cancelled")
        progress(model.size * part // 10, model.size)
    if broken:
        raise translation.TranslationError("no network")
    down.append(model.name)
    place = translation.model_folder(folder, model)
    place.mkdir(parents=True)
    for name in ("model.bin", "source.spm", "target.spm"):
        (place / name).write_bytes(b"x" * 2_000_000)


import shutil  # noqa: E402
work = s.reader.translating
shutil.rmtree(work.folder, ignore_errors=True)
work.translator._make = Made
work.download = download
state = lambda *wanted: wait(10, lambda: work.state in wanted)  # noqa: E731



def pick(which, code):
    """Another language, down the list if it is there."""
    s.tap(f"traducir-{which}", 0.6)
    rows = s.item("traducir-lista")
    order = [""] * (which == "de") + list(translation.LANGUAGES)
    rows.setProperty("contentY", max(0, min(52 * order.index(code) - 26, rows.property("contentHeight") - rows.height())))
    wait(0.3)
    s.tap(f"idioma-{code}", 0.4)


# ---- The page: what to download is said first, and it can be stopped. ----
s.tap("documento", 0.8)
s.tap("menu-traducir", 0.8)
check(s.popup("translatePanel") and state("falta"), "la página: falta descargar el idioma")
check(work.found == "en" and work.target == "es" and work.megabytes == 82, f"del inglés al español, 82 MB ({work.found}, {work.megabytes})")
wait(0.5)
check(s.whole("traducir-descargar") and s.whole("traducir-de") and s.whole("traducir-a") and s.whole("traducir-cerrar"), "todo a la vista")
s.shot("q1-descargar")
broken = True
s.tap("traducir-descargar", 0.2)
check(state("sin-red"), "sin red, lo dice")
wait(0.5)
s.shot("q2-sin-red")
broken, slow = False, 1.0
s.tap("traducir-descargar", 0.6)
check(work.state == "bajando", "descargando")
s.shot("q3-descargando")
s.tap("traducir-parar", 0.2)
check(state("falta") and not down, "se puede detener")
slow = 0.0
wait(0.5)
s.tap("traducir-descargar", 0.2)
check(state("hecho") and down == ["en-es"], "descargado y traducido")
check(work.text.startswith("en-es: The rent") and work.text.count("en-es:") == 3, f"cada frase ({work.text!r})")
wait(0.6)
check(s.whole("traducir-copiar") and s.whole("traducir-despues"), "copiar y pasar de página")
s.shot("q4-traducido")

# ---- From page to page; what is done is kept. ----
s.tap("traducir-despues", 0.3)
check(state("hecho") and "(2)" in work.text and s.page == 1, "la siguiente, y el PDF va con ella")
slow = 1.0
s.tap("traducir-antes", 0.3)
check(work.state == "hecho" and "(1)" in work.text and s.page == 0, "la de antes, al momento")
work.page(2)
wait(0.3)
check(work.state in ("leyendo", "traduciendo"), "otra, despacio")
work.stop()
check(state("parado"), "y se para")
wait(0.4)
s.shot("q5-parado")
slow = 0.0
s.tap("traducir-otra-vez", 0.3)
check(state("hecho") and "(3)" in work.text, "y se vuelve a pedir")
work.page(3)
check(state("sin-texto"), "una página sin texto, lo dice")
wait(0.4)
s.shot("q6-sin-texto")
s.tap("traducir-copiar", 0.2) if s.seen("traducir-copiar") else None

# ---- The languages. ----
work.page(0)
state("hecho")
s.tap("traducir-a", 0.6)
check(s.whole("idioma-es") and s.whole("idioma-en"), "la lista de idiomas")
s.shot("q7-idiomas")
s.tap("traducir-a", 0.4)
pick("a", "ca")
check(state("falta") and work.target == "ca" and work.megabytes == 75, f"al catalán, por el español: solo falta uno ({work.megabytes})")
wait(0.5)
s.tap("traducir-descargar", 0.2)
check(state("hecho") and work.text.startswith("es-ca: en-es: The rent"), "y pasa por los dos")
pick("de", "en")
check(state("hecho") and work.source == "en", "el del documento, elegido")
pick("a", "en")
check(state("igual"), "al mismo idioma, lo dice")
s.tap("traducir-a", 0.6)
lista = s.item("traducir-lista")
lista.setProperty("contentY", max(0, lista.property("contentHeight") - lista.height()))
wait(0.3)
s.tap("traducir-descargados", 0.6)
check(len(work.kept) == 2 and s.whole("quitar-en-es") and s.whole("quitar-es-ca"), f"los descargados ({work.kept})")
s.shot("q8-descargados")
s.tap("quitar-es-ca", 0.5)
check([one["name"] for one in work.kept] == ["en-es"], "quitar uno")
work.choose("", "es")
s.tap("traducir-cerrar", 0.6)
check(not s.popup("translatePanel") and work.state == "", "cerrar")

# ---- What is selected. ----
s.hold_at(s.scene(0, 0.2, 96 / 842), 1.2)
wait(0.5)
check(s.whole("traducir") and s.whole("copiar"), "«Traducir», en lo seleccionado")
s.shot("q9-seleccionado")
s.tap("traducir", 0.4)
check(state("hecho") and work.found == "en" and work.text.startswith("en-es: "), f"una palabra: el idioma es el de su página ({work.text!r})")
wait(0.5)
check(s.whole("traducir-pagina"), "y de ahí a toda la página")
s.shot("q10-palabra")
s.tap("traducir-pagina", 0.4)
check(state("hecho") and "(1)" in work.text, "toda la página")
s.back()
check(not s.popup("translatePanel"), "Atrás la cierra")

# ---- The engine that is not there: said. ----
work._done.clear()
work.translator.forget()
work.translator._make = traducir.Engine
traducir.Engine.lib = None
traducir.os.environ["PAPIRO_TRADUCIR"] = "/no/esta.so"
work.page(0)
check(state("fallo"), "sin motor, lo dice y no se cierra")
finish()
