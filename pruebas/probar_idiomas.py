"""The app in its five languages: chosen in Aspecto, and every text in its place.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_idiomas.py [CARPETA]
"""

import os
import sys
from pathlib import Path

from pantalla import ROOT, Screen, check, finish, main, wait
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QPoint, QPointF, QUrl

import leer
from app.core import i18n, voices
from app.core.updates import Asset, Release


class Silent:
    """A voice that never ends its paragraph."""

    def voices(self):
        return [voices.Voice("es-a", "es-a", "es-ES"), voices.Voice("en-a", "en-a", "en-US")]

    def poll(self):
        return voices.Progress(voices.SPEAKING)

    def speak(self, *_text): pass
    def pause(self): pass
    def resume(self): pass
    def stop(self): pass
    def close(self): pass


def no_network(_url, _seconds):
    raise OSError("sin red")


leer.make_engine = lambda folder: Silent()
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
s.open(main.sample())
OUTLINE = {title for _level, title, *_rest in s.reader.document.get_toc()}  # the PDF's own: cut with "…"


def cut():
    """The texts on the screen that do not fit in their place."""
    found, width = [], s.window.width()

    def look(item):
        if not item.isVisible() or not item.opacity():
            return
        text = item.property("text")  # (what is written in a field moves along with the finger)
        if text and text not in OUTLINE and not item.inherits("QQuickTextInput") and item.property("contentWidth") is not None:
            left = item.mapToScene(QPointF(0, 0)).x()
            if item.property("truncated") or item.property("contentWidth") > item.width() + 1 \
                    or left < -1 or left + item.width() > width + 1:
                found.append(text)
        for child in item.childItems():
            look(child)

    look(s.window.contentItem())
    overlay = s.window.contentItem().parentItem()
    if overlay is not None:
        look(overlay)
    return sorted(set(found))


def call(name, value):
    QMetaObject.invokeMethod(s.window, name, Q_ARG("QVariant", value))
    wait(0.8)


def words(name):
    return next((i.property("text") for i in s.items(s.item(name)) if i.property("text")), "")


def choose(code):
    s.tap("aspecto", 0.8)
    s.tap("idioma", 0.8)
    s.tap(f"idioma-{code}", 0.8)


