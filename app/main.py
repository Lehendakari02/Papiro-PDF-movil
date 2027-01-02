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

import time

BEGAN = time.perf_counter()  # before the imports: they count too

import contextlib  # noqa: E402
import errno
import os
import shutil
import sys
import threading
from pathlib import Path
from urllib.parse import unquote

import pymupdf
from PySide6.QtCore import (QEvent, QFile, QFileInfo, QIODevice, QMetaObject, QObject, QPointF, Property, QSettings,
                            QTimer, Signal, Slot, QUrl, Qt)
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import other_formats
from app.core.combine import free_name
from app.core.doc_links import NAME_KEY, _annots, _shown_rect, _string
from app.core.journal import Journal
from app.core.outline import read_outline
from app.core.save_checks import is_signed
from app.core.saving import SaveError, write_copy, written_again_from
from app.core.versions import VersionError, Versions
from app.core.places import PlaceSearch, parse_wanted
from app.core.annotation_list import document_entries
from app.core.summary import summary_of, write_pdf
from app.core.search import SearchOptions, read_page_text, search_document
import fallos
import idioma
import otros
from app.core import i18n
from anotar import Annotations
from rellenar import Forms
from version import VERSION
from documentos import ARRIVING, already_here, fingerprint, fitting, forget_document, kept_documents, place_received, save_in_place



class WholeLines:
    """What is printed, a whole line at a time: on Android, what two threads said at once was lost."""

    def __init__(self, out):
        self._out, self._lock, self._mine = out, threading.Lock(), threading.local()

    def write(self, text):
        said = getattr(self._mine, "said", "") + text
        whole, line_end, self._mine.said = said.rpartition("\n")
        if line_end:
            with self._lock:
                self._out.write(whole + line_end)
        return len(text)

    def flush(self):
        with self._lock:
            self._out.flush()

    def __getattr__(self, name):
        return getattr(self._out, name)


if os.environ.get("ANDROID_PRIVATE"):
    sys.stdout = WholeLines(sys.stdout)

HERE = Path(__file__).resolve().parent
STARTED = time.perf_counter()  # the imports done
# The app's own folder: on the phone, its private files (ANDROID_PRIVATE).
DATA = Path(os.environ.get("PAPIRO_DATOS") or os.environ.get("ANDROID_PRIVATE")
            or Path.home() / ".papiro-movil")
SEVERAL = DATA / "papiro-varios.txt"  # the same, of several sent at once
BRINGING = DATA / "papiro-trae.txt"   # the Java side is copying this one now
NOT_BROUGHT = DATA / "papiro-fallo.txt"  # it could not: why, and its name
INBOX = DATA / "papiro-abrir.txt"   # written by the Java side: path of a PDF received
TONE = DATA / "papiro-tono.txt"     # written here: light or dark paper (android/recetas/actividad)
ALIVE = DATA / "papiro-vivo.txt"    # written here, see still_here
LEAVE = DATA / "papiro-salir.txt"   # written here: the Java side sends the app to the background
DOCUMENTS = DATA / "documentos"     # copies of the PDF received or chosen
JOURNAL = DATA / "diario"           # every change, the moment it is made (app.core.journal)
VERSIONS = DATA / "versiones"       # each file as it was before saving (app.core.versions)
SHARED = DATA / "compartir"         # the copy being shared; the Java side lends it to the other app
MY_DATA = DATA / "mis-datos.json"   # what forms ask for, only here
SIGNATURE = DATA / "firma"          # the signature drawn once, only here
PHOTO = DATA / "papiro-foto.txt"       # written here: the Java side turns foto.entrada into foto.salida, a JPEG
SHARE = DATA / "papiro-compartir.txt"  # written here: the Java side opens Android's "Compartir"


MOST_KEPT = 48_000_000  # bytes of scans the engine may keep unpacked; by itself, up to 256 MB and no page opens sooner
LINK_REACH = 6.0  # how far from a link a finger still touches it, in points


SEARCH_PAUSE = 0.25  # seconds between one lot of results and the next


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


LINK_COLOR = QColor.fromRgbF(0.12, 0.35, 0.86)


def own_link_lines(doc, page):
    """The words of a page with a link put with Papiro: [(x0, y0, x1, y1)]."""
    return [rect for xref in _annots(doc, page)[2]
            if _string(doc, xref, NAME_KEY) and doc.xref_get_key(xref, "BS/S")[1] == "/U"
            and (rect := _shown_rect(doc, page, xref)) is not None]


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
        self.clean = False  # «Ocultar anotaciones»
        self._scans, self._kept = {}, 0

    def requestImage(self, image_id, size, requested_size):
        started = time.perf_counter()
        # "/<revision>/<document>" at the end: only so a page changed, or another
        # PDF's, is not taken from Qt's cache.
        kind, tone, number, width, *piece = image_id.split("/")
        with self.lock:
            if int(number) >= self.document.page_count:  # it was taken away meanwhile
                return QImage()
            image = self._draw(started, kind, tone, number, width, piece, size)
            self._let_go(int(number))
            return image

    def _let_go(self, number):
        """A scanned page takes some 25 MB once unpacked, and the engine keeps
        the last ones: too much for a modest phone."""
        page = self.document[number]
        heavy = self._scans.get(page.xref)
        if heavy is None:
            with contextlib.suppress(Exception):  # a damaged page weighs nothing
                heavy = sum(one[2] * one[3] * 3 for one in page.get_images())
            self._scans[page.xref] = heavy = heavy or 0
        self._kept += heavy
        if self._kept > MOST_KEPT:
            self._kept = 0
            pymupdf.TOOLS.store_shrink(100)

    def pixmap(self, page, matrix, clip=None):
        # (Without the orange «SIGN» flags the engine puts over the places to sign.)
        plain = contextlib.nullcontext()
        if self.document.is_form_pdf:
            from app.core.forms import without_sign_flags
            plain = without_sign_flags(self.document, page)
        with plain:
            if self.clean:
                from app.core.render_service import _clean_pixmap
                return _clean_pixmap(page, matrix, clip)
            return page.get_pixmap(matrix=matrix, clip=clip, alpha=False)

    def _draw(self, started, kind, tone, number, width, piece, size):
        page = self.document[int(number)]
        zoom = max(int(width), 1) / page.rect.width
        clip = None
        if kind == "tile":
            x0, y0, x1, y1 = (float(part) for part in piece[:4])
            r = page.rect
            clip = pymupdf.Rect(r.x0 + x0 * r.width, r.y0 + y0 * r.height,
                                r.x0 + x1 * r.width, r.y0 + y1 * r.height)
        pixmap = self.pixmap(page, pymupdf.Matrix(zoom, zoom), clip)
        image = QImage(pixmap.samples_mv, pixmap.width, pixmap.height,
                       pixmap.stride, QImage.Format.Format_RGB888).copy()
        if not self.clean:
            with contextlib.suppress(Exception):  # links that are broken: the page is seen all the same
                self._link_lines(int(number), page, image, zoom, clip)
        image = tinted(image, tone)
        size.setWidth(image.width())
        size.setHeight(image.height())
        if kind == "tile":
            print(f"Trozo de la página {int(number) + 1}: {image.width()}x{image.height()} "
                  f"en {time.perf_counter() - started:.2f} s", flush=True)
        else:
            print(f"Dibujada la página {int(number) + 1}: {image.width()} de ancho en {time.perf_counter() - started:.2f} s", flush=True)
        return image


    def _link_lines(self, number, page, image, zoom, clip):
        """The blue line under the links put with Papiro, as on the computer
        (other readers draw it themselves; the engine does not)."""
        rects = own_link_lines(self.document, page)
        if not rects:
            return
        left, top = (clip.x0, clip.y0) if clip is not None else (page.rect.x0, page.rect.y0)
        painter = QPainter(image)
        painter.setPen(QPen(LINK_COLOR, max(1.0, 1.2 * zoom)))
        for x0, _y0, x1, y1 in rects:
            y = (y1 - top) * zoom
            painter.drawLine(QPointF((x0 - left) * zoom, y), QPointF((x1 - left) * zoom, y))
        painter.end()


