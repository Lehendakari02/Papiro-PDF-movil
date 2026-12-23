"""Papiro PDF for phones: the reading screen.

Pages are drawn by PyMuPDF and shown by Qt Quick: one finger scrolls,
two fingers zoom, a double tap zooms in or back. Zoomed in, only the piece
of the page on the screen is drawn sharp (a whole page at 6x would take
a minute on a slow phone).

Searching and the outline come from the desktop program (its ``app/core``,
see ``papiro_core.py``): "articulo" finds "Artículo" here exactly as there.

Which PDF: one sent from another app ("Abrir con", "Compartir"; the Java
side copies it and leaves its path in ``papiro-abrir.txt``, see
android/recetas/actividad), one chosen with "Abrir", or else the last one
read, each at the page where it was left.
"""

import contextlib
import os
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote

import pymupdf
from PySide6.QtCore import (QEvent, QFile, QFileInfo, QIODevice, QMetaObject, QObject, Property, QSettings,
                            QTimer, Signal, Slot, QUrl, Qt)
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core.journal import Journal
from app.core.outline import read_outline
from app.core.save_checks import is_signed
from app.core.saving import SaveError, write_copy
from app.core.versions import VersionError, Versions
from app.core.search import search_document
from anotar import Annotations
from documentos import ARRIVING, place_received, save_in_place

HERE = Path(__file__).resolve().parent
STARTED = time.perf_counter()
# The app's own folder: on the phone, its private files (ANDROID_PRIVATE).
DATA = Path(os.environ.get("PAPIRO_DATOS") or os.environ.get("ANDROID_PRIVATE")
            or Path.home() / ".papiro-movil")
INBOX = DATA / "papiro-abrir.txt"   # written by the Java side: path of a PDF received
LEAVE = DATA / "papiro-salir.txt"   # written here: the Java side sends the app to the background
DOCUMENTS = DATA / "documentos"     # copies of the PDF received or chosen
JOURNAL = DATA / "diario"           # every change, the moment it is made (app.core.journal)
VERSIONS = DATA / "versiones"       # each file as it was before saving (app.core.versions)
SHARED = DATA / "compartir"         # the copy being shared; the Java side lends it to the other app
SHARE = DATA / "papiro-compartir.txt"  # written here: the Java side opens Android's "Compartir"


def settings():
    return QSettings("Papiro PDF", "Papiro PDF movil")

# The paper, as in the desktop program (its app/ui/theme.py): only the screen
# changes, never the PDF.
# Sepia: every colour of the page is multiplied by a warm tone.
# Night: the page is inverted, then black is lifted to a dark grey and white
# lowered to a soft grey, so the contrast does not tire the eyes.
_MODES = QPainter.CompositionMode
TONES = {
    "claro": (),
    "sepia": ((_MODES.CompositionMode_Multiply, "#f6ecd4"),),
    "noche": ((_MODES.CompositionMode_Difference, "#ffffff"),
              (_MODES.CompositionMode_Screen, "#1e2025"),
              (_MODES.CompositionMode_Multiply, "#d9dbe0")),
}


def tinted(image, tone):
    """The page image with the paper's tone."""
    steps = TONES.get(tone, ())
    if not steps:
        return image
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    painter = QPainter(image)
    for mode, colour in steps:
        painter.setCompositionMode(mode)
        painter.fillRect(image.rect(), QColor(colour))
    painter.end()
    return image


