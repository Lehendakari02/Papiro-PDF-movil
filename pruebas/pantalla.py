"""The app's screen in a test: real touches, what is seen, screenshots.

Used by the tests of the reading screen (probar_lector.py and the ones after
it). ``Screen`` opens the app with a folder of its own, as on the phone, and
always looks at the PDF open now (opening another replaces the window).
"""

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
DATA = Path(tempfile.mkdtemp(prefix="papiro-movil-"))
os.environ["PAPIRO_DATOS"] = str(DATA)
os.environ["LANG"] = os.environ["LANGUAGE"] = "es_ES.UTF-8"  # a phone in Spanish

import main  # noqa: E402
from PySide6.QtCore import QObject, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QFont, QGuiApplication, QKeyEvent  # noqa: E402
from PySide6.QtQuick import QQuickItem  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

FAILS = []
LOG = []  # what the app printed


class Tee:
    def __init__(self, out):
        self.out = out

    def write(self, text):
        LOG.extend(text.splitlines())
        return self.out.write(text)

    def flush(self):
        self.out.flush()


def check(condition, message):
    print(("OK   " if condition else "FALLA ") + message, flush=True)
    if not condition:
        FAILS.append(message)
    return bool(condition)


def wait(seconds, until=None):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QGuiApplication.processEvents()
        if until and until():
            return True
        time.sleep(0.01)
    return bool(until and until())


def plain(value):
    """A QML value (a list, an object) as Python's."""
    return value.toVariant() if hasattr(value, "toVariant") else value


class Screen:
    def __init__(self, folder, path=None):
        sys.stdout = Tee(sys.stdout)
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.app = QGuiApplication(sys.argv[:1])
        if os.environ.get("PAPIRO_PRUEBA_LETRA"):  # another letter, wider: each phone has its own
            self.app.setFont(QFont(os.environ["PAPIRO_PRUEBA_LETRA"]))
        main.settings().clear()
        self.size = tuple(int(n) for n in os.environ.get("PAPIRO_PRUEBA_TAMANO", "412x915").split("x"))
        self.device = QTest.createTouchDevice()
        self.opener = main.Opener()
        if path is None:
            self.opener.first()
        else:
            self.opener.open(path)
        self.fit()
        if path is None:
            self.shot("0-bienvenida")
            check(self.popup("documents") and self.whole("ver-ejemplo") and self.whole("abrir-otro"),
                  "la primera vez, una bienvenida")
            self.tap("ver-ejemplo")

    # What is open now.
    @property
    def reader(self):
        return self.opener.engine.reader

    @property
    def window(self):
        return self.opener.engine.rootObjects()[0]

    @property
    def pages(self):
        return self.window.findChild(QQuickItem, "pages")

    @property
    def page(self):
        return self.pages.property("currentPage")

    def fit(self, size=None):
        self.window.resize(*(size or self.size))
        wait(1.2)

    def open(self, path):
        done = self.opener.open(path)
        self.fit()
        return done

    def state(self, name):
        return plain(self.window.property(name))

    def shot(self, name):
        wait(0.4)
        self.window.grabWindow().save(str(self.folder / f"{name}.png"))
        if "PAPIRO_AUDITA" in os.environ:  # buttons without a name, small, texts cut… (pruebas/mirar.py)
            import mirar
            mirar.look(self.window, name)

    # Things on the screen, by their objectName.
    def items(self, root=None):
        for child in (root or self.window.contentItem()).childItems():
            yield child
            yield from self.items(child)

    def item(self, name):
        found = [i for i in self.items() if i.objectName() == name]
        return next((i for i in found if i.isVisible()), found[0] if found else None)

    def seen(self, name):
        found = self.item(name)
        if found is None or not found.isVisible():
            return False
        middle = self.middle(found)
        return 0 <= middle.x() <= self.window.width() and 0 <= middle.y() <= self.window.height()

    def whole(self, name):
        """Seen, and no part of it outside the screen."""
        found = self.item(name)
        if found is None or not found.isVisible():
            return False
        a, b = found.mapToScene(QPointF(0, 0)), found.mapToScene(QPointF(found.width(), found.height()))
        return a.x() > -1 and a.y() > -1 and b.x() < self.window.width() + 1 and b.y() < self.window.height() + 1

    def popup(self, name):
        found = self.window.findChild(QObject, name)
        return found is not None and bool(found.property("opened"))

    @staticmethod
    def middle(item):
        return item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()

    # Fingers and keys.
    def touch(self, *points):
        sequence = QTest.touchEvent(self.window, self.device)
        for finger, kind, point in points:
            getattr(sequence, kind)(finger, point, self.window)
        sequence.commit()
        QGuiApplication.processEvents()

    def tap_at(self, point, pause=0.7):
        self.touch((0, "press", point))
        self.touch((0, "release", point))
        wait(pause)

    def tap(self, name, pause=0.7):
        if name.startswith("menu-"):  # on a phone on its side, the document's menu scrolls
            for _ in range(5):
                if self.item(name) is None or self.whole(name):
                    break
                x, low = self.window.width() // 2, self.window.height() - 40
                self.drag([QPoint(x, low - 20 * i) for i in range(9)])
                wait(0.8)  # until it is still: a touch before that only stops it
        if check(self.seen(name), f"se ve «{name}»"):
            self.tap_at(self.middle(self.item(name)), pause)

    def hold_at(self, point, seconds=1.2):
        self.touch((0, "press", point))
        wait(seconds)
        self.touch((0, "release", point))
        wait(0.4)

    def drag(self, points, pause=0.016):
        self.touch((0, "press", points[0]))
        for point in points[1:]:
            wait(pause)
            self.touch((0, "move", point))
        self.touch((0, "release", points[-1]))
        wait(0.4)

    def write(self, text):
        for char in text:
            for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
                QGuiApplication.sendEvent(self.window, QKeyEvent(kind, 0, Qt.KeyboardModifier.NoModifier, char))
        wait(0.1)

    def enter(self):
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        wait(0.3)

    def back(self):
        """Android's Back; returns whether it closed something (else the app goes to the background)."""
        taken, left = [], LOG.count("Salir de la app")
        for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
            event = QKeyEvent(kind, Qt.Key.Key_Back, Qt.KeyboardModifier.NoModifier)
            event.setAccepted(False)
            QGuiApplication.sendEvent(self.window, event)
            taken.append(event.isAccepted())
        wait(0.6)
        return all(taken) and LOG.count("Salir de la app") == left

    # Places of a page.
    def scene(self, number, fx, fy):
        page = next(i for i in self.items(self.pages) if i.property("index") == number and i.property("ratio"))
        return page.mapToScene(QPointF(fx * page.width(), fy * page.height())).toPoint()

    def go(self, page):
        from PySide6.QtCore import Q_ARG, QMetaObject
        QMetaObject.invokeMethod(self.window, "goToPage", Q_ARG("QVariant", page))
        wait(0.6)

    def bring(self, page, fx, fy):
        """Scrolls until a place of a page is seen, and returns where it is."""
        from PySide6.QtCore import Q_ARG, QMetaObject
        QMetaObject.invokeMethod(self.window, "jumpTo", Q_ARG("QVariant", page), Q_ARG("QVariant", max(0.0, fy - 0.04)))
        wait(0.6)
        return self.scene(page, fx, fy)


def finish():
    print(f"{len(FAILS)} pruebas fallan: {FAILS}" if FAILS else "Todo funciona", flush=True)
    sys.stdout.flush()
    os._exit(1 if FAILS else 0)  # without tearing down QML after the reader is gone