class Reader(QObject):
    """What the QML side needs to know about the open document."""

    _news = None  # see news

    changed = Signal()
    toneChanged = Signal()
    languageChanged = Signal()
    engine = None  # the screen's
    # Search results arrive page by page, so the first ones show at once:
    # (search number, page, [{"page", "rects", "nextRects", "before", "match", "after"}]).
    searchFound = Signal(int, "QVariantList")
    searchFinished = Signal(int, int)  # search number, how many results
    placeFound = Signal(int, int, float)  # an article looked for: number, page, top
    savingChanged = Signal()
    # Saving finished: True and "" if it worked, else False and why.
    savedDone = Signal(bool, str)
    _saveOver = Signal(int, str)  # from the saving thread to the screen's
    autoSaveChanged = Signal()
    # A picture chosen is on its page: the page and its name ("" if it could not be read).
    imagePut = Signal(int, str)
    _imageRead = Signal(object, int, float, float, str, float, float)
    # Another PDF could not be opened: its name, and why (Opener.why).
    severalArrived = Signal("QVariantList")
    bringing = Signal(str)  # one sent from another app takes a while to come
    fault = Signal()  # something nobody thought of went wrong (app/fallos.py)
    turning = Signal(str)  # a Word, a photo… being made a PDF
    openFailed = Signal(str, str)
    # Another PDF asks for its password: its name, and whether one was tried.
    passwordNeeded = Signal(str, bool)
    _newsLoaded = Signal()
    newVersion = Signal(str)  # there is a new version of the app

    _one_photo = threading.Lock()
    first = True  # the first PDF shown since the app started
    opened = 0    # PDFs opened so far: each one's images have their own addresses

    def __init__(self, document, path, opener=None, lock=None, password=None):
        super().__init__()
        self._newsLoaded.connect(self._look_for_news)
        self.password = password  # kept while it is open, to search and save
        self.lock = lock or threading.RLock()
        self._marks = Annotations(document, self.lock, Journal(JOURNAL).of(path))
        self._forms = Forms(self._marks, SIGNATURE, MY_DATA)
        self._edits = None
        self._pieces = None
        self._things = None
        self._contents = None
        self._comments = None
        self._links = None
        self._page_work = None
        self._reading = None
        self._scan = None
        self._recognition = None
        self._covering = None
        self._sending = None
        self._tables = None
        self._designer = None
        finding = getattr(opener, "finding", None)
        self._start_search = finding[1] if finding and finding[0] == str(path) else ""
        if finding:
            opener.finding = None
        self._converting = None
        self._comparing = None
        self._everywhere = None
        self._cleaning = None
        self._facts = None
        self._translating = None
        self._many = None
        self._attached = None
        self._measuring = None
        self._printing = None
        self._certified = None
        self._saving = False
        self._signed = None
        self._kept_version = False  # a copy of the file as it was is kept once per session
        self._saveOver.connect(self._saved)
        self._imageRead.connect(self._put_image)
        self.created = self.created_screen = time.perf_counter()
        self.images = None  # the one that draws this document's pages
        self.path = str(path)
        self.opener = opener
        self._welcome = opener is not None and opener.welcome
        self._name = Path(path).stem
        self.settings = settings()
        tone = self.settings.value("papel", "claro")
        self._tone = tone if tone in TONES else "claro"
        self._search = 0  # number of the search in progress; a new one stops the old
        self._place = 0   # the same, looking for an article
        Reader.opened += 1
        self._key = Reader.opened

    @Property(QObject, constant=True)
    def marks(self):
        """Selecting, marking and drawing (app/anotar.py)."""
        return self._marks

    @Property(QObject, constant=True)
    def forms(self):
        """Filling in forms and signing (app/rellenar.py)."""
        return self._forms

    @Property(QObject, constant=True)
    def stamps(self):
        """The stamps of one's own (app/sellos.py)."""
        if self._forms.stamps is None:
            import sellos
            self._forms.stamps = sellos.Stamps(self.settings, DATA / "sellos", self._photo_by_android)
        return self._forms.stamps

    @Property(QObject, constant=True)
    def edits(self):
        """«Editar texto» (app/editar.py), read only when it is used: the app opens sooner."""
        if self._edits is None:
            import editar
            editar.lend_fonts(DATA / "letras")
            self._edits = editar.Edits(self._marks, self.settings)
        return self._edits

    @Property(QObject, constant=True)
    def pieces(self):
        """Shapes, and moving and changing what is on the page (app/piezas.py)."""
        if self._pieces is None:
            import piezas
            self._pieces = piezas.Pieces(self._marks)
        return self._pieces

    @Property(QObject, constant=True)
    def things(self):
        """«Imágenes y líneas»: what the page itself draws (app/objetos.py)."""
        if self._things is None:
            import objetos
            self._things = objetos.Things(self._marks)
        return self._things

    @Property(QObject, constant=True)
    def comments(self):
        """Comments on marks, and answers to notes (app/comentarios.py)."""
        if self._comments is None:
            import comentarios
            self._comments = comentarios.Comments(self._marks, self.pieces, self.settings)
        return self._comments

    @Property(QObject, constant=True)
    def links(self):
        """Putting and changing links (app/enlaces.py)."""
        if self._links is None:
            import enlaces
            self._links = enlaces.Links(self._marks)
        return self._links

    @Property(QObject, constant=True)
    def pageWork(self):
        """Turning, moving, putting and taking away pages (app/paginas.py)."""
        if self._page_work is None:
            import paginas
            self._page_work = paginas.PageWork(self, DOCUMENTS, DATA / "taller")
        return self._page_work

    @Property(QObject, constant=True)
    def reading(self):
        """Reading aloud, only the text, counting words and layers (app/leer.py)."""
        if self._reading is None:
            import leer
            self._reading = leer.Reading(self, DATA)
        return self._reading

    @Property(QObject, constant=True)
    def recognition(self):
        """Reading the letters of scanned pages (app/reconocer.py)."""
        if self._recognition is None:
            import reconocer
            self._recognition = reconocer.Recognition(self, DATA)
        return self._recognition

    @Property(QObject, constant=True)
    def tables(self):
        """The data of a form apart, and filling in with a table (app/tablas.py)."""
        if self._tables is None:
            import tablas
            self._tables = tablas.Tables(self, DATA / "tablas")
        return self._tables

    @Property(QObject, constant=True)
    def designer(self):
        """Putting the fields of a form (app/disenar.py)."""
        if self._designer is None:
            import disenar
            self._designer = disenar.Designer(self)
        return self._designer

    @Property(QObject, constant=True)
    def converting(self):
        """The PDF as a Word document, slides, pictures… (app/convertir.py)."""
        if self._converting is None:
            import convertir
            self._converting = convertir.Converting(self, DATA / "convertir")
        return self._converting

    @Property(QObject, constant=True)
    def cleaning(self):
        """A copy without what was put on the pages (app/limpia.py)."""
        if self._cleaning is None:
            import limpia
            self._cleaning = limpia.Cleaning(self, DATA / "limpia")
        return self._cleaning

    @Property(QObject, constant=True)
    def facts(self):
        """What the PDF says of itself, and a zone as a picture (app/ficha.py)."""
        if self._facts is None:
            import ficha
            self._facts = ficha.Facts(self)
        return self._facts

    @Slot(bool)
    def hideMarks(self, hidden):
        """«Ocultar anotaciones»: the pages are drawn without them; they stay in the PDF."""
        self.images.clean = self._marks.hidden = hidden
        print(f"Anotaciones: {'ocultas' if hidden else 'a la vista'}", flush=True)

    @Property(QObject, constant=True)
    def everywhere(self):
        """Looking in all the documents of the app (app/todos.py)."""
        if self._everywhere is None:
            import todos
            self._everywhere = todos.Everywhere(self)
        return self._everywhere

    @Property(QObject, constant=True)
    def comparing(self):
        """What changed from another version (app/comparar.py)."""
        if self._comparing is None:
            import comparar
            self._comparing = comparar.Comparing(self, DATA / "comparar")
        return self._comparing

    @Property(QObject, constant=True)
    def many(self):
        """The same done to many files (app/varios.py)."""
        if self._many is None:
            import varios
            self._many = varios.Many(self, DATA / "varios", DOCUMENTS)
        return self._many

    @Property(QObject, constant=True)
    def translating(self):
        """The page in another language (app/traducir.py)."""
        if self._translating is None:
            import traducir
            self._translating = traducir.Translating(self, DATA / "traduccion")
        return self._translating

    @Property(QObject, constant=True)
    def attached(self):
        """The files the PDF carries inside (app/adjuntos.py)."""
        if self._attached is None:
            import adjuntos
            self._attached = adjuntos.Attached(self)
        return self._attached

    @Property(QObject, constant=True)
    def measuring(self):
        """Measuring on a plan, at its scale (app/medir.py)."""
        if self._measuring is None:
            import medir
            self._measuring = medir.Measuring(self)
        return self._measuring

    @Property(QObject, constant=True)
    def printing(self):
        """The pages on their way to Android's printing screen (app/imprimir.py)."""
        if self._printing is None:
            import imprimir
            self._printing = imprimir.Printing(self, DATA / "imprimir", DATA / "papiro-imprimir.txt")
        return self._printing

    @Property(QObject, constant=True)
    def certified(self):
        """Signing with a certificate, and checking signatures (app/certificado.py)."""
        if self._certified is None:
            import certificado
            self._certified = certificado.Certified(self, DATA, DOCUMENTS)
        return self._certified

    @Property(QObject, constant=True)
    def news(self):
        """A new version of the app (app/novedad.py). One for every PDF opened."""
        if Reader._news is None:
            import novedad
            Reader._news = novedad.News(settings(), DATA)
            Reader._news.clean()
        return Reader._news

    def _look_for_news(self):
        self.news.found.connect(self.newVersion)
        self.news.look(False)

    @Slot()
    def lookForNews(self):
        """Its pieces (secure connections) take a while to load on a slow phone: apart."""
        def load():
            import novedad  # noqa: F401
            self._newsLoaded.emit()
        threading.Thread(target=load, daemon=True).start()

    @Property(QObject, constant=True)
    def sending(self):
        """A copy ready to go to somebody (app/enviar.py)."""
        if self._sending is None:
            import enviar
            self._sending = enviar.Sending(self, DATA / "enviar")
        return self._sending

    @Property(QObject, constant=True)
    def covering(self):
        """Taking data out of the pages (app/tapar.py)."""
        if self._covering is None:
            import tapar
            self._covering = tapar.Covering(self)
        return self._covering

    @Property(QObject, constant=True)
    def scan(self):
        """Photos of paper turned into a PDF (app/escanear.py)."""
        if self._scan is None:
            import escanear
            self._scan = escanear.Scan(self, DATA, DOCUMENTS)
        return self._scan

    @Property(bool, constant=True)
    def scanHalfway(self):
        """Android closed the app in the middle of a scan (the camera was open, say)."""
        kept = (DATA / "escaneando" / "lista.json", DATA / "camara")
        return any(place.exists() for place in kept) and self.scan.halfway

    @Slot(str, int, float, float, str, float, float)
    def putImage(self, url, page, fx, fy, what, wide, high):
        """A picture of the phone, centred on a place of a page and no bigger
        than ``wide`` and ``high`` (parts of the page). Read apart (a
        photo takes a while); the answer comes with ``imagePut``."""
        threading.Thread(target=self._read_image, args=(url, page, fx, fy, what, wide, high), daemon=True).start()

    @Slot(str)
    def swapImage(self, url):
        """A picture of the phone in the place of the one held (``things``)."""
        threading.Thread(target=self._read_image, args=(url, -1, 0.0, 0.0, "", 0.0, 0.0), daemon=True).start()

    def _read_image(self, url, page, *how):
        import imagenes
        started, picture = time.perf_counter(), None
        try:
            data = imagenes.bytes_of(url)
            if data:
                picture = imagenes.ready(data) or self._photo_by_android(data)
        except Exception as error:  # said on the screen
            print(f"No se puede leer la imagen: {error!r}", flush=True)
        print(f"Imagen leída: {len(picture or b'') // 1024} KB en {time.perf_counter() - started:.2f} s", flush=True)
        self._imageRead.emit(picture, page, *how)

    @staticmethod
    def _photo_by_android(data):
        """A photo that Qt cannot read (HEIC): Android turns it into a JPEG."""
        if "ANDROID_PRIVATE" not in os.environ:
            return None
        with Reader._one_photo:  # one at a time: they share the file
            return Reader._through_android(data)

    @staticmethod
    def _through_android(data):
        given, made = DATA / "foto.entrada", DATA / "foto.salida"
        try:
            made.unlink(missing_ok=True)
            given.write_bytes(data)
            PHOTO.write_text("foto", encoding="utf-8")
            until = time.monotonic() + 20
            while not made.exists() and time.monotonic() < until:
                time.sleep(0.05)
            return made.read_bytes() or None if made.exists() else None
        finally:
            given.unlink(missing_ok=True)
            made.unlink(missing_ok=True)

    def _put_image(self, picture, page, *how):
        if page < 0:  # in the place of another
            done = bool(picture) and self.things.swap(picture)
            self.imagePut.emit(page, "cambiada" if done else "")
            return
        name = self.pieces.putImage(page, picture, *how) if picture else ""
        self.imagePut.emit(page, name)

    @Slot()
    def copyReport(self):
        """«Copiar informe de error»: to the clipboard, and nowhere else."""
        faults = self.opener.faults if self.opener else None
        QGuiApplication.clipboard().setText((faults or fallos.Faults(DATA)).report())
        print("Informe de error copiado", flush=True)

    @Property(int, constant=True)
    def lostChanges(self):
        """How many could not be put back: they are among the ones set aside."""
        return self._marks.lost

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
    def hasLayers(self):
        """A plan or a map with layers (looked at without loading app/leer.py)."""
        with self.lock:
            return bool(self.document.is_pdf and self.document.get_ocgs())

    @Property(bool, constant=True)
    def signed(self):
        """Signed with a certificate: never saved by itself, as on the computer."""
        if self._signed is None:
            self._signed = is_signed(self.path, self.password)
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

    @property
    def document(self):
        return self._marks.document

    def _go_on(self):
        """After writing the document, well or not, with the lock held. A
        signed PDF is written adding the changes at the end, and the engine
        then takes them as saved: the next save, done from the same open
        document, would leave them out (``app.core.saving.ADDED``). So it is
        opened again from what was written, as the computer does."""
        data = written_again_from(self.document)
        if data is None:
            return
        old, new = self.document, pymupdf.open(stream=data, filetype="pdf")
        if new.needs_pass:
            new.authenticate(self.password or "")
        if self._reading is not None:  # what layers are seen is not in the file
            self._reading.same_layers(old, new)
        self._marks.document = new
        if self.images is not None:
            self.images.document = new
        old.close()

    def _save(self):
        started = time.perf_counter()
        with self.lock:  # nothing changes while it is written
            count = self._marks.unsaved_count
            try:
                save_in_place(self.document, self.path, None if self._kept_version else VERSIONS,
                              self.password)
                self._kept_version = True
                error = ""
            except SaveError as failed:
                error = failed.kind
            except Exception as failed:  # PyMuPDF raises several kinds of errors
                error = str(failed) or "failed"
            finally:
                try:
                    self._go_on()
                except Exception as failed:  # (written as it was told: it opens from there the next time)
                    print(f"No se pudo seguir con lo guardado: {failed!r}", flush=True)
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
        if brought or not found[index].entries:  # none could go back: they stay aside
            Journal(JOURNAL).forget(found[index])
        print(f"Recuperados {brought} cambios apartados", flush=True)
        return brought

    @Slot(str, result=bool)
    def saveCopy(self, url):
        """Guardar una copia: the PDF as it is now (with what is not saved yet)
        wherever the person chose with Android's chooser (a content://
        address, which Qt writes), or in a folder of the computer. The open
        PDF does not change."""
        try:
            with self.lock:
                try:
                    temp = write_copy(self.document, DATA / "copia.pdf", self.password)
                finally:
                    self._go_on()
            data = temp.read_bytes()
            temp.unlink(missing_ok=True)
        except (SaveError, OSError) as error:
            print(f"No se pudo guardar la copia: {error}", flush=True)
            return False
        return self._write_out(url, data)

    @staticmethod
    def _write_out(url, data):
        """A PDF where the person chose with Android's chooser."""
        address = QUrl(url)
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
        return self._lend(f"{self._name or 'documento'}.pdf",
                          lambda target: write_copy(self.document, target, self.password))

    @Slot(str, "QVariantMap", result=bool)
    def shareSummary(self, name, labels):
        """Compartir el resumen: everything highlighted and written, page by
        page, in a PDF of its own (``app.core.summary``, as on the computer).
        ``name`` and ``labels`` (its words) come translated from the screen."""
        def make(target):
            entries = document_entries(self.document, None)  # every word
            write_pdf(summary_of(self._name, entries, labels=dict(labels)), target)
            return target
        return self._lend(document_name(name), make)

    def lendMany(self, paths):
        """Files already made, all at once (several PDF, a Word…)."""
        try:
            SHARED.mkdir(parents=True, exist_ok=True)
            for old in SHARED.iterdir():
                old.unlink(missing_ok=True)
            names = []
            for path in paths:
                target = free_name(SHARED / path.name)
                shutil.copyfile(path, target)
                names.append(target.name)
            partial = SHARE.with_name(SHARE.name + ".parcial")
            partial.write_text("\n".join(names) + "\n", encoding="utf-8")
            partial.replace(SHARE)
        except OSError as error:
            print(f"No se pudo compartir: {error}", flush=True)
            return False
        print(f"Compartir: {len(names)} archivos", flush=True)
        return True

    def _lend(self, name, make):
        """Leaves a PDF where the Java side lends it to the app picked."""
        try:
            SHARED.mkdir(parents=True, exist_ok=True)
            for old in SHARED.iterdir():  # only the last one is kept
                old.unlink(missing_ok=True)
            with self.lock:
                try:
                    temp = Path(make(SHARED / name))
                finally:
                    self._go_on()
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
        to_the_background()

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

    # ---- Tus documentos: the PDF kept in the app. ----
    @Slot(result="QVariantList")
    def documents(self):
        """The PDF in the app, the last one read first: [{"path", "name",
        "when" (ms; 0: never), "page" (from 1), "pages" (0: not known), "size", "now"}]."""
        found = []
        for path in kept_documents(DOCUMENTS):
            key = str(path).replace("/", "|")
            facts = path.stat()
            when = float(self.settings.value("leido/" + key, 0) or 0)
            found.append({"path": str(path), "name": path.stem, "size": facts.st_size,
                          "when": (when or facts.st_mtime) * 1000,
                          "page": int(self.settings.value("paginas/" + key, 0) or 0) + 1,
                          "pages": int(self.settings.value("hojas/" + key, 0) or 0),
                          "now": str(path) == self.path})
        found.sort(key=lambda d: d["when"], reverse=True)
        print(f"Tus documentos: {len(found)}", flush=True)
        return found

    @Slot(str)
    def openKept(self, path):
        if self.opener and path != self.path:
            QTimer.singleShot(0, lambda: self.opener.open(Path(path)))

    @Slot(str, int, str)
    def openFound(self, path, page, query):
        """One of the documents where ``query`` was found, at that page and
        with the same search in it."""
        key = path.replace("/", "|")
        self.settings.setValue("paginas/" + key, page)
        self.settings.remove("sitio/" + key)
        if self.opener:
            self.opener.finding = (path, query)
        self.openKept(path)

    @Property(str, constant=True)
    def startSearch(self):
        """What was being looked for when this PDF was opened, or nothing."""
        return self._start_search

    @Slot(str, result=bool)
    def forget(self, path):
        """Takes a PDF out of the app (never the one being read)."""
        if path == self.path or not forget_document(path, DOCUMENTS, VERSIONS, JOURNAL):
            return False
        for kind in ("paginas/", "sitio/", "leido/", "hojas/"):
            self.settings.remove(kind + path.replace("/", "|"))
        print(f"Quitado: {Path(path).name}", flush=True)
        return True

    @Slot(str)
    def openUrl(self, url):
        """Opens the PDF chosen with "Abrir". On the phone it comes as a
        content:// address, which Qt reads; a copy is kept, like the PDF sent
        from other apps."""
        address = QUrl(url)
        if address.isLocalFile():
            path = Path(address.toLocalFile())
            arrived = DOCUMENTS / ARRIVING / path.name
            if otros.kind_of(path) != other_formats.PDF:
                arrived.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, arrived)
                path = arrived
        else:
            source = QFile(url)
            if not source.open(QIODevice.OpenModeFlag.ReadOnly):
                print(f"No se puede abrir {url}", flush=True)
                self.openFailed.emit(document_name(url), "missing")
                return
            # Qt asks Android for the file's name (a content:// address may say
            # only a number).
            shown = QFileInfo(url).fileName()
            name = shown if shown and "/" not in shown else url
            path = DOCUMENTS / ARRIVING / document_name(name)
            if not unquote(name).lower().endswith(".pdf") and Path(path.stem).suffix:
                path = path.with_name(path.stem)  # its own ending: «Carta.docx»
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("wb") as copy:  # in pieces: a big one does not fit twice in a modest phone
                    while piece := source.read(1 << 20).data():
                        copy.write(piece)
            except OSError as error:  # no room left on the phone
                print(f"No se puede guardar lo elegido: {error}", flush=True)
                path.unlink(missing_ok=True)
                self.openFailed.emit(path.name, "space")
                return
            finally:
                source.close()
        print(f"Abrir: {path.name}", flush=True)
        if self.opener:
            # After this call returns: the screen that called it goes away.
            QTimer.singleShot(0, lambda: self.opener.receive(path))

    @Slot(str)
    def unlock(self, password):
        """The password written for the PDF that asked for it."""
        if self.opener:
            QTimer.singleShot(0, lambda: self.opener.unlock(password))

    @Slot(int, float, float, result="QVariant")
    def linkAt(self, page_number, fx, fy):
        """The link of the PDF under a finger, or None: {"page", "top"} (a place
        of this document, ``top`` as a fraction of the page) or {"url"}."""
        if not 0 <= page_number < self.document.page_count:
            return None
        with self.lock:
            page = self.document[page_number]
            r = page.rect
            x, y = r.x0 + fx * r.width, r.y0 + fy * r.height
            near = None
            for link in page.get_links():
                box = link["from"]
                # Links are a line of text high: a finger reaches around them.
                away = max(box.x0 - x, x - box.x1, box.y0 - y, y - box.y1, 0)
                if away <= LINK_REACH and (near is None or away < near[0]):
                    near = (away, link)
            if near is None:
                return None
            link = near[1]
            if link["kind"] == pymupdf.LINK_URI:
                url = str(link.get("uri") or "")
                # Only what a link should open: never a file or a command.
                return {"url": url} if url.lower().startswith(("http://", "https://", "mailto:", "tel:")) else None
            target = link.get("page", -1)
            if link["kind"] not in (pymupdf.LINK_GOTO, pymupdf.LINK_NAMED) or not isinstance(target, int) \
                    or not 0 <= target < self.document.page_count:
                return None
            return {"page": target, "top": self._link_top(target, link.get("to"))}

    def _link_top(self, target, point):
        """How far down its page a link leads (0 to 1). Links say it in the
        PDF's own coordinates, which go up from the bottom."""
        if point is None:
            return 0.0
        page = self.document[target]
        shown = pymupdf.Point(point) * page.transformation_matrix * page.rotation_matrix
        top = (shown.y - page.rect.y0) / page.rect.height
        return top if 0 <= top < 1 else 0.0

    @Slot(str, result=bool)
    def openLink(self, url):
        """Out to the browser (or the mail app), once the person says so."""
        print(f"Enlace: {url}", flush=True)
        return QDesktopServices.openUrl(QUrl(url))

    @Property(str, notify=toneChanged)
    def tone(self):
        return self._tone

    @Slot(str)
    def setTone(self, tone):
        if tone in TONES and tone != self._tone:
            self._tone = tone
            self.settings.setValue("papel", tone)
            dark_system_bars(tone)
            self.toneChanged.emit()
            print(f"Aspecto: {tone}", flush=True)

    @Property(bool, constant=True)
    def welcome(self):
        """Nothing read yet: the screen offers to open a PDF."""
        return self._welcome

    @Property(str, constant=True)
    def appVersion(self):
        return VERSION

    # ---- The language (app/idioma.py). ----
    @Property("QVariantList", constant=True)
    def languages(self):
        """[code, name] of each; the first one is the phone's own, without name."""
        return [[i18n.SYSTEM, ""], *([code, name] for code, name in i18n.LANGUAGES.items())]

    @Property(str, notify=languageChanged)
    def language(self):
        """What is chosen: a code, or "sistema"."""
        return str(self.settings.value(i18n.SETTING, i18n.SYSTEM))

    @Slot(str)
    def setLanguage(self, code):
        self.settings.setValue(i18n.SETTING, code)
        idioma.use(code)
        if self.engine is not None:
            self.engine.retranslate()  # every text on the screen, at once
        self.languageChanged.emit()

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
        """The document's own sections: [{"level", "title", "page"}], page from
        0 (the person's bookmarks are apart: ``marks.bookmarks``)."""
        entries = [{"level": e.level, "title": e.title, "page": e.page, "place": list(e.place), "can": []}
                   for e in read_outline(self.document) if e.page >= 0 and not e.group and not e.bookmark]
        print(f"Índice: {len(entries)} apartados", flush=True)
        return entries

    @Property(QObject, constant=True)
    def contents(self):
        """«Cambiar el índice» (app/apartados.py)."""
        if self._contents is None:
            import apartados
            self._contents = apartados.Contents(self._marks)
        return self._contents

    @Slot(str, bool, bool, result=int)
    def search(self, query, whole_word=False, exact=False):
        """Starts looking for ``query`` (without accents or capitals, as on the
        computer) and returns the search's number. Results come in
        ``searchFound``; an empty query just stops the search in progress.
        ``whole_word`` and ``exact`` (accents and capitals count), as on the computer."""
        self._search += 1
        number = self._search
        if query.strip():
            threading.Thread(target=self._run_search, args=(number, query, SearchOptions(whole_word, exact)),
                             daemon=True).start()
        return number

    def stop(self):
        """Another PDF takes over: a search still going stops."""
        self._search += 1
        self._place += 1
        if self._reading is not None:
            self._reading.close()
        if self._scan is not None:
            self._scan.close()
        if self._recognition is not None:
            self._recognition.close()
        if self._covering is not None:
            self._covering.close()
        if self._sending is not None:
            self._sending.close()
        if self._tables is not None:
            self._tables.close()
        if self._designer is not None:
            self._designer.close()
        if self._converting is not None:
            self._converting.close()
        if self._comparing is not None:
            self._comparing.close()
        if self._everywhere is not None:
            self._everywhere.close()
        if self._cleaning is not None:
            self._cleaning.close()
        if self._translating is not None:
            self._translating.close()
        if self._many is not None:
            self._many.close()
        if self._certified is not None:
            self._certified.close()

    def _run_search(self, number, query, options):
        started = time.perf_counter()
        total, waiting, sent = 0, [], 0.0
        sizes = {}  # of the pages, looked up once: a common word is on them thousands of times
        try:
            with self._own_copy() as document:
                for _page, hits in search_document(document, query, options):
                    if number != self._search:
                        return  # a newer search took over
                    total += len(hits)
                    waiting += [self._hit(document, h, sizes) for h in hits]
                    # A few times a second, not page by page: each time, the screen
                    # works out again everything that hangs from the results.
                    if waiting and time.perf_counter() - sent > SEARCH_PAUSE:
                        self.searchFound.emit(number, waiting)
                        waiting, sent = [], time.perf_counter()
        except Exception as error:  # what was found up to there; never looking for ever
            print(f"La búsqueda se ha parado: {error!r}", flush=True)
        if waiting:
            self.searchFound.emit(number, waiting)
        print(f"Buscar «{query}»: {total} resultados en {time.perf_counter() - started:.2f} s", flush=True)
        self.searchFinished.emit(number, total)

    @Slot(str, result=int)
    def goTo(self, text):
        """"art. 14", "capítulo II", "3.2": looks for it at the start of the
        lines, as on the computer. Returns 0 if that is not a place; else the
        answer comes in ``placeFound``: page (-1: not there), top (0 to 1)."""
        wanted = parse_wanted(text)
        if wanted is None:
            return 0
        self._place += 1
        threading.Thread(target=self._find_place, args=(self._place, wanted), daemon=True).start()
        return self._place

    def _find_place(self, number, wanted):
        found, top = None, 0.0
        try:
            with self._own_copy() as document:
                search = PlaceSearch(wanted, document.page_count)
                while not search.done:
                    if number != self._place:
                        return
                    page = search.next_page()
                    try:
                        text = read_page_text(document[page])
                    except Exception:  # a damaged page: the others are still looked at
                        text = None
                    search.take(text)
                found = search.answer
                if found is not None:
                    r = document[found.page].rect
                    top = (found.rect[1] - r.y0) / r.height
        except Exception as error:  # said as not there; never looking for ever
            print(f"No se pudo buscar el sitio: {error!r}", flush=True)
        print(f"Ir a «{wanted.word or wanted.kind} {wanted.number}»: "
              + (f"página {found.page + 1}" if found else "no está"), flush=True)
        self.placeFound.emit(number, found.page if found else -1, top)

    def _own_copy(self):
        """The document again, for a thread apart: the screen keeps drawing with
        the other. With the text changed and not saved, as it is now."""
        with self.lock:
            data = self.document.tobytes() if self._marks.text_changed else None
        document = pymupdf.open(stream=data, filetype="pdf") if data else pymupdf.open(self.path)
        if document.needs_pass:
            document.authenticate(self.password or "")
        return document

    @staticmethod
    def _hit(document, hit, sizes):
        def fractions(page_number, rects):
            r = sizes.get(page_number) or sizes.setdefault(page_number, document[page_number].rect)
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
        now = time.perf_counter()
        if started is STARTED:  # where the start goes, for android/probar_en_emulador.sh
            print(f"Pasos del arranque: {steps_told()}", flush=True)
            print(f"Arranque: antes de Python {before_python():.2f}, módulos {STARTED - BEGAN:.2f}, "
                  f"documento y pantalla {self.created_screen - STARTED:.2f}, "
                  f"primera página {now - self.created_screen:.2f}, "
                  f"total {before_python() + now - BEGAN:.2f} s", flush=True)
        print(f"Primera página en {now - started:.2f} s", flush=True)