class PageImages(QQuickImageProvider):
    """Draws pages for the screen.

    "page/<tone>/<number>/<width>": the whole page, <width> pixels wide. Used
    at the normal size (page as wide as the screen), so it is cheap.
    "tile/<tone>/<number>/<width>/<x0>/<y0>/<x1>/<y1>": only a piece of the
    page, as if the whole page were <width> pixels wide; the piece goes from
    (x0, y0) to (x1, y1), as fractions of the page (0 to 1). Used when
    zoomed in, so only what is on the screen is drawn.
    """

    def __init__(self, document, lock):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.document = document
        self.lock = lock  # the screen draws in several threads; marks change the pages

    def requestImage(self, image_id, size, requested_size):
        started = time.perf_counter()
        # "/<revision>/<document>" at the end: only so a page changed, or another
        # PDF's, is not taken from Qt's cache.
        kind, tone, number, width, *piece = image_id.split("/")
        with self.lock:
            return self._draw(started, kind, tone, number, width, piece, size)

    def _draw(self, started, kind, tone, number, width, piece, size):
        page = self.document[int(number)]
        zoom = max(int(width), 1) / page.rect.width
        clip = None
        if kind == "tile":
            x0, y0, x1, y1 = (float(part) for part in piece[:4])
            r = page.rect
            clip = pymupdf.Rect(r.x0 + x0 * r.width, r.y0 + y0 * r.height,
                                r.x0 + x1 * r.width, r.y0 + y1 * r.height)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False)
        image = QImage(pixmap.samples, pixmap.width, pixmap.height,
                       pixmap.stride, QImage.Format.Format_RGB888).copy()
        image = tinted(image, tone)
        size.setWidth(image.width())
        size.setHeight(image.height())
        if kind == "tile":
            print(f"Trozo de la página {int(number) + 1}: {image.width()}x{image.height()} "
                  f"en {time.perf_counter() - started:.2f} s", flush=True)
        return image