check(i18n.language() == "es", "con el móvil en español, sale en español")
seen = {}
CODES = os.environ.get("PAPIRO_PRUEBA_IDIOMAS", "en ca eu gl es").split()  # one alone, to go faster
for code in CODES:
    while s.reader.marks.canUndo:  # what the last one left: with changes, Back asks before leaving
        s.reader.marks.undo()
    choose(code)
    check(i18n.language() == code and s.reader.language == code, f"{code}: se elige en Aspecto")
    check(not s.popup("languageMenu") and not s.popup("tones"), f"{code}: y se cierra lo de elegir")
    s.window.setProperty("barsShown", True)
    wait(0.4)
    seen[code] = [words(name) for name in ("buscar", "indice", "pagina", "anotar", "aspecto")]
    check(all(seen[code]), f"{code}: la barra de abajo tiene sus nombres")
    problems = {"principal": cut()}
    s.shot(f"i-{code}-1-principal")
    for name, how in (("aspecto", ("aspecto",)), ("indice", ("indice",)), ("documento", ("documento",)),
                      ("documentos", ("abrir",)), ("datos", ("documento", "menu-datos")), ("firmar", ("documento", "menu-firmar")),
                      ("sellos", ("documento", "menu-sellos")),
                      ("propiedades", ("documento", "menu-propiedades")), ("limpia", ("documento", "menu-limpia")),
                      ("capturar", ("documento", "menu-capturar")), ("sello-nuevo", ("documento", "menu-sellos", "sello-nuevo")),
                      ("recibido", ("documento", "menu-sellos", "sello-recibido-ajustes")),
                      ("cambiar-indice", ("indice", "cambiar-indice", "apartado-0")), ("imagenes", ("documento", "menu-imagenes")),
                      ("ir", ("pagina", "ir-numero"))):
        for step in how:
            s.tap(step, 0.8)
        problems[name] = cut()
        if name == "aspecto":
            paper = s.item("papel-sepia").parentItem().childItems()[1].property("text")
            check(paper in ("Sepia", "Sèpia"), f"{code}: lo que se dice igual también sale ({paper})")
        s.shot(f"i-{code}-{name}")
        while s.state("backCloses"):
            s.back()
            wait(0.3)
    for name, how in (("colocar", ("documento", "menu-sellos", "sello-check")), ("puesto", ("firma-poner",))):
        for step in how:
            s.tap(step, 0.8)
        problems[name] = cut()
        s.shot(f"i-{code}-{name}")
    s.tap("firma-cancelar", 0.5)
    s.reader.marks.undo()  # with nothing pending, going back asks nothing
    wait(0.5)
    s.tap("buscar", 0.8)
    problems["buscar"] = cut()
    s.shot(f"i-{code}-buscar")
    s.tap("reemplazar", 0.8)
    problems["reemplazar"] = cut()
    s.shot(f"i-{code}-reemplazar")
    while s.state("backCloses"):
        s.back()
        wait(0.3)
    s.tap("anotar", 0.8)
    problems["anotar"] = cut()
    s.shot(f"i-{code}-dibujar")
    s.tap("herramienta", 0.8)
    problems["herramientas"] = cut()
    s.shot(f"i-{code}-herramientas")
    s.tap("herramienta-box", 0.6)
    s.tap("lapiz-color", 0.8)
    problems["trazo"] = cut()
    s.shot(f"i-{code}-trazo")
    s.back()
    s.drag([QPoint(80, 200), QPoint(150, 230), QPoint(220, 270)])
    wait(0.6)
    s.tap_at(QPoint(150, 200), 1.2)
    problems["cogido"] = cut()
    check(s.seen("duplicar"), f"{code}: lo puesto se coge")
    s.shot(f"i-{code}-cogido")
    s.tap("borrar", 0.6)
    s.tap("herramienta", 0.8)
    s.tap("herramienta-text", 0.6)
    s.tap_at(QPoint(100, 330), 1.0)
    s.tap("letra-tipo", 0.6)
    problems["texto"] = cut()
    s.shot(f"i-{code}-texto")
    s.write("Hola")
    s.tap("texto-listo", 1.5)
    s.tap_at(QPoint(108, 330), 1.2)
    check(s.seen("escribir-pieza"), f"{code}: el texto puesto se coge")
    problems["texto-cogido"] = cut()
    s.shot(f"i-{code}-texto-cogido")
    s.tap("borrar", 0.6)
    s.tap("herramienta", 0.8)
    s.tap("herramienta-polygon", 0.6)
    s.tap_at(QPoint(100, 200), 0.6)
    problems["esquinas"] = cut()
    s.shot(f"i-{code}-esquinas")
    s.back()
    s.tap("listo", 0.6)
    marks = s.reader.marks
    start = next(i for i in range(200) if marks.selectionRects(s.page, s.page, i, s.page, i + 8))
    call("setSelection", {"page": s.page, "start": start, "endPage": s.page, "stop": start + 8})
    problems["elegido"] = cut()
    s.shot(f"i-{code}-elegido")
    s.tap("enlace", 1.0)
    s.write("x")
    s.tap("enlace-poner", 0.5)
    problems["enlace"] = cut()
    s.shot(f"i-{code}-enlace")
    s.back()
    call("setSelection", {"page": s.page, "start": start, "endPage": s.page, "stop": start + 8})
    s.tap("ondulado", 0.8)
    x0, y0, x1, y1 = marks.selectionRects(s.page, s.page, start, s.page, start + 8)[0]
    s.tap_at(s.bring(s.page, (x0 + x1) / 2, (y0 + y1) / 2), 1.0)
    s.tap("comentar", 1.0)
    problems["comentario"] = cut()
    s.shot(f"i-{code}-comentario")
    s.tap("comentario-cancelar", 0.6)
    problems["marca-cogida"] = cut()
    s.shot(f"i-{code}-marca-cogida")
    s.tap("borrar", 0.6)
    s.tap("pagina", 0.8)
    problems["paginas"] = cut()
    s.tap("paginas-mas", 0.8)
    problems["paginas-mas"] = cut()
    s.back()
    s.tap("paginas-numeros", 0.8)
    s.item("marca-texto").setProperty("text", "x")
    wait(0.4)
    problems["numeros"] = cut()
    s.shot(f"i-{code}-numeros")
    s.back()
    s.tap("paginas-elegir", 0.6)
    s.tap("miniatura-0", 0.5)
    problems["paginas-elegidas"] = cut()
    s.shot(f"i-{code}-paginas")
    for button, panel in (("pagina-mas", "sheet"), ("pagina-anadir", "sheet"), ("pagina-mover", "moveTo")):
        s.tap(button, 0.8)
        problems[button] = cut()
        s.shot(f"i-{code}-{button}")
        s.back()
    s.back()
    s.back()
    s.tap("documento", 0.8)
    s.tap("menu-editar", 1.0)
    wait(5, lambda: s.reader.edits.known(s.page))
    wait(0.4)
    problems["editar"] = cut()
    s.shot(f"i-{code}-editar")
    # (One of those between the bars: on a phone on its side there is little room.)
    places = [(name, s.middle(s.item(name)).y()) for name in (f"parrafo-{s.page}-{i}" for i in (1, 0, 2, 3)) if s.item(name)]
    s.tap(next(name for name, y in places if 70 < y < s.window.height() - 140), 1.0)
    s.tap("lineas", 0.5)
    problems["lineas"] = cut()
    s.shot(f"i-{code}-editar-lineas")
    s.tap("lista", 0.5)
    problems["lista"] = cut()
    s.tap("texto-mover", 0.8)
    problems["mover"] = cut()
    s.shot(f"i-{code}-mover")
    s.tap("mover-cancelar", 0.8)
    s.tap("texto-cancelar", 0.6)
    s.tap("editar-listo", 0.6)
    for name, how in (("voz", ("aspecto", "leer-voz")), ("voz-cual", ("voz-cual",))):
        for step in how:
            s.tap(step, 0.8)
        problems[name] = cut()
        s.shot(f"i-{code}-{name}")
    s.back()
    s.back()
    for name, how in (("solo-texto", ("aspecto", "solo-texto")), ("desplazar", ("aspecto", "desplazar")),
                      ("palabras", ("documento", "menu-palabras"))):
        for step in how:
            s.tap(step, 1.0)
        problems[name] = cut()
        s.shot(f"i-{code}-{name}")
        s.back()
    news = s.reader.news  # (GitHub is not asked: what it would say is put by hand)
    news._opener = no_network
    news._release, news._asset = Release("1.10.0", ""), Asset("", "", 148_000_000)
    s.tap("aspecto", 0.8)
    s.tap("version", 0.8)
    for state in ("al-dia", "sin-red", "mirando", "hay", "bajando", "fallo", "instalando"):
        news._tell(state, 100)
        wait(0.2)
        problems[f"version-{state}"] = cut() + ([] if s.whole("version-avisar") else ["fuera de la pantalla"])
        if state == "hay":
            s.shot(f"i-{code}-version")
    s.back()
    s.reader.recognition.looked.emit()  # (made, so that its panel can be seen)
    s.window.recognize()
    wait(1.0)
    s.reader.recognition._looked([0, 1, 2], [3], True)
    wait(0.3)
    problems["reconocer"] = cut()
    s.shot(f"i-{code}-reconocer")
    s.back()
    s.tap("documento", 1.0)
    s.tap("menu-enviar", 0.8)
    wait(8, lambda: s.reader.sending.found)
    wait(0.5)
    problems["enviar"] = cut()
    s.shot(f"i-{code}-enviar")
    panel, body = s.window.findChild(QObject, "sendPanel"), s.item("enviar-cuerpo")
    panel.setProperty("lock", 2)
    for end in (0.5, 1):
        body.setProperty("contentY", (body.property("contentHeight") - body.height()) * end)
        wait(0.4)
        problems[f"enviar-{end}"] = cut()
        s.shot(f"i-{code}-enviar-{end}")
    panel.setProperty("lock", 0)
    s.tap("enviar-preparar", 0.2)
    wait(20, lambda: s.seen("enviar-compartir"))
    wait(0.4)
    problems["enviar-lista"] = cut()
    s.back()
    s.tap("documento", 1.0)
    s.tap("menu-tapar", 0.8)
    problems["tapar"] = cut()
    s.shot(f"i-{code}-tapar")
    s.tap("tapar-buscar", 0.8)
    wait(8, lambda: not s.reader.covering.looking)
    problems["tapar-buscar"] = cut()
    s.shot(f"i-{code}-tapar-buscar")
    s.back()
    QMetaObject.invokeMethod(s.window, "addCover", Q_ARG("QVariant", 0), Q_ARG("QVariant", [0.2, 0.2]), Q_ARG("QVariant", [0.6, 0.3]))
    s.tap("tapar-listo", 0.8)
    problems["tapar-salir"] = cut()
    s.shot(f"i-{code}-tapar-salir")
    s.tap("tapar-salir", 0.6)
    s.window.startDesigning()
    wait(0.8)
    problems["crear"] = cut()
    s.shot(f"i-{code}-crear")
    s.tap("campo-tipo", 0.8)
    problems["crear-tipos"] = cut()
    s.shot(f"i-{code}-crear-tipos")
    s.back()
    for kind in ("text", "combo", "radio"):
        s.reader.designer._put(0, kind, (60, 100, 540, 130))
        wait(0.3)
        problems["crear-cogido"] = cut()
        s.tap("campo-cambiar", 0.8)
        problems["crear-" + kind] = cut()
        s.shot(f"i-{code}-crear-{kind}")
        s.item("campo-mas").clicked.emit()
        wait(0.4)
        problems["crear-mas-" + kind] = cut()
        s.shot(f"i-{code}-crear-mas-{kind}")
        s.back()
        s.reader.designer.remove()
        wait(0.2)
    s.window.stopDesigning()
    wait(0.6)
    while s.reader.marks.canUndo:
        s.reader.marks.undo()
    s.tap("documento", 1.0)
    problems["menu"] = cut()
    s.tap("menu-imprimir", 0.8)
    problems["imprimir"] = cut()
    s.tap("imprimir-folleto", 0.4)
    problems["folleto"] = cut()
    s.shot(f"i-{code}-imprimir")
    s.back()
    s.tap("documento", 1.0)
    s.tap("menu-certificado", 1.0)
    problems["certificado"] = cut()
    panel = s.window.findChild(QObject, "certificatePanel")
    s.reader.certified.takeFile(QUrl.fromLocalFile(str(ROOT / "papiro/tests/ejemplos/certificado-prueba.p12")).toString())
    wait(0.4)
    s.tap("certificado-visible", 0.3)
    s.reader.certified.failed.emit("closed")
    wait(0.4)
    problems["certificado-elegido"] = cut()
    s.shot(f"i-{code}-certificado")
    panel.close()
    s.reader.certified.dropChosen()
    wait(0.4)
    s.tap("documento", 1.0)
    s.tap("menu-medir", 1.0)
    problems["medir"] = cut()
    s.tap("medir-escala", 0.8)
    problems["escala"] = cut()
    s.shot(f"i-{code}-escala")
    s.tap("escala-conocida", 0.5)
    problems["escala-conocida"] = cut()
    s.reader.measuring.put(0, "distance", [[0.2, 0.2], [0.5, 0.2]])
    s.window.findChild(QObject, "scalePanel").setProperty("about", s.reader.measuring.asking(0))
    wait(0.4)
    problems["escala-real"] = cut()
    s.shot(f"i-{code}-escala-real")
    s.window.findChild(QObject, "escala-real").setProperty("text", "3")
    wait(0.2)
    s.tap("escala-ya", 1.0)
    s.reader.measuring.put(0, "area", [[0.2, 0.2], [0.5, 0.2], [0.5, 0.4]])
    s.tap("medir-lista", 0.8)
    s.tap("medida-1", 0.6)
    problems["medidas"] = cut()
    s.shot(f"i-{code}-medidas")
    s.back()
    s.tap("medir-listo", 0.6)
    while s.reader.marks.canUndo:
        s.reader.marks.undo()
    # Many at once: what to do, and how it went.
    s.tap("abrir", 1.0)
    s.tap("varios", 0.8)
    many = s.window.findChild(QObject, "manyPanel")
    s.reader.many.add([QUrl.fromLocalFile(str(ROOT / "papiro/tests/ejemplos/boe.pdf")).toString()])
    wait(5, lambda: len(s.reader.many.added) == 1)
    wait(0.4)
    # (What is brought from the phone is already chosen.)
    problems["varios"] = cut()
    many.setProperty("works", ["numerar", "contrasena"])
    s.tap("varios-seguir", 0.6)
    problems["varios, qué"] = cut()
    s.shot(f"i-{code}-varios")
    check(many.property("step") == 1, f"{code}: «Varios a la vez» pregunta qué hacer")
    many.setProperty("works", ["quitar-en-blanco"])
    s.tap("varios-seguir", 0.4)
    wait(20, lambda: many.property("step") == 2)
    wait(0.4)
    problems["varios, hecho"] = cut()
    s.shot(f"i-{code}-varios-hecho")
    many.close()
    wait(0.5)
    # Translating: what to download first is the longest it says.
    work = s.reader.translating
    s.tap("documento", 1.0)
    s.tap("menu-traducir", 0.8)
    for target in ("ca", "eu"):
        work.choose("es", target)
        wait(5, lambda: work.state == "falta")
        wait(0.3)
        problems[f"traducir {target}"] = cut()
    s.shot(f"i-{code}-traducir")
    s.tap("traducir-a", 0.5)
    problems["traducir, idiomas"] = cut()
    s.back()
    s.tap("documento", 1.0)
    s.tap("menu-comparar", 0.8)
    s.window.findChild(QObject, "comparePanel").setProperty("locked", True)
    s.window.findChild(QObject, "comparePanel").setProperty("trouble", "")
    wait(0.3)
    problems["comparar"] = cut()
    s.shot(f"i-{code}-comparar")
    s.back()
    s.tap("documento", 1.0)
    s.tap("menu-adjuntos", 0.8)
    problems["adjuntos"] = cut()
    s.shot(f"i-{code}-adjuntos")
    s.reader.attached._put("programa.exe", b"MZ")
    wait(0.4)
    s.tap("adjunto-0", 0.4)
    problems["adjunto"] = cut()
    s.shot(f"i-{code}-adjunto")
    s.back()
    s.reader.marks.undo()
    s.window.showChange(0)
    wait(0.5)
    problems["comparando"] = cut()
    s.shot(f"i-{code}-comparando")
    s.window.stopComparing()
    s.tap("documento", 1.0)
    s.tap("menu-convertir", 0.8)
    problems["convertir"] = cut()
    s.shot(f"i-{code}-convertir")
    s.tap("convertir-images", 0.4)
    problems["convertir-imagenes"] = cut()
    s.shot(f"i-{code}-convertir-imagenes")
    s.window.findChild(QObject, "convertPanel").setProperty("done", {"name": "documento.zip", "size": 1000, "files": 3, "empty": 2, "tables": 2})
    wait(0.4)
    problems["convertido"] = cut()
    s.shot(f"i-{code}-convertido")
    s.back()
    s.tap("documento", 1.0)
    s.shot(f"i-{code}-menu")
    s.back()
    s.window.formData()  # (the sample has no form: not in its menu)
    wait(0.8)
    problems["formulario"] = cut()
    s.shot(f"i-{code}-formulario")
    s.back()
    s.tap("documento", 1.0)
    s.tap("menu-serie", 1.0)
    problems["serie"] = cut()
    s.shot(f"i-{code}-serie")
    table = Path(s.folder) / f"{code}.csv"
    table.write_text("Nombre;DNI\nAna;1\nJon;2\n", encoding="utf-8")
    s.reader.tables.openTable(QUrl.fromLocalFile(str(table)).toString())
    wait(8, lambda: s.reader.tables.hasTable)
    wait(0.4)
    problems["serie-tabla"] = cut()
    s.shot(f"i-{code}-serie-tabla")
    s.back()
    s.window.scanPaper(-1)
    wait(0.8)
    problems["escanear"] = cut()
    s.shot(f"i-{code}-escanear")
    s.reader.scan.addPhotos([QUrl.fromLocalFile(str(ROOT / "android" / "icono.png")).toString()])
    wait(6, lambda: s.reader.scan.pages and s.reader.scan.pages[0]["page"])
    wait(0.5)
    problems["escaneada"] = cut()
    s.shot(f"i-{code}-escaneada")
    s.tap("escanear-crear", 0.8)
    problems["escanear-nombre"] = cut()
    s.back()
    s.tap("escanear-aspecto", 0.6)
    problems["escanear-aspecto"] = cut()
    s.back()
    s.tap("escanear-bordes", 0.8)
    problems["bordes"] = cut()
    s.back()
    s.back()
    problems["descartar"] = cut()
    s.tap("escanear-descartar", 0.6)
    problems = {where: texts for where, texts in problems.items() if texts}
    check(not problems, f"{code}: todo cabe {problems or ''}")
check(len({tuple(words) for words in seen.values()}) == len(CODES), f"cada idioma, el suyo {seen}")
choose("sistema")
check(i18n.language() == "es" and s.reader.language == "sistema", "y se vuelve al del móvil")

finish()