STEPS = []  # (what, when) while the app starts, for "Pasos del arranque"


def step(what):
    if Reader.first:
        STEPS.append((what, time.perf_counter()))


def steps_told():
    last, told = STARTED, []
    for what, when in STEPS:
        told.append(f"{what} {when - last:.2f}")
        last = when
    return ", ".join(told)


def before_python():
    """Seconds between Android starting the app's process and this file."""
    try:
        born = int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK")
        return max(0.0, time.clock_gettime(time.CLOCK_BOOTTIME) - born - (time.perf_counter() - BEGAN))
    except (OSError, ValueError, IndexError, AttributeError):
        return 0.0


def document_name(url):
    """A file name for a PDF given as a content:// address."""
    name = unquote(unquote(url)).rstrip("/").split("/")[-1].split(":")[-1].strip()
    name = "".join("_" if c in '\\/:*?"<>|' else c for c in name) or "documento"
    return fitting(name if name.lower().endswith(".pdf") else name + ".pdf")


class Locked(Exception):
    """The PDF asks for a password (or the one given is not right)."""


class NotPdf(Exception):
    """The file is something else, whatever its name says."""


def dark_system_bars(tone):
    """Night paper: Android's own icons (clock, battery) turn light, or they
    would be dark on the dark bar."""
    QGuiApplication.styleHints().setColorScheme(
        Qt.ColorScheme.Dark if tone == "noche" else Qt.ColorScheme.Light)
    if os.environ.get("ANDROID_PRIVATE"):  # Android 10, where Qt cannot: the Java side
        TONE.write_text("oscuro" if tone == "noche" else "claro", encoding="utf-8")