class Reader(QObject):
    """What the QML side needs to know about the open document."""

    changed = Signal()
    toneChanged = Signal()
    # Search results arrive page by page, so the first ones show at once:
    # (search number, page, [{"page", "rects", "nextRects", "before", "match", "after"}]).
    searchFound = Signal(int, int, "QVariantList")
    searchFinished = Signal(int, int)  # search number, how many results
    savingChanged = Signal()
    # Saving finished: True and "" if it worked, else False and why.
    savedDone = Signal(bool, str)
    _saveOver = Signal(int, str)  # from the saving thread to the screen's
    autoSaveChanged = Signal()

    first = True  # the first PDF shown since the app started
    opened = 0    # PDFs opened so far: each one's images have their own addresses

    def __init__(self, document, path, opener=None, lock=None):
        super().__init__()
        self.lock = lock or threading.RLock()
        self._marks = Annotations(document, self.lock, Journal(JOURNAL).of(path))
        self._saving = False
        self._signed = None
        self._kept_version = False  # a copy of the file as it was is kept once per session
        self._saveOver.connect(self._saved)
        self.created = time.perf_counter()
        self.document = document
        self.path = str(path)
        self.opener = opener
        self._name = Path(path).stem
        self.settings = settings()
        tone = self.settings.value("papel", "claro")
        self._tone = tone if tone in TONES else "claro"
        self._search = 0  # number of the search in progress; a new one stops the old
        Reader.opened += 1
        self._key = Reader.opened

    @Property(QObject, constant=True)
    def marks(self):
        """Selecting, marking and drawing (app/anotar.py)."""
        return self._marks

    @Property(int, constant=True)
    def recovered(self):
        """How many changes not saved came back when the document opened."""
        return self._marks.recovered

    @Property(bool, notify=savingChanged)
    def saving(self):
        return self._saving

    # "Guardar solo mientras trabajo", as in the desktop program: off unless
    # the person turns it on. Then the PDF is saved after a while with no
    # changes (30 s), when the app goes to the background and at Back.
    def _auto_save(self):
        return self.settings.value("guardar_solo", False, type=bool)

    def _set_auto_save(self, on):
        if bool(on) == self._auto_save():
            return
        self.settings.setValue("guardar_solo", bool(on))
        self.settings.sync()
        print(f"Guardar solo: {'sí' if on else 'no'}", flush=True)
        self.autoSaveChanged.emit()

    autoSave = Property(bool, _auto_save, _set_auto_save, notify=autoSaveChanged)

    @Property(int, constant=True)
    def autoSaveDelay(self):
        """Milliseconds with no changes before saving by itself."""
        return int(float(os.environ.get("PAPIRO_GUARDAR_SOLO_S", "30")) * 1000)

    @Property(bool, constant=True)
    def signed(self):
        """Signed with a certificate: never saved by itself, as on the computer."""
        if self._signed is None:
            self._signed = is_signed(self.path)
        return self._signed

    @Slot()
    def save(self):
        """Guardar: the changes go into the PDF. Done apart, so that the
        screen never stops; the answer comes with ``savedDone``."""
        if self._saving:
            return
        self._saving = True
        self.savingChanged.emit()
        threading.Thread(target=self._save, daemon=True).start()

    def _save(self):
        started = time.perf_counter()
        with self.lock:  # nothing changes while it is written
            count = self._marks.unsaved_count
            try:
                save_in_place(self.document, self.path, None if self._kept_version else VERSIONS)
                self._kept_version = True
                error = ""
            except SaveError as failed:
                error = failed.kind
            except Exception as failed:  # PyMuPDF raises several kinds of errors
                error = str(failed) or "failed"
        if error:
            print(f"No se pudo guardar: {error}", flush=True)
        else:
            print(f"Guardado {Path(self.path).name} en {time.perf_counter() - started:.2f} s", flush=True)
        self._saveOver.emit(count, error)  # back in the screen's thread

    def _saved(self, count, error):
        if not error:
            self._marks.saved(count)
        self._saving = False
        self.savingChanged.emit()
        self.savedDone.emit(not error, error)

    @Slot(bool)
    def discard(self, leave=False):
        """No guardar: the changes are set aside (they can be brought back for
        some days, as on the computer) and the PDF opens again as it is.
        ``leave``: then the app goes to the background."""
        journal = self._marks.journal
        if journal is not None:
            journal.discard()
        print("No guardar: cambios apartados", flush=True)
        if self.opener:
            path = Path(self.path)
            QTimer.singleShot(0, lambda: self.opener.open(path))
        if leave:
            self.leave()

    # ---- The document's menu: earlier versions, changes set aside, a copy. ----
    def _versions(self):
        return Versions(VERSIONS).of(self.path)

    @Slot(result="QVariantList")
    def versions(self):
        """The earlier versions of this PDF, the newest first:
        [{"index", "when" (ms since 1970), "size" (bytes)}]."""
        found = sorted(self._versions(), key=lambda v: v.when, reverse=True)
        print(f"Versiones anteriores: {len(found)}", flush=True)
        return [{"index": i, "when": v.when * 1000, "size": v.size} for i, v in enumerate(found)]

    @Slot(int, result=bool)
    def restoreVersion(self, index):
        """The PDF goes back to that version. How it is now is kept as one more
        version, and changes not saved are set aside: nothing is lost."""
        found = sorted(self._versions(), key=lambda v: v.when, reverse=True)
        if not 0 <= index < len(found):
            return False
        journal = self._marks.journal
        if journal is not None and self._marks.changed:
            journal.discard()
        try:
            with self.lock:
                Versions(VERSIONS).restore(found[index], self.path)
        except (VersionError, OSError) as error:
            print(f"No se pudo volver a la versión: {error}", flush=True)
            return False
        print(f"Vuelta a la versión {index + 1} de {Path(self.path).name}", flush=True)
        if self.opener:
            path = Path(self.path)
            QTimer.singleShot(0, lambda: self.opener.open(path))
        return True

    def _set_aside(self):
        key = Path(self.path).absolute()
        return [p for p in Journal(JOURNAL).discarded() if Path(p.path).absolute() == key]

    @Slot(result="QVariantList")
    def setAside(self):
        """Changes set aside with "No guardar" (kept some days), the newest
        first: [{"index", "when" (ms), "count"}]."""
        found = self._set_aside()
        print(f"Cambios apartados: {len(found)}", flush=True)
        return [{"index": i, "when": p.when * 1000, "count": p.count} for i, p in enumerate(found)]

    @Slot(int, result=int)
    def bringBack(self, index):
        """Puts those changes back on the document; returns how many."""
        found = self._set_aside()
        if not 0 <= index < len(found):
            return 0
        brought = self._marks.bring_back(found[index].entries)
        Journal(JOURNAL).forget(found[index])
        print(f"Recuperados {brought} cambios apartados", flush=True)
        return brought

    @Slot(str, result=bool)
    def saveCopy(self, url):
        """Guardar una copia: the PDF as it is now (with what is not saved yet)
        wherever the person chose with Android's chooser (a content://
        address, which Qt writes), or in a folder of the computer. The open
        PDF does not change."""
        address = QUrl(url)
        try:
            with self.lock:
                temp = write_copy(self.document, DATA / "copia.pdf")
            data = temp.read_bytes()
            temp.unlink(missing_ok=True)
        except (SaveError, OSError) as error:
            print(f"No se pudo guardar la copia: {error}", flush=True)
            return False
        target = QFile(address.toLocalFile() if address.isLocalFile() else url)
        if not target.open(QIODevice.OpenModeFlag.WriteOnly | QIODevice.OpenModeFlag.Truncate):
            print(f"No se pudo guardar la copia en {url}", flush=True)
            return False
        written = target.write(data)
        target.close()
        if written != len(data):
            print(f"La copia quedó a medias en {url}", flush=True)
            return False
        print(f"Copia guardada: {QFileInfo(url).fileName() or url}", flush=True)
        return True

    @Slot(result=bool)
    def share(self):
        """Compartir: a copy of the PDF as it is now (with what is not saved
        yet) goes to the app the person picks in Android's list. The copy is
        made in files/compartir, which the Java side lends to that app
        (android/recetas/actividad); the open PDF does not change."""
        name = f"{self._name or 'documento'}.pdf"
        try:
            SHARED.mkdir(parents=True, exist_ok=True)
            for old in SHARED.iterdir():  # only the last one is kept
                old.unlink(missing_ok=True)
            with self.lock:
                temp = write_copy(self.document, SHARED / name)
            temp.replace(SHARED / name)
            partial = SHARE.with_name(SHARE.name + ".parcial")
            partial.write_text(name + "\n", encoding="utf-8")
            partial.replace(SHARE)  # whole or not at all: the Java side reads it at once
        except (SaveError, OSError) as error:
            print(f"No se pudo compartir: {error}", flush=True)
            return False
        print(f"Compartir: {name}", flush=True)
        return True

    @Slot()
    def leave(self):
        """Out of the app, as Back does when nothing is open: the Java side
        watches for this file (android/recetas/actividad)."""
        print("Salir de la app", flush=True)
        if os.environ.get("ANDROID_PRIVATE"):
            with contextlib.suppress(OSError):
                LEAVE.write_text("1", encoding="utf-8")

    @Property(int, constant=True)
    def key(self):
        """Part of every page image's address. Qt keeps images by address for
        the whole app: without it, another PDF showed the first one's pages."""
        return self._key

    @Property(str, notify=changed)
    def name(self):
        return self._name

    @Property(int, notify=changed)
    def pageCount(self):
        return self.document.page_count

    @Property(int, constant=True)
    def startPage(self):
        """Where this document was left (from 0)."""
        page = int(self.settings.value(self._page_key(), 0) or 0)
        return page if 0 <= page < self.document.page_count else 0

    def _page_key(self):
        return "paginas/" + self.path.replace("/", "|")

    @Slot(int)
    def savePage(self, page):
        self.settings.setValue(self._page_key(), page)

    @Slot(int, float, float, float)
    def savePlace(self, page, from_top, zoom, from_left):
        """Where the reader was, exactly: the page, how far down it and across
        it (0 to 1) and the zoom, so the document opens there again."""
        self.savePage(page)
        self.settings.setValue("sitio/" + self.path.replace("/", "|"),
                               f"{page};{from_top:.4f};{zoom:.3f};{from_left:.4f}")

    @Property("QVariantList", constant=True)
    def startPlace(self):
        """[page, from top, zoom, from left], or [] if nothing was kept."""
        saved = str(self.settings.value("sitio/" + self.path.replace("/", "|"), "") or "")
        try:
            page, from_top, zoom, from_left = saved.split(";")
            page, from_top, zoom, from_left = int(page), float(from_top), float(zoom), float(from_left)
        except ValueError:
            return []
        if page != self.startPage:  # older than the page kept (another version of the app)
            return []
        return [page, min(max(from_top, 0.0), 1.0), min(max(zoom, 1.0), 6.0), min(max(from_left, 0.0), 1.0)]

    @Slot(str)
    def openUrl(self, url):
        """Opens the PDF chosen with "Abrir". On the phone it comes as a
        content:// address, which Qt reads; a copy is kept, like the PDF sent
        from other apps."""
        address = QUrl(url)
        if address.isLocalFile():
            path = Path(address.toLocalFile())
        else:
            source = QFile(url)
            if not source.open(QIODevice.OpenModeFlag.ReadOnly):
                print(f"No se puede abrir {url}", flush=True)
                return
            data = bytes(source.readAll().data())
            source.close()
            # Qt asks Android for the file's name (a content:// address may say
            # only a number).
            shown = QFileInfo(url).fileName()
            arrived = DOCUMENTS / ARRIVING / document_name(shown if shown and "/" not in shown else url)
            arrived.parent.mkdir(parents=True, exist_ok=True)
            arrived.write_bytes(data)
            # Its own copy, never one with things saved in it (documentos.py).
            path = place_received(arrived, DOCUMENTS)
        print(f"Abrir: {path.name}", flush=True)
        if self.opener:
            # After this call returns: the screen that called it goes away.
            QTimer.singleShot(0, lambda: self.opener.open(path))

    @Property(str, notify=toneChanged)
    def tone(self):
        return self._tone

    @Slot(str)
    def setTone(self, tone):
        if tone in TONES and tone != self._tone:
            self._tone = tone
            self.settings.setValue("papel", tone)
            self.toneChanged.emit()
            print(f"Aspecto: {tone}", flush=True)

    @Slot(result="QVariantList")
    def ratios(self):
        """Height divided by width of every page, to size them before they are
        drawn. Asked once at the start: the screen never waits for Python."""
        return [page.rect.height / page.rect.width for page in self.document]

    @Slot(result="QVariantList")
    def widths(self):
        """Width of every page in points (a stroke's thickness on the screen)."""
        return [page.rect.width for page in self.document]

    @Slot(result="QVariantList")
    def outline(self):
        """The document's sections: [{"level", "title", "page"}], page from 0."""
        entries = [{"level": e.level, "title": e.title, "page": e.page}
                   for e in read_outline(self.document) if e.page >= 0]
        print(f"Índice: {len(entries)} apartados", flush=True)
        return entries

    @Slot(str, result=int)
    def search(self, query):
        """Starts looking for ``query`` (without accents or capitals, as on the
        computer) and returns the search's number. Results come in
        ``searchFound``; an empty query just stops the search in progress."""
        self._search += 1
        number = self._search
        if query.strip():
            threading.Thread(target=self._run_search, args=(number, query), daemon=True).start()
        return number

    def _run_search(self, number, query):
        started = time.perf_counter()
        # Its own copy of the document: the screen keeps drawing with the other.
        document = pymupdf.open(self.path)
        total = 0
        for page_number, hits in search_document(document, query):
            if number != self._search:
                return  # a newer search took over
            if not hits:
                continue
            total += len(hits)
            self.searchFound.emit(number, page_number, [self._hit(document, h) for h in hits])
        document.close()
        print(f"Buscar «{query}»: {total} resultados en {time.perf_counter() - started:.2f} s", flush=True)
        self.searchFinished.emit(number, total)

    @staticmethod
    def _hit(document, hit):
        def fractions(page_number, rects):
            r = document[page_number].rect
            return [[(x0 - r.x0) / r.width, (y0 - r.y0) / r.height,
                     (x1 - r.x0) / r.width, (y1 - r.y0) / r.height] for x0, y0, x1, y1 in rects]
        following = hit.page + 1 if hit.next_rects and hit.page + 1 < document.page_count else -1
        return {"page": hit.page, "rects": fractions(hit.page, hit.rects),
                "nextRects": fractions(following, hit.next_rects) if following >= 0 else [],
                "before": hit.before, "match": hit.match, "after": hit.after}

    @Slot(str)
    def log(self, message):
        """For the emulator test: what the screen did, in the app's log."""
        print(message, flush=True)

    @Slot()
    def firstPageShown(self):
        if getattr(self, "_shown", False):
            return  # the page drawn again (another paper): not the start
        self._shown = True
        started = STARTED if Reader.first else self.created  # since the app or since this PDF
        Reader.first = False
        print(f"Primera página en {time.perf_counter() - started:.2f} s", flush=True)


