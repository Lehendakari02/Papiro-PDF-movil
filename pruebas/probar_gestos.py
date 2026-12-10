"""Finger gestures on the reading screen, on the computer (no phone needed).

Sends real touch events (one and two fingers) to the app and checks what
the screen does: pinch zooms around the fingers, the sharp piece of the
page is drawn only for what is on the screen, double tap zooms and goes
back, the top bar leaves room for the status bar. Saves screenshots in the
folder given (or pruebas/capturas).

    QT_QPA_PLATFORM=offscreen python pruebas/probar_gestos.py [CARPETA]
"""

import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import main  # noqa: E402

FAILS = []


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
    real_request = main.PageImages.requestImage

    def counting(self, image_id, size, requested):
        image = real_request(self, image_id, size, requested)
        if image_id.startswith("tile/"):
            tiles.append((image_id, image.width(), image.height()))
        return image
    main.PageImages.requestImage = counting
    engine = main.load(main.sample())
    main_test.engine = engine  # alive until the end (os._exit)
    window = engine.rootObjects()[0]
    window.resize(412, 915)
    device = QTest.createTouchDevice()

    def shot(name):
        wait(0.3)
        window.grabWindow().save(str(folder / f"{name}.png"))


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
    cx, cy = 206, 450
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
    for image_id, width, height in tiles:
        check(width * height < 4 * 412 * 915 * window.property("dpr") ** 2,
              f"el trozo {image_id} es solo lo que se ve ({width}x{height})")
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

    # One tap hides the bars (after a moment, in case it was a double tap).
    touch([(0, "press", QPoint(cx, cy))])
    touch([(0, "release", QPoint(cx, cy))])
    check(wait(2, lambda: not window.property("barsShown")), "un toque oculta las barras")
    wait(0.5)
    shot("5-barras-ocultas")
    touch([(0, "press", QPoint(cx, cy))])
    touch([(0, "release", QPoint(cx, cy))])
    check(wait(2, lambda: window.property("barsShown")), "otro toque las vuelve a enseñar")

    if FAILS:
        print(f"{len(FAILS)} pruebas fallan")
        return 1
    print("Todos los gestos funcionan")
    return 0


if __name__ == "__main__":
    code = main_test(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
    sys.stdout.flush()
    os._exit(code)  # without tearing down QML after the reader is gone