class Opener(QObject):
    """Shows one PDF at a time; opening another replaces the screen."""

    _made = Signal(int, str, object, str)

    def __init__(self):
        super().__init__()
        self.engine = None
        self.welcome = False
        self.closing = []     # screens of PDF left, on their way out
        self.asking = None    # the PDF waiting for its password
        self.failed = None    # (name, why) of one that could not be opened with no screen yet
        self.passwords = {}   # path -> password, only while the app is open
        self.finding = None   # (path, words) to look for in the PDF about to open
        self.said_bringing = 0.0
        self.faults = None    # see app/fallos.py
        self.turning, self.turned = "", 0  # what is being made a PDF, and how many so far
        self.say_turning = QTimer(self, interval=4000)  # said again while it lasts
        self.say_turning.timeout.connect(self._say_turning)
        self._made.connect(self._open_made)
        self.inbox = QTimer(self, interval=700)
        self.inbox.timeout.connect(self.check_inbox)
        self.inbox.timeout.connect(self.check_several)
        self.inbox.timeout.connect(self.check_bringing)
        self.inbox.start()

    def first(self):
        """At start: a PDF sent from another app, else the last one read,
        else the sample. One that asks for its password does it over the
        sample: there must be a screen to ask on."""
        if self.check_inbox():
            return True
        if self.asking is not None:  # the one received
            return self._ask_over_sample()
        last = settings().value("ultimo", "")
        if last and Path(last).exists() and self.open(Path(last)):
            return True
        if self.asking is not None:
            return self._ask_over_sample()
        # The first time: a welcome, with the sample behind.
        self.welcome = True
        try:
            return self.open(sample(), remember=False)
        finally:
            self.welcome = False

    def _ask_over_sample(self):
        path = self.asking
        if not self.open(sample(), remember=False):
            return False
        self.asking = path
        QTimer.singleShot(500, lambda: self._ask(False))
        return True

    def _ask(self, tried):
        if self.asking is not None and self.engine is not None:
            print(f"Pide contraseña: {self.asking.name}", flush=True)
            self.engine.reader.passwordNeeded.emit(self.asking.stem, tried)

    def unlock(self, password):
        path = self.asking
        if path is None:
            return False
        return self.open(path, password)

    def check_several(self):
        """Several files sent at once from another app: «Varios a la vez»."""
        if self.engine is None or not SEVERAL.exists():
            return
        paths = SEVERAL.read_text(encoding="utf-8").splitlines()
        SEVERAL.unlink(missing_ok=True)
        print(f"Recibidos de otra app: {len(paths)}", flush=True)
        self.engine.reader.severalArrived.emit([QUrl.fromLocalFile(path).toString() for path in paths])

    def check_bringing(self):
        """One sent from another app that takes a while (Drive, a slow
        connection), or that could not be brought: said."""
        if self.engine is None:
            return
        if NOT_BROUGHT.exists():
            with contextlib.suppress(OSError, ValueError):
                why, name = NOT_BROUGHT.read_text(encoding="utf-8").split("\n", 1)
                print(f"No ha llegado de otra app: {why}", flush=True)
                self._tell(name.strip(), why)
            NOT_BROUGHT.unlink(missing_ok=True)
        with contextlib.suppress(OSError):  # (most of the time it is not there)
            if time.time() - BRINGING.stat().st_mtime > 1 and time.monotonic() - self.said_bringing > 4:
                self.said_bringing = time.monotonic()
                self.engine.reader.bringing.emit(BRINGING.read_text(encoding="utf-8").strip())

    def check_inbox(self):
        if not INBOX.exists():
            return False
        try:
            path = Path(INBOX.read_text(encoding="utf-8").splitlines()[0])
        except (OSError, IndexError):
            return False
        finally:
            INBOX.unlink(missing_ok=True)
        print(f"Recibido de otra app: {path.name}", flush=True)
        return self.receive(path)

    def receive(self, path):
        """Opens a file just copied into the app: its own copy, never one with
        things saved in it (documentos.py). What is not a PDF (Word, a photo…)
        is made one apart, and opens when it is ready."""
        try:
            kind = otros.kind_of(path)
            if kind == other_formats.PDF:
                if path.suffix.lower() != ".pdf":
                    path = path.rename(path.with_name(path.name + ".pdf"))
                known = already_here(path, DOCUMENTS) or path.parent.name != ARRIVING
                path = place_received(path, DOCUMENTS)
                opened = self.open(path)
                if not (opened or known) and self.asking is None:  # damaged: not among the documents
                    forget_document(path, DOCUMENTS, VERSIONS, JOURNAL)
                return opened
            if kind is None:
                self._tell(path.name, "other")
                path.unlink()
                return False
            known = already_here(path, DOCUMENTS)
            if known is not None:
                path.unlink()
                return self.open(known)
        except OSError as error:
            print(f"No se puede guardar lo recibido: {error}", flush=True)
            self._tell(path.name, "missing" if isinstance(error, FileNotFoundError) else "space")
            return False
        self.turning = path.name
        self.turned += 1
        QTimer.singleShot(0, self._say_turning)
        self.say_turning.start()
        threading.Thread(target=self._turn, args=(path, kind, self.turned), daemon=True).start()
        return False

    def _turn(self, path, kind, number):
        started, original, made, why = time.perf_counter(), path.name, None, ""
        work = path.parent / f"pdf-{number}"  # Papiro may be asked for another meanwhile
        try:
            key = fingerprint(path)
            path = otros.readable(path, Reader._photo_by_android)
            work.mkdir(exist_ok=True)
            pdf = work / other_formats.suggested_pdf_name(original)
            pages = other_formats.convert(path, pdf, kind)
            ready = path.parent / pdf.name
            pdf.replace(ready)
            made = place_received(ready, DOCUMENTS, key)
            print(f"Pasado a PDF: {original}, {pages} hojas en {time.perf_counter() - started:.2f} s", flush=True)
        except Exception as error:  # said, never a dead screen
            print(f"No se puede pasar a PDF {original}: {error!r}", flush=True)
            why = "space" if isinstance(error, OSError) and error.errno == errno.ENOSPC else "convert"
        finally:
            path.unlink(missing_ok=True)
            shutil.rmtree(work, ignore_errors=True)
        self._made.emit(number, original, made, why)

    def _open_made(self, number, original, made, why):
        if number != self.turned:  # another was asked for after it
            return
        self.say_turning.stop()
        if made is None:
            self._tell(original, why)
        else:
            self.open(made)

    def _say_turning(self):
        if self.engine is not None and self.say_turning.isActive():
            self.engine.reader.turning.emit(self.turning)

    def _tell(self, name, why):
        if self.engine is not None:
            self.engine.reader.openFailed.emit(name, why)
        else:
            self.failed = (name, why)

    def open(self, path, password=None, remember=True):
        path = Path(path)
        old = self.engine
        self.asking = None
        try:
            engine = load(path, self, password or self.passwords.get(str(path)))
        except Locked:
            self.asking = path
            self._ask(password is not None)
            return False
        except Exception as error:  # a damaged PDF: keep what was open, and say it
            why = ("missing" if not path.exists() else "other" if isinstance(error, NotPdf) else "damaged")
            print(f"No se puede abrir {path.name}: {error} ({why})", flush=True)
            if old is not None:
                old.reader.openFailed.emit(path.name, why)
            else:
                self.failed = (path.name, why)
            return False
        if not engine.rootObjects():
            return False
        self.engine = engine
        if self.failed is not None:
            failed, self.failed = self.failed, None
            QTimer.singleShot(500, lambda: engine.reader.openFailed.emit(*failed))
        if engine.reader.password:
            self.passwords[str(path)] = engine.reader.password
        if remember:
            last = settings()
            last.setValue("ultimo", str(path))
            key = str(path).replace("/", "|")
            last.setValue("leido/" + key, time.time())
            last.setValue("hojas/" + key, engine.reader.pageCount)
            last.sync()  # now: Android may close the app by force at any moment
        print(f"Abierto: {path.name}", flush=True)
        if old is not None:
            self.closing.append(old)  # its reader, alive till its screen is gone
            old.close(lambda: self.closing.remove(old))
        return True


