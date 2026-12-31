"""Finger gestures on the reading screen, on the computer (no phone needed).

Sends real touch events (one and two fingers) to the app and checks what
the screen does: pinch zooms around the fingers, the sharp piece of the
page is drawn only for what is on the screen, double tap zooms and goes
back, the top bar leaves room for the status bar. Then the bottom bar:
search without accents (results marked, arrows, list), the outline, going
to a page and the paper (sepia, night); and opening: a PDF sent from
another app, "Abrir", and each one back at the page where it was left.
Saves screenshots in the folder given (or pruebas/capturas).

    QT_QPA_PLATFORM=offscreen python pruebas/probar_gestos.py [CARPETA]
"""

import os
import sys
import tempfile
import time
from pathlib import Path

import pymupdf
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QKeyEvent
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
DATA = Path(tempfile.mkdtemp(prefix="papiro-movil-"))
os.environ["PAPIRO_DATOS"] = str(DATA)  # the app's folder, as on the phone
os.environ["LANG"] = os.environ["LANGUAGE"] = "es_ES.UTF-8"  # a phone in Spanish
os.environ["PAPIRO_GUARDAR_SOLO_S"] = "1"  # "Guardar solo" waits 1 s here, not 30
import main  # noqa: E402
from app.core.search import search_document  # noqa: E402  (main makes it importable)

FAILS = []
LOG = []  # what the app printed (its "Sitio" lines say where things are)


class Tee:
    def __init__(self, out):
        self.out = out

    def write(self, text):
        LOG.extend(text.splitlines())
        return self.out.write(text)

    def flush(self):
        self.out.flush()


sys.stdout = Tee(sys.stdout)


def check(condition, message):
    print(("OK   " if condition else "FALLA ") + message, flush=True)
    if not condition:
        FAILS.append(message)


def wait(seconds, until=None):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QGuiApplication.processEvents()
        if until and until():
            return True
        time.sleep(0.01)
    return bool(until and until())