def document_name(url):
    """A file name for a PDF given as a content:// address."""
    name = unquote(unquote(url)).rstrip("/").split("/")[-1].split(":")[-1].strip()
    name = "".join("_" if c in '\\/:*?"<>|' else c for c in name) or "documento"
    return name if name.lower().endswith(".pdf") else name + ".pdf"


class Opener(QObject):
    """Shows one PDF at a time; opening another replaces the screen."""

    def __init__(self):
        super().__init__()
        self.engine = None
        self.inbox = QTimer(self, interval=700)
        self.inbox.timeout.connect(self.check_inbox)
        self.inbox.start()

    def first(self):
        """At start: a PDF sent from another app, else the last one read,
        else the sample."""
        if self.check_inbox():
            return True
        last = settings().value("ultimo", "")
        if last and Path(last).exists() and self.open(Path(last)):
            return True
        return self.open(sample())

    def check_inbox(self):
        if not INBOX.exists():
            return False
        try:
            path = Path(INBOX.read_text(encoding="utf-8").splitlines()[0])
        except (OSError, IndexError):
            return False
        finally:
            INBOX.unlink(missing_ok=True)
        try:
            path = place_received(path, DOCUMENTS)
        except OSError as error:
            print(f"No se puede guardar lo recibido: {error}", flush=True)
            return False
        print(f"Recibido de otra app: {path.name}", flush=True)
        return self.open(path)

    def open(self, path):
        old = self.engine
        try:
            engine = load(path, self)
        except Exception as error:  # a damaged or locked PDF: keep what was open
            print(f"No se puede abrir {Path(path).name}: {error}", flush=True)
            return False
        if not engine.rootObjects():
            return False
        self.engine = engine
        last = settings()
        last.setValue("ultimo", str(path))
        last.sync()  # now: Android may close the app by force at any moment
        print(f"Abierto: {Path(path).name}", flush=True)
        if old is not None:
            for window in old.rootObjects():
                window.close()
            old.deleteLater()
        return True