def sample():
    """The sample: next to this file in the app, in pruebas/ when developing."""
    return next(p for p in (HERE / "boe.pdf", HERE.parent / "pruebas" / "boe.pdf") if p.exists())


def to_the_background():
    """Out of the app: the Java side watches for this file (android/recetas/actividad)."""
    print("Salir de la app", flush=True)
    if os.environ.get("ANDROID_PRIVATE"):
        with contextlib.suppress(OSError):
            LEAVE.write_text("1", encoding="utf-8")


class BackKey(QObject):
    """Android's back button (or gesture).

    It arrives as the Back key, press and release, and both are always taken
    here, before anything else sees them: the item that should take them is not
    always the focused one (hiding the keyboard with Back can leave no focus at
    all), and Qt at times sends the app to the background with a key that was
    taken (see the recipe). The release closes what the screen says there is to
    close (``backCloses``, ``goBack()``); with nothing, the app is left.
    """

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.pressed = self.closes = False

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease) or event.key() != Qt.Key.Key_Back:
            return False
        if kind == QEvent.Type.KeyPress:
            self.pressed, self.closes = True, bool(self.window.property("backCloses"))
            print("Atrás: " + ("para la pantalla" if self.closes else "para Android"), flush=True)
        elif self.pressed:
            self.pressed = False
            if self.closes:
                QMetaObject.invokeMethod(self.window, "goBack")
            else:
                to_the_background()
        event.accept()
        return True