def main_test(folder):
    folder.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication(sys.argv)
    tiles = []
    asked = []  # every image asked for
    real_request = main.PageImages.requestImage

    def counting(self, image_id, size, requested):
        image = real_request(self, image_id, size, requested)
        asked.append(image_id)
        if image_id.startswith("tile/"):
            tiles.append((image_id, image.width(), image.height()))
        return image
    main.PageImages.requestImage = counting
    main.settings().clear()
    engine = main.load(main.sample())
    reader = engine.reader
    reader.setTone("claro")
    main_test.engine = engine  # alive until the end (os._exit)
    window = engine.rootObjects()[0]
    width, height = (int(n) for n in os.environ.get("PAPIRO_PRUEBA_TAMANO", "412x915").split("x"))
    window.resize(width, height)
    device = QTest.createTouchDevice()

    def shot(name):
        wait(0.3)
        if not window.grabWindow().save(str(folder / f"{name}.png")):
            print(f"No se pudo guardar la captura {name}", flush=True)


    check(wait(20, lambda: window.property("zoom") == 1 and window.isExposed()), "la ventana se abre")
    wait(1.5)
    shot("1-inicio")

    def touch(points):
        """points: list of (id, kind, QPoint); kind = press, move, release."""
        sequence = QTest.touchEvent(window, device)
        for finger, kind, point in points:
            getattr(sequence, kind)(finger, point, window)
        sequence.commit()
        QGuiApplication.processEvents()

    # Pinch: two fingers open from the middle of the screen.
    cx, cy = width // 2, height // 2
    touch([(0, "press", QPoint(cx - 40, cy)), (1, "press", QPoint(cx + 40, cy))])
    for step in range(1, 21):
        spread = 40 + step * 8
        time.sleep(0.016)
        touch([(0, "move", QPoint(cx - spread, cy)), (1, "move", QPoint(cx + spread, cy))])
    touch([(0, "release", QPoint(cx - 200, cy)), (1, "release", QPoint(cx + 200, cy))])
    zoom = window.property("zoom")
    check(zoom > 2, f"el pellizco amplía (zoom {zoom:.2f})")
    # The point between the fingers stays under the fingers.
    pages = window.findChild(QQuickItem, "pages")
    expected = cx * zoom - cx
    check(abs(pages.property("contentX") - expected) < 5,
          f"amplía alrededor de los dedos (contentX {pages.property('contentX'):.0f}, esperado {expected:.0f})")
    check(wait(15, lambda: len(tiles) > 0), "al soltar se dibuja el trozo nítido")
    wait(1)  # a single tap waits a moment before it counts
    check(window.property("barsShown"), "el pellizco no oculta las barras (no cuenta como toque)")
    wait(1)
    for image_id, tile_w, tile_h in tiles:
        check(tile_w * tile_h < 4 * width * height * window.property("dpr") ** 2,
              f"el trozo {image_id} es solo lo que se ve ({tile_w}x{tile_h})")
    shot("2-pellizco")

    # One finger moves the zoomed page; a new piece is drawn when it stops.
    before = len(tiles)
    touch([(0, "press", QPoint(300, 600))])
    for step in range(1, 16):
        time.sleep(0.016)
        touch([(0, "move", QPoint(300 - step * 10, 600 - step * 20))])
    touch([(0, "release", QPoint(150, 300))])
    wait(3, lambda: len(tiles) > before)
    shot("3-mover-ampliado")

    # Double tap goes back to the whole page width.
    for _ in range(2):
        touch([(0, "press", QPoint(cx, cy))])
        touch([(0, "release", QPoint(cx, cy))])
        wait(0.08)
    wait(1)
    check(abs(window.property("zoom") - 1) < 0.01, "el doble toque vuelve al ancho de la página")
    check(window.property("barsShown"), "el doble toque no oculta las barras")
    # Another double tap zooms in.
    for _ in range(2):
        touch([(0, "press", QPoint(cx, cy))])
        touch([(0, "release", QPoint(cx, cy))])
        wait(0.08)
    wait(1)
    check(abs(window.property("zoom") - 2.5) < 0.01, "otro doble toque amplía a 2,5")
    shot("4-doble-toque")

    # ---- The bottom bar. ----
    def hits_now():
        value = window.property("hits")
        return value.toVariant() if hasattr(value, "toVariant") else value

    def write(text):
        for char in text:
            for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
                QGuiApplication.sendEvent(window, QKeyEvent(kind, 0, Qt.KeyboardModifier.NoModifier, char))
        wait(0.1)

    def items(root=None):
        root = root or window.contentItem()
        for child in root.childItems():
            yield child
            yield from items(child)

    def item(name):
        return next((i for i in items() if i.objectName() == name), None)

    def tap(name, pause=0.4):
        found = item(name)
        check(found is not None and found.isVisible(), f"se ve «{name}»")
        if found is None:
            return
        centre = found.mapToScene(QPointF(found.width() / 2, found.height() / 2)).toPoint()
        touch([(0, "press", centre)])
        touch([(0, "release", centre)])
        wait(pause)

    for _ in range(2):  # back to the whole width
        touch([(0, "press", QPoint(cx, cy))])
        touch([(0, "release", QPoint(cx, cy))])
        wait(0.08)
    wait(1)
    # One tap hides the bars (after a moment, in case it was a double tap).
    # In the margin: the lines of the first page are links.
    margin = QPoint(int(width * 0.05), cy)
    touch([(0, "press", margin)])
    touch([(0, "release", margin)])
    check(wait(2, lambda: not window.property("barsShown")), "un toque oculta las barras")
    wait(0.5)
    shot("5-barras-ocultas")
    touch([(0, "press", margin)])
    touch([(0, "release", margin)])
    check(wait(2, lambda: window.property("barsShown")), "otro toque las vuelve a enseñar")

    wait(0.5)
    bar = item("bottomBar")
    check(abs(bar.y() + bar.height() - window.height()) < 1, "la barra de abajo se ve")
    for name in ("buscar", "indice", "pagina", "aspecto"):
        found = item(name)
        check(found.height() >= 48 and found.width() >= 48, f"«{name}» es grande para el dedo")
    shot("6-barra-de-abajo")

    # Search: "articulo" finds "Artículo", as on the computer.
    expected_hits = sum(len(h) for _, h in search_document(pymupdf.open(main.sample()), "articulo"))
    tap("buscar")
    check(window.property("searching"), "Buscar abre la caja de búsqueda")
    write("articulo")
    QTest.keyClick(window, Qt.Key.Key_Return)
    check(wait(20, lambda: window.property("searchDone") and len(hits_now()) > 0),
          "la búsqueda termina")
    hits = hits_now()
    check(len(hits) == expected_hits, f"encuentra lo mismo que en el ordenador ({len(hits)} de {expected_hits})")
    check(all(h["match"].lower().startswith("art") for h in hits[:5]), "lo encontrado es «Artículo»")
    wait(1)
    first = window.property("hitIndex")
    check(first >= 0 and pages.property("currentPage") == hits[first]["page"],
          f"va al primer resultado (página {hits[first]['page'] + 1})")
    shot("7-buscar")
    tap("siguiente")
    check(window.property("hitIndex") == first + 1, "la flecha va al siguiente resultado")
    tap("listaResultados", 1)
    shot("8-lista-de-resultados")
    rows = [i for i in items() if i.objectName().startswith("resultado-") and i.isVisible()
            and 0.3 * height < i.mapToScene(QPointF(0, 0)).y() < 0.88 * height]
    check(len(rows) >= (3 if height > 700 else 2), f"la lista enseña los resultados con su frase ({len(rows)} a la vista)")
    chosen = rows[len(rows) // 2].property("hit")
    tap(rows[len(rows) // 2].objectName(), 1)
    check(window.property("hitIndex") == chosen, "tocar uno de la lista lleva a él")
    check(pages.property("currentPage") == hits[chosen]["page"], "y se ve su página")
    tap("anterior")
    check(window.property("hitIndex") == chosen - 1, "la otra flecha vuelve al anterior")
    tap("volver", 0.5)
    check(not window.property("searching") and not hits_now(), "la flecha de volver cierra la búsqueda")
    # Android's Back button arrives as the Back key.
    tap("buscar")
    write("ley")
    # Hiding the keyboard with Back can leave nothing with the focus: the key
    # must still be taken, press and release (if not, Android sends the app to
    # the background).
    window.contentItem().setFocus(True)
    taken = []
    for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
        event = QKeyEvent(kind, Qt.Key.Key_Back, Qt.KeyboardModifier.NoModifier)
        event.setAccepted(False)
        QGuiApplication.sendEvent(window, event)
        taken.append(event.isAccepted())
    wait(0.5)
    check(not window.property("searching"), "el botón de volver de Android cierra la búsqueda")
    check(all(taken), "y se queda con la tecla (la app no se va al fondo)")

    # Índice: the document's sections; touching one goes there.
    tap("indice", 1)
    shot("9-indice")
    entries = [i for i in items() if i.objectName().startswith("apartado-") and i.isVisible()
               and 0.22 * height < i.mapToScene(QPointF(0, 0)).y() < 0.8 * height]
    check(len(entries) >= (6 if height > 700 else 4), f"el índice enseña los apartados ({len(entries)} a la vista)")
    target = entries[len(entries) // 2]
    wanted_page = target.property("page")
    tap(target.objectName(), 1)
    check(pages.property("currentPage") == wanted_page,
          f"tocar un apartado lleva a su página ({pages.property('currentPage') + 1}, esperada {wanted_page + 1})")

    # Página: every page small; touching one goes to it.
    tap("pagina", 1.5)
    grid_popup = window.findChild(QObject, "thumbs")
    check(grid_popup.property("opened"), "«Página» enseña todas las páginas en pequeño")
    wait(2)
    shot("10-miniaturas")
    cells = [i for i in items() if i.objectName().startswith("miniatura-") and i.isVisible()
             and 0.25 * height < i.mapToScene(QPointF(0, i.height() / 2)).y() < 0.9 * height]
    check(len(cells) >= 4, f"varias a la vista ({len(cells)})")
    here = [i for i in items() if i.objectName().startswith("miniatura-") and i.isVisible() and i.property("here")
            and 0 < i.mapToScene(QPointF(0, i.height() / 2)).y() < height]
    check(len(here) == 1 and here[0].property("index") == pages.property("currentPage"),
          "con la página donde se está marcada")
    chosen_cell = [c for c in cells if not c.property("here")][-1]
    wanted_page = chosen_cell.property("index")
    tap(chosen_cell.objectName(), 1)
    check(not grid_popup.property("opened") and pages.property("currentPage") == wanted_page,
          f"tocar una lleva a ella ({pages.property('currentPage') + 1}, esperada {wanted_page + 1})")

    # Or write the number ("Ir a…" in the same screen).
    tap("pagina", 1)
    tap("ir-numero", 0.8)
    write("20")
    shot("10-ir-a-pagina")
    QTest.keyClick(window, Qt.Key.Key_Return)
    wait(1)
    check(pages.property("currentPage") == 19, f"va a la página 20 ({pages.property('currentPage') + 1})")

    # The handle on the right edge: it shows while the pages move; dragging
    # it jumps through the document.
    edge = width - 12
    touch([(0, "press", QPoint(cx, int(height * 0.6)))])
    for step in range(1, 6):
        touch([(0, "move", QPoint(cx, int(height * 0.6) - step * 20))])
        wait(0.02)
    touch([(0, "release", QPoint(cx, int(height * 0.6) - 100))])
    handle = window.findChild(QQuickItem, "fastScrollThumb")
    check(wait(0.5, lambda: handle.isVisible() and handle.parentItem().opacity() > 0.5), "al mover se ve el asa del borde")
    start_y = int(handle.mapToScene(QPointF(4, handle.height() / 2)).y())
    touch([(0, "press", QPoint(edge, start_y))])
    for step in range(1, 21):
        touch([(0, "move", QPoint(edge, start_y + step * int(height * 0.02)))])
        wait(0.02)
    shot("10-saltar-por-el-borde")
    touch([(0, "release", QPoint(edge, start_y + 20 * int(height * 0.02)))])
    wait(0.5)
    far = pages.property("currentPage")
    check(far > 25, f"arrastrar por el borde salta por el documento (página {far + 1})")
    tap("pagina", 1)
    tap("ir-numero", 0.8)
    write("20")
    QTest.keyClick(window, Qt.Key.Key_Return)
    wait(1)
    check(pages.property("currentPage") == 19, "y vuelve a la 20 para lo que sigue")

    # Aspecto: sepia and night paper.
    tap("aspecto", 0.8)
    tap("papel-sepia", 1.5)
    check(reader.tone == "sepia", "el papel sepia se elige")
    shot("11-sepia")
    tap("papel-noche", 1.5)
    check(reader.tone == "noche", "el papel de noche se elige")
    shot("12-noche")
    touch([(0, "press", QPoint(cx, height // 6))])  # outside the panel: it closes
    touch([(0, "release", QPoint(cx, height // 6))])
    wait(1.5)
    check(item("papel-noche") is None or not item("papel-noche").isVisible(),
          "tocar fuera cierra el panel de aspecto")
    check(window.property("barsShown"), "y no oculta las barras")
    shot("13-noche-leyendo")
    reader.setTone("claro")

    # ---- Anotar (M.3): select, mark, remove, draw, undo. ----
    marks = reader.marks
    page = pages.property("currentPage")
    start_count = marks.count(page)

    def sitio(name):
        """Where the app said a thing is (its "Sitio" line; on the computer, dpr 1)."""
        for line in reversed(LOG):
            parts = line.split()
            if len(parts) == 4 and parts[0] == "Sitio" and parts[1] == name:
                return QPoint(int(parts[2]), int(parts[3]))
        return None

    def hold(point, seconds=1.2):
        touch([(0, "press", point)])
        wait(seconds)
        touch([(0, "release", point)])
        wait(0.3)

    def stroke(points, pause=0.016):
        touch([(0, "press", points[0])])
        for point in points[1:]:
            time.sleep(pause)
            touch([(0, "move", point)])
        touch([(0, "release", points[-1])])

    def kinds(number):
        with reader.lock:
            return sorted(a.type[1] for a in reader.document[number].annots() or ())

    wait(2, lambda: not pages.property("moving"))
    wait(1)
    LOG.clear()
    window.findChild(QObject, "reportBars").start()
    check(wait(3, lambda: sitio("palabra") is not None), "se sabe dónde hay una palabra")
    word = sitio("palabra")
    hold(word)
    selection = window.property("sel")
    selection = selection.toVariant() if hasattr(selection, "toVariant") else selection
    check(bool(selection) and selection["stop"] > selection["start"], "una pulsación larga selecciona la palabra")
    check(wait(1, lambda: item("selMenu").isVisible()), "y sale el menú (colores, Subrayar, Tachar, Copiar)")
    check(item("asaInicio").isVisible() and item("asaFin").isVisible(), "con las dos asas")
    shot("14-seleccionar")
    first_stop = selection["stop"]
    handle = item("asaFin")
    grip = handle.mapToScene(QPointF(handle.width() / 2, handle.height() / 2)).toPoint()
    stroke([grip + QPoint(step * 12, step * 2) for step in range(12)])
    wait(0.5)
    selection = window.property("sel")
    selection = selection.toVariant() if hasattr(selection, "toVariant") else selection
    check(selection["stop"] > first_stop, f"arrastrar el asa amplía la selección ({first_stop} → {selection['stop']})")
    shot("15-seleccion-ampliada")
    tap("color-0", 1)
    check(marks.count(page) == start_count + 1 and "Highlight" in kinds(page), "un color resalta lo seleccionado")
    check(window.property("sel") is None, "y la selección se va")
    check(item("notice").isVisible(), "sale el aviso con «Deshacer»")
    shot("16-resaltado")
    tap("deshacer-aviso", 1)
    check(marks.count(page) == start_count, "«Deshacer» del aviso lo quita")
    marks.redo()
    wait(1)
    check(marks.count(page) == start_count + 1, "y Rehacer lo vuelve a poner")
    # A touch on it offers to remove it.
    touch([(0, "press", word)])
    touch([(0, "release", word)])
    check(wait(2, lambda: item("markMenu").isVisible()), "tocar lo resaltado ofrece borrarlo")
    shot("17-tocar-resaltado")
    check(window.property("barsShown"), "y no oculta las barras")
    tap("borrar", 1)
    check(marks.count(page) == start_count, "«Borrar» lo quita")
    hold(word)
    tap("subrayar", 1)
    check("Underline" in kinds(page), "«Subrayar» subraya")
    hold(word)
    check(window.property("sel") is not None, "otra selección")
    for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
        event = QKeyEvent(kind, Qt.Key.Key_Back, Qt.KeyboardModifier.NoModifier)
        event.setAccepted(False)
        QGuiApplication.sendEvent(window, event)
        taken = event.isAccepted()
    wait(0.3)
    check(window.property("sel") is None and taken, "el botón de volver suelta la selección")

    # Drawing: one finger draws, two fingers move and zoom.
    tap("anotar", 0.5)
    check(window.property("drawing"), "«Anotar» pone el dedo a dibujar")
    shot("18-anotar")
    before = marks.count(page)
    stroke([QPoint(80 + step * 12, int(height * 0.40) + (step % 6) * 10) for step in range(22)])
    check(wait(2, lambda: marks.count(page) == before + 1) and "Ink" in kinds(page), "un dedo dibuja")
    wait(0.8)
    shot("19-dibujo")
    page_before = pages.property("currentPage")
    touch([(0, "press", QPoint(cx - 40, cy)), (1, "press", QPoint(cx + 40, cy))])
    for step in range(1, 16):
        spread = 40 + step * 8
        time.sleep(0.016)
        touch([(0, "move", QPoint(cx - spread, cy)), (1, "move", QPoint(cx + spread, cy))])
    touch([(0, "release", QPoint(cx - 160, cy)), (1, "release", QPoint(cx + 160, cy))])
    wait(0.5)
    check(window.property("zoom") > 1.5, f"dos dedos amplían ({window.property('zoom'):.2f})")
    check(marks.count(page) == before + 1, "y no dibujan")
    check(pages.property("currentPage") == page_before,
          f"y se queda en la misma página ({pages.property('currentPage') + 1})")
    shot("20-dibujar-ampliado")
    touch([(0, "press", QPoint(cx - 150, cy)), (1, "press", QPoint(cx + 150, cy))])
    for step in range(1, 16):
        spread = 150 - step * 9
        time.sleep(0.016)
        touch([(0, "move", QPoint(cx - spread, cy)), (1, "move", QPoint(cx + spread, cy))])
    touch([(0, "release", QPoint(cx - 15, cy)), (1, "release", QPoint(cx + 15, cy))])
    wait(0.5)
    check(window.property("zoom") < 1.05, "y vuelven a alejar")
    check(pages.property("currentPage") == page_before,
          f"sin cambiar de página ({pages.property('currentPage') + 1})")
    page = pages.property("currentPage")
    before = marks.count(page)
    tap("lapiz-color", 0.8)
    tap("lapiz-1", 0.4)
    tap("grosor-2", 0.4)
    QMetaObject.invokeMethod(window, "goBack")
    wait(0.5)
    stroke([QPoint(80 + step * 12, int(height * 0.60)) for step in range(22)])
    check(wait(2, lambda: marks.count(page) == before + 1), "otro color y otro grosor")
    tap("goma", 0.3)
    # (Only over that one: there are others near it.)
    stroke([QPoint(200, int(height * 0.60) - 14 + step * 2) for step in range(15)], pause=0.07)
    check(wait(2, lambda: marks.count(page) == before), "la goma borra lo que toca")
    tap("deshacer", 0.5)
    check(marks.count(page) == before + 1, "«Deshacer» lo devuelve")
    shot("21-goma-deshacer")
    tap("listo", 0.5)
    check(not window.property("drawing"), "«Listo» vuelve a leer")

    # Notes: from the menu of a selection, by touching one, on an empty place.
    def scene(number, fx, fy):
        """Where a place of a page is on the screen (the page's item, found by its place)."""
        pages_items = [i for i in items(pages) if i.property("index") == number and i.property("ratio")]
        page_item = pages_items[0]
        return page_item.mapToScene(QPointF(fx * page_item.width(), fy * page_item.height())).toPoint()

    def notes_on(number):
        """The notes of a page: (text, rect). With the lock: the screen draws in other threads."""
        with reader.lock:
            return [(a.info["content"], tuple(a.rect)) for a in reader.document[number].annots() or ()
                    if a.type[1] == "Text"]

    def editor_open():
        editor = item("noteText")
        return editor is not None and editor.isVisible()

    page = pages.property("currentPage")
    hold(word)
    tap("nota", 0.8)
    check(editor_open(), "«Nota» abre la nota para escribirla")
    write("Repasar este artículo")
    shot("22-nota-nueva")
    tap("guardarNota", 0.8)
    check(len(notes_on(page)) == 1 and notes_on(page)[0][0] == "Repasar este artículo",
          "«Guardar» pone la nota en la página")
    wait(1)
    shot("23-nota-puesta")
    with reader.lock:
        r = reader.document[page].rect
    x0, y0, x1, y1 = notes_on(page)[0][1]
    at = scene(page, ((x0 + x1) / 2 - r.x0) / r.width, ((y0 + y1) / 2 - r.y0) / r.height)
    touch([(0, "press", at)])
    touch([(0, "release", at)])
    check(wait(2, editor_open) and item("noteText").property("text") == "Repasar este artículo",
          "tocar la nota la abre con lo que dice")
    write(" y el 99")
    tap("guardarNota", 0.8)
    check(notes_on(page)[0][0] == "Repasar este artículo y el 99", "y se puede cambiar")
    touch([(0, "press", at)])
    touch([(0, "release", at)])
    wait(2, editor_open)
    tap("borrarNota", 0.8)
    check(not notes_on(page), "«Borrar» la quita")
    # A long press where there is no text: a note there.
    blank = scene(page, 0.03, 0.5)
    blank.setY(min(max(blank.y(), height // 3), height * 2 // 3))  # the margin, where it is on the screen
    hold(blank)
    check(wait(2, editor_open), "una pulsación larga sin texto debajo abre una nota nueva")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait(0.5)

    # A selection that goes on to the next page: marked on both.
    first, second = page, page + 1
    end_caret = marks.caretAt(second, 0.5, 0.12)
    start_caret = marks.caretAt(first, 0.5, 0.85)
    QMetaObject.invokeMethod(window, "setSelection", Q_ARG("QVariant", {
        "page": first, "start": start_caret, "endPage": second, "stop": end_caret}))
    wait(0.8)
    on_both = window.property("selRects")
    on_both = on_both.toVariant() if hasattr(on_both, "toVariant") else on_both
    check(len(on_both.get(first, on_both.get(str(first), []))) > 0
          and len(on_both.get(second, on_both.get(str(second), []))) > 0,
          "la selección puede seguir en la página siguiente")
    shot("24-seleccion-dos-paginas")
    before = (marks.count(first), marks.count(second))
    tap("color-1", 1)
    check((marks.count(first), marks.count(second)) == (before[0] + 1, before[1] + 1),
          "y se resalta en las dos")

    # A pen that feels how hard it presses: the line is thicker where it pressed more.
    import app.core.drawing as drawing  # noqa: E402
    marks.draw(page, [[0.2 + i * 0.03, 0.3] for i in range(10)], "#1565c0", 1,
               [0.1 + i * 0.09 for i in range(10)])
    with reader.lock:
        pressed = [d for d in drawing.page_drawings(reader.document, page) if d.kind == "ink" and d.pressures]
    check(len(pressed) == 1, "la presión del lápiz se guarda como en el ordenador")

    # What is marked here is what the computer sees: the same annotations, by
    # the desktop program's own reading, and the page looks the same.
    saved = DATA / "anotado.pdf"
    reader.document.save(str(saved))
    from app.core.drawing import page_drawings  # noqa: E402
    again = pymupdf.open(str(saved))
    here = sorted((d.kind, d.name) for d in page_drawings(reader.document, page))
    there = sorted((d.kind, d.name) for d in page_drawings(again, page))
    check(here == there and all(name.startswith("lectorpdf-") for _, name in there),
          f"el programa de ordenador lee lo mismo ({[k for k, _ in there]})")
    look = lambda doc: doc[page].get_pixmap(matrix=pymupdf.Matrix(1, 1)).samples
    check(look(reader.document) == look(again), "y la página se ve igual")
    pages.setProperty("contentY", pages.property("contentY"))
    QMetaObject.invokeMethod(window, "goToPage", Q_ARG("QVariant", 19))
    wait(1)

    # ---- Opening. ----
    reader.setTone("claro")
    check(item("abrir") is not None and item("abrir").isVisible(), "se ve «Abrir» arriba")
    wait(1.5)  # the page is remembered a second after it stops
    opener = main.Opener()
    opener.engine = engine
    # A PDF sent from another app: the Java side copies it and leaves its path.
    other = DATA / "documentos" / ".llegando" / "Mi contrato.pdf"
    other.parent.mkdir(parents=True)
    doc = pymupdf.open()
    for number in range(3):
        doc.new_page().insert_text((72, 120), f"Segundo documento, página {number + 1}", fontsize=24)
    doc.save(other)
    main.INBOX.write_text(f"{other}\ncontent://prueba/Mi%20contrato.pdf\n", encoding="utf-8")
    check(wait(5, lambda: opener.engine is not engine), "un PDF de otra app se abre solo")
    check(not main.INBOX.exists(), "y el aviso se borra")
    window = opener.engine.rootObjects()[0]
    width, height = (int(n) for n in os.environ.get("PAPIRO_PRUEBA_TAMANO", "412x915").split("x"))
    window.resize(width, height)
    check(opener.engine.reader.name == "Mi contrato" and window.property("pageCount") == 3,
          "es el documento recibido")
    key = str(opener.engine.reader.key)
    check(wait(5, lambda: any(i.startswith("page/") and i.endswith("/" + key) for i in asked)),
          "y se dibujan sus páginas, no las del PDF anterior")
    wait(1.5)
    shot("14-recibido-de-otra-app")
    # "Abrir" with the BOE again: it comes back at page 20, where it was left.
    second = opener.engine
    opener.engine.reader.openUrl(QUrl.fromLocalFile(str(main.sample())).toString())
    check(wait(5, lambda: opener.engine is not second), "«Abrir» abre otro PDF")
    window = opener.engine.rootObjects()[0]
    width, height = (int(n) for n in os.environ.get("PAPIRO_PRUEBA_TAMANO", "412x915").split("x"))
    window.resize(width, height)
    pages = window.findChild(QQuickItem, "pages")
    check(wait(5, lambda: pages.property("currentPage") == 19),
          f"vuelve a la página donde se dejó (20; está en {pages.property('currentPage') + 1})")
    shot("15-vuelve-donde-estaba")
    # Zoomed in, it also comes back zoomed in, at the same place of the page.
    wait(1)
    for _ in range(2):  # a double tap: 2.5
        touch([(0, "press", QPoint(cx, cy))])
        touch([(0, "release", QPoint(cx, cy))])
        wait(0.05)
    check(wait(3, lambda: abs(window.property("zoom") - 2.5) < 0.01), "doble toque: ampliado")
    wait(2.5)  # kept once it stops
    third = opener.engine
    opener.engine.reader.openUrl(QUrl.fromLocalFile(str(main.sample())).toString())
    check(wait(5, lambda: opener.engine is not third), "se abre otra vez")
    window = opener.engine.rootObjects()[0]
    window.resize(width, height)
    pages = window.findChild(QQuickItem, "pages")
    check(wait(5, lambda: abs(window.property("zoom") - 2.5) < 0.05 and pages.property("currentPage") == 19),
          f"vuelve ampliado y en su página (zoom {window.property('zoom'):.2f}, página {pages.property('currentPage') + 1})")
    shot("15-vuelve-ampliado")
    for _ in range(2):  # back to the page's width for what follows
        touch([(0, "press", QPoint(cx, cy))])
        touch([(0, "release", QPoint(cx, cy))])
        wait(0.05)
    check(wait(3, lambda: window.property("zoom") < 1.01), "y otro doble toque vuelve al ancho")
    wait(2.5)
    check(main.settings().value("ultimo") == str(main.sample()), "recuerda el último documento")

    # ---- Not losing anything (M.4). ----
    reader = opener.engine.reader
    check(reader.recovered > 0, f"lo marcado en el BOE vuelve al abrirlo otra vez ({reader.recovered} cambios)")
    check(window.property("unsaved") and wait(2, lambda: item("guardar") is not None and item("guardar").isVisible()),
          "y «Guardar» sale arriba")
    shot("16-recuperado")

    from app.core.journal import Journal  # noqa: E402
    from app.core.notes import page_notes  # noqa: E402
    from app.core.versions import Versions  # noqa: E402

    def notes_in(path):
        with pymupdf.open(str(path)) as doc:
            return [n.text for n in page_notes(doc, 0)]

    def open_again(path):
        """As if Android had closed the app: the screen goes, nothing is saved."""
        old = opener.engine
        check(opener.open(path), f"se abre {path.name}")
        globals()["window"] = opener.engine.rootObjects()[0]
        globals()["window"].resize(width, height)
        wait(1)
        return opener.engine is not old

    def item_in(name):
        found = [i for i in items(globals()["window"].contentItem()) if i.objectName() == name]
        popups = globals()["window"].findChildren(QQuickItem, name)
        return (found or popups or [None])[0]

    work = DATA / "trabajo.pdf"
    work.write_bytes((DATA / "documentos" / "Mi contrato.pdf").read_bytes())
    open_again(work)
    window = opener.engine.rootObjects()[0]
    marks = opener.engine.reader.marks
    marks.addNote(0, 0.5, 0.5, "Primera nota")
    check(window.property("unsaved") and notes_in(work) == [], "una nota nueva está sin guardar, no en el PDF")
    open_again(work)  # closed by force
    window = opener.engine.rootObjects()[0]
    reader = opener.engine.reader
    check(reader.recovered == 1 and [n.text for n in page_notes(reader.document, 0)] == ["Primera nota"],
          "cerrada a la fuerza, al volver la nota sigue ahí")
    check(wait(3, lambda: "Se ha recuperado 1 cambio sin guardar" in LOG[-40:] or
               any("recuperado 1 cambio" in line for line in LOG[-40:])), "y lo dice")
    wait(1)
    found = item_in("guardar")
    check(found is not None and found.isVisible(), "se ve «Guardar»")
    centre = found.mapToScene(QPointF(found.width() / 2, found.height() / 2)).toPoint()
    touch([(0, "press", centre)])
    touch([(0, "release", centre)])
    check(wait(5, lambda: not window.property("unsaved")), "«Guardar» guarda")
    check(notes_in(work) == ["Primera nota"], "y la nota está en el PDF")
    check(not any(p.path == work for p in Journal(main.JOURNAL).pending()), "el diario ya no la tiene pendiente")
    check(len(Versions(main.VERSIONS).of(work)) == 1, "se guarda una copia de cómo estaba (versiones anteriores)")
    shot("17-guardado")

    # Back with changes: the question; "No guardar" leaves the PDF as it is.
    reader = opener.engine.reader
    reader.marks.addNote(0, 0.3, 0.3, "Segunda nota")
    for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
        QGuiApplication.sendEvent(window, QKeyEvent(kind, Qt.Key.Key_Back, Qt.KeyboardModifier.NoModifier))
    wait(1)
    question = window.findChild(QObject, "saveQuestion")
    check(question is not None and question.property("opened"), "atrás con cambios pregunta si guardar")
    shot("18-pregunta-guardar")
    first = opener.engine
    no = item_in("pregunta-no-guardar")
    check(no is not None and no.isVisible(), "se ve «No guardar»")
    centre = no.mapToScene(QPointF(no.width() / 2, no.height() / 2)).toPoint()
    touch([(0, "press", centre)])
    touch([(0, "release", centre)])
    check(wait(5, lambda: opener.engine is not first), "«No guardar» vuelve a abrir el PDF")
    check(LOG.count("Salir de la app") == 1, "y sale de la app")
    window = opener.engine.rootObjects()[0]
    width, height = (int(n) for n in os.environ.get("PAPIRO_PRUEBA_TAMANO", "412x915").split("x"))
    window.resize(width, height)
    reader = opener.engine.reader
    check([n.text for n in page_notes(reader.document, 0)] == ["Primera nota"] and reader.recovered == 0,
          "tal como estaba guardado")
    check(len(Journal(main.JOURNAL).discarded()) >= 1, "y lo no guardado queda aparte unos días")
    check(not window.property("backCloses"), "sin cambios, atrás sale de la app")
    leaving, taken = LOG.count("Salir de la app"), []
    for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
        event = QKeyEvent(kind, Qt.Key.Key_Back, Qt.KeyboardModifier.NoModifier)
        QGuiApplication.sendEvent(window, event)
        taken.append(event.isAccepted())
    check(all(taken) and LOG.count("Salir de la app") == leaving + 1, "y lo hace la app: Qt no decide")
    # The question answered "Guardar": saved, and out of the app.
    globals()["window"] = window
    reader.marks.addNote(0, 0.3, 0.3, "Tercera nota")
    for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
        QGuiApplication.sendEvent(window, QKeyEvent(kind, Qt.Key.Key_Back, Qt.KeyboardModifier.NoModifier))
    wait(1)
    yes = item_in("pregunta-guardar")
    centre = yes.mapToScene(QPointF(yes.width() / 2, yes.height() / 2)).toPoint()
    touch([(0, "press", centre)])
    touch([(0, "release", centre)])
    check(wait(5, lambda: not window.property("unsaved")), "«Guardar» de la pregunta guarda")
    check(wait(3, lambda: LOG.count("Salir de la app") == leaving + 2), "y sale de la app")

    # A note being written comes back too.
    reader.marks.noteDraft(0, 0.7, 0.2, "", "Nota a medio escribir")
    open_again(work)
    reader = opener.engine.reader
    window = opener.engine.rootObjects()[0]
    check(sorted(n.text for n in page_notes(reader.document, 0)) == ["Nota a medio escribir", "Primera nota", "Tercera nota"],
          "una nota a medio escribir vuelve si se cierra la app")
    reader.marks.undo()
    check(not window.property("unsaved"), "y se puede deshacer")

    # The same PDF received again opens its own copy, with what was saved.
    from documentos import ARRIVING, place_received  # noqa: E402
    received_in = DATA / "documentos"
    arriving = received_in / ARRIVING
    original = (DATA / "trabajo.pdf").read_bytes()
    (arriving / "llega.pdf").write_bytes(original)
    first_copy = place_received(arriving / "llega.pdf", received_in)
    (arriving / "llega.pdf").write_bytes(original)
    second_copy = place_received(arriving / "llega.pdf", received_in)
    check(first_copy == second_copy == received_in / "llega.pdf" and not (arriving / "llega.pdf").exists(),
          "el mismo PDF recibido otra vez abre la misma copia")
    (arriving / "llega.pdf").write_bytes(original + b"\n%otro")
    third = place_received(arriving / "llega.pdf", received_in)
    check(third == received_in / "llega (2).pdf", "otro PDF con el mismo nombre no pisa la copia")

    # The document's menu: earlier versions, changes set aside, a copy.
    def tap_in(name):
        found = item_in(name)
        check(found is not None and found.isVisible(), f"se ve «{name}»")
        if found is None:
            return
        def middle():
            return found.mapToScene(QPointF(found.width() / 2, found.height() / 2)).toPoint()
        window = globals()["window"]
        for _ in range(5):  # on a phone on its side, the document's menu scrolls
            if not name.startswith("menu-") or middle().y() < window.height() - 10:
                break
            low = QPoint(window.width() // 2, window.height() - 40)
            touch([(0, "press", low)])
            for step in range(1, 9):
                wait(0.016)
                touch([(0, "move", low - QPoint(0, 20 * step))])
            touch([(0, "release", low - QPoint(0, 160))])
            wait(0.6)
        centre = middle()
        touch([(0, "press", centre)])
        touch([(0, "release", centre)])
        wait(0.8)

    def popup(name):
        found = globals()["window"].findChild(QObject, name)
        return found is not None and found.property("opened")

    def texts_now():
        with opener.engine.reader.lock:
            return sorted(n.text for n in page_notes(opener.engine.reader.document, 0))

    open_again(work)
    window = opener.engine.rootObjects()[0]
    globals()["window"] = window
    before = len(Versions(main.VERSIONS).of(work))
    check(before >= 2, f"hay versiones anteriores ({before})")
    tap_in("documento")
    check(popup("docMenu"), "tocar el nombre abre el menú del documento")
    shot("19-menu-documento")
    tap_in("menu-versiones")
    check(popup("versionsDialog"), "«Versiones anteriores» enseña la lista")
    shot("20-versiones")
    tap_in("version-0")
    tap_in("volver-version")
    check(wait(5, lambda: any("Vuelta a la versión 1" in line for line in LOG)), "y se vuelve a la más reciente")
    wait(1)
    window = opener.engine.rootObjects()[0]
    globals()["window"] = window
    check(texts_now() == ["Primera nota"], f"el PDF está como entonces ({texts_now()})")
    check(len(Versions(main.VERSIONS).of(work)) == before + 1, "y cómo estaba se guarda como otra versión")

    tap_in("documento")
    tap_in("menu-apartados")
    check(popup("asideDialog"), "«Cambios que no guardaste» enseña los apartados")
    shot("21-apartados")
    tap_in("apartado-0")
    check("Segunda nota" in texts_now() and window.property("unsaved"),
          "tocar uno lo vuelve a poner, sin guardar")

    copy = DATA / "copia elegida.pdf"
    check(opener.engine.reader.saveCopy(QUrl.fromLocalFile(str(copy)).toString()), "«Guardar una copia» guarda")
    check(sorted(notes_in(copy)) == texts_now(), "con lo de ahora, también lo no guardado")
    check(notes_in(work) == ["Primera nota"], "y el PDF abierto no cambia")

    old_share = main.SHARED / "viejo.pdf"
    main.SHARED.mkdir(parents=True, exist_ok=True)
    old_share.write_bytes(b"%PDF")
    tap_in("documento")
    tap_in("menu-compartir")
    shared = main.SHARED / "trabajo.pdf"
    check(main.SHARE.read_text(encoding="utf-8").strip() == "trabajo.pdf" and shared.is_file(),
          "«Compartir» deja la copia para la parte Java y le dice cuál es")
    check(sorted(notes_in(shared)) == texts_now(), "con lo de ahora, también lo no guardado")
    check(not old_share.exists() and len(list(main.SHARED.iterdir())) == 1, "y solo la última")

    # "Guardar solo mientras trabajo": off at first; turned on, it saves.
    reader = opener.engine.reader
    check(not reader.property("autoSave"), "«Guardar solo» viene apagado")
    tap_in("documento")
    shot("22-guardar-solo")
    tap_in("menu-guardar-solo")
    check(wait(5, lambda: not window.property("unsaved")), "encenderlo guarda lo pendiente")
    check("Segunda nota" in notes_in(work), "en el PDF")
    globals()["window"].findChild(QObject, "docMenu").close()
    wait(0.5)
    reader.marks.undo()
    check(window.property("unsaved"), "un cambio nuevo queda sin guardar")
    check(wait(5, lambda: not window.property("unsaved")), "y tras un rato sin cambios se guarda solo")
    check("Segunda nota" not in notes_in(work), "también en el PDF")
    leaving = sum("Salir de la app" in line for line in LOG)
    reader.marks.redo()  # and Back at once, before the second goes by
    for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
        QGuiApplication.sendEvent(window, QKeyEvent(kind, Qt.Key.Key_Back, Qt.KeyboardModifier.NoModifier))
    check(wait(5, lambda: sum("Salir de la app" in line for line in LOG) > leaving),
          "con cambios, atrás guarda y sale sin preguntar")
    check(not window.findChild(QObject, "saveQuestion").property("opened"), "sin la pregunta")
    check("Segunda nota" in notes_in(work), "con lo último")
    open_again(work)
    window = opener.engine.rootObjects()[0]
    globals()["window"] = window
    reader = opener.engine.reader
    tap_in("documento")
    leaving = sum("Salir de la app" in line for line in LOG)
    for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
        QGuiApplication.sendEvent(window, QKeyEvent(kind, Qt.Key.Key_Back, Qt.KeyboardModifier.NoModifier))
    wait(0.5)
    check(not window.findChild(QObject, "docMenu").property("opened"), "atrás cierra el menú del documento")
    check(sum("Salir de la app" in line for line in LOG) == leaving, "sin salir de la app")
    reader.setProperty("autoSave", False)
    check(not main.settings().value("guardar_solo", False, type=bool), "y se apaga")

    if FAILS:
        print(f"{len(FAILS)} pruebas fallan")
        return 1
    print("Todos los gestos funcionan")
    return 0


if __name__ == "__main__":
    code = main_test(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
    sys.stdout.flush()
    os._exit(code)  # without tearing down QML after the reader is gone