def sample():
    """The sample: next to this file in the app, in pruebas/ when developing."""
    return next(p for p in (HERE / "boe.pdf", HERE.parent / "pruebas" / "boe.pdf") if p.exists())


class BackKey(QObject):
    """Android's back button (or gesture) while the screen has something to close.

    It arrives as the Back key, press and release. Qt sends the app to the
    background when neither is taken, and the item that should take them is not
    always the focused one (hiding the keyboard with Back can leave no focus at
    all). So both are taken here, before anything else sees them, whenever the
    screen says ``backCloses``; the release then calls ``goBack()``.
    """

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.taken = False

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease) or event.key() != Qt.Key.Key_Back:
            return False
        if kind == QEvent.Type.KeyPress:
            self.taken = bool(self.window.property("backCloses"))
        elif self.taken:
            self.taken = False
            QMetaObject.invokeMethod(self.window, "goBack")
        else:
            return False
        event.accept()
        return True


def load(path, opener=None):
    """Opens the PDF and the reading screen; returns the QML engine."""
    # Material, Android's own look, also when testing on the computer.
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Material")
    document = pymupdf.open(path)
    engine = QQmlApplicationEngine()
    lock = threading.RLock()
    engine.addImageProvider("pdf", PageImages(document, lock))
    reader = Reader(document, path, opener, lock)
    engine.setInitialProperties({"reader": reader})
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    engine.reader = reader  # keeps it alive as long as the screen
    for window in engine.rootObjects():
        engine.back = BackKey(window)
        window.installEventFilter(engine.back)
    return engine


def main(argv):
    app = QGuiApplication(argv)
    opener = Opener()
    if not (opener.open(Path(argv[1])) if len(argv) > 1 else opener.first()):
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