def open_document(path, password=None):
    """The PDF, open and ready to be read. Raises ``Locked`` or ``NotPdf``.

    Asked for as a PDF: the engine opens pictures and web pages too, and the
    orders that mark a page close the whole app on them."""
    document = pymupdf.open(path, filetype="pdf")
    if not document.is_pdf:
        raise NotPdf(Path(path).name)
    if document.needs_pass and not (password and document.authenticate(password)):
        raise Locked(Path(path).name)
    if document.page_count < 1:
        raise ValueError("no pages")
    return document


class Pages(QQuickImageProvider):
    """The pages of the PDF on the screen, whichever it is now: the engine
    is the same for all of them (see ``Shown``)."""

    now = None

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, image_id, size, requested_size):
        return self.now.requestImage(image_id, size, requested_size)


class Shown:
    """The screen of one PDF. All of them come from one engine, that reads the
    screen's files only once: opening another PDF costs half as much."""

    engine = pages = None

    def __init__(self, reader):
        cls = Shown
        if cls.engine is None:
            cls.engine = QQmlApplicationEngine()
            cls.pages = Pages()
            cls.engine.addImageProvider("pdf", cls.pages)
            step("motor")
        self.reader = reader  # alive as long as the screen
        cls.pages.now = reader.images
        before = len(cls.engine.rootObjects())
        cls.engine.setInitialProperties({"reader": reader})
        cls.engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
        made = cls.engine.rootObjects()[before:]
        self.window = made[0] if made else None
        if made:
            self.back = BackKey(self.window)
            self.window.installEventFilter(self.back)

    def rootObjects(self):
        return [self.window] if self.window is not None else []

    def retranslate(self):
        self.engine.retranslate()

    def close(self, gone):
        """``gone`` is called when nothing of it is left."""
        self.reader.stop()
        self.window.close()
        self.window.destroyed.connect(gone)
        self.window.deleteLater()


def load(path, opener=None, password=None):
    """Opens the PDF and the reading screen; returns it (``Shown``)."""
    # Material, Android's own look, also when testing on the computer.
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Material")
    document = open_document(path, password)
    step("abrir el PDF")
    lock = threading.RLock()
    images = PageImages(document, lock)
    reader = Reader(document, path, opener, lock, password if document.is_encrypted or password else None)
    reader.images = images
    dark_system_bars(reader.tone)
    step("lector")
    shown = Shown(reader)
    step("pantalla")
    reader.engine = Shown.engine
    reader.created_screen = time.perf_counter()
    return shown


def still_here(state):
    """The screen is alive again after coming back: the Java side waits to know (android/recetas/actividad)."""
    if state == Qt.ApplicationState.ApplicationActive:
        QTimer.singleShot(0, lambda: ALIVE.write_text("1", encoding="utf-8"))


def main(argv):
    app = QGuiApplication(argv)
    if os.environ.get("ANDROID_PRIVATE"):
        app.applicationStateChanged.connect(still_here)
        still_here(Qt.ApplicationState.ApplicationActive)  # the first time nothing changes
    step("Qt")
    # What was set aside with "No guardar" is kept some days, not for ever.
    with contextlib.suppress(Exception):  # never a reason not to open
        Journal(JOURNAL).forget_old()
    idioma.use(settings().value(i18n.SETTING, i18n.SYSTEM))
    opener = Opener()
    opener.faults = faults = fallos.Faults(DATA)
    faults.watch()
    faults.happened.connect(lambda: opener.engine and opener.engine.reader.fault.emit())
    step("ajustes")
    if not (opener.open(Path(argv[1])) if len(argv) > 1 else opener.first()):
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
