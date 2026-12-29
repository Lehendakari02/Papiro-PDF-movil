"""Paper to PDF: photos of sheets, from the camera or the phone's pictures.

Finding the sheet, straightening it and cleaning it are the desktop
program's (``app.core.photo_scan``). Here is what a phone needs around it:

- The photo is taken by the phone's own camera app, so Papiro asks for no
  permission: the Java side opens it (``papiro-camara.txt``) with a file of
  ours to write in, and says how it went (``papiro-camara-hecha.txt``).
- While the camera is open, Android may close Papiro to get its memory. What
  is being scanned is kept in a folder as it goes, with a small list, and it
  is still there when the app comes back.
- Everything heavy is done apart, one photo after another, and what is shown
  is a small copy; the whole one is only made when the PDF is.
"""

import contextlib
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import combine, photo_scan
from app.core.photo_scan import Photo, PhotoError

SEEN = 1500   # the photo is looked at this long to find the sheet and to show it
SHOWN = 1200  # and the page made from it, this long
LIST = "lista.json"


class Scan(QObject):
    pagesChanged = Signal()
    lookChanged = Signal()
    workChanged = Signal()
    added = Signal(int)          # the place of a page just come
    failed = Signal(str)         # why: "photo", "camera" (there is none) or "other"
    made = Signal(str, int)      # the PDF and its pages
    _come = Signal(int, str, bool)
    _drawn = Signal(int, int, "QVariantList", str)
    _step = Signal(int)
    _written = Signal(str, int, str)

    def __init__(self, reader, data, documents):
        super().__init__()
        self.reader = reader
        self.data = Path(data)
        self.folder = self.data / "escaneando"
        self.camera = self.data / "camara"
        self.documents = Path(documents)
        self._gone = None       # the last one taken away: (place, page)
        self._pages = []        # {"id", "file", "corners", "turns", "page", "rev"}
        self._look = photo_scan.DOCUMENT
        self._coming = 0        # photos on their way
        self._making = 0        # pages of the PDF being made (0: none is)
        self._done = 0
        self._next = 1
        self._stopped = False
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="escanear")
        self._come.connect(self._arrived)
        self._drawn.connect(self._shown)
        self._step.connect(self._stepped)
        self._written.connect(self._finished)
        self._waiting = QTimer(self, interval=250)
        self._waiting.timeout.connect(self._camera_back)
        self._read_list()

    # ---- What is on the screen. ----
    @Property("QVariantList", notify=pagesChanged)
    def pages(self):
        def address(file):
            return QUrl.fromLocalFile(str(self.folder / file)).toString() if file else ""
        return [{"photo": address(p["file"]), "page": address(p["page"]), "turns": p["turns"],
                 "corners": [list(c) for c in p["corners"]]} for p in self._pages]

    @Property(str, notify=lookChanged)
    def look(self):
        return self._look

    @Property(int, notify=workChanged)
    def coming(self):
        return self._coming

    @Property(int, notify=workChanged)
    def making(self):
        return self._making

    @Property(int, notify=workChanged)
    def pagesDone(self):
        return self._done

    @Property(bool, constant=True)
    def halfway(self):
        """Something was being scanned when Android closed the app."""
        return bool(self._pages) or self._left_by_camera() is not None

    # ---- The list, kept as it goes. ----
    def _read_list(self):
        try:
            kept = json.loads((self.folder / LIST).read_text(encoding="utf-8"))
            for page in kept["pages"]:
                if (self.folder / page["file"]).is_file():
                    self._pages.append({"id": self._next, "file": str(page["file"]), "page": "", "rev": 0,
                                        "corners": [tuple(c) for c in page["corners"]], "turns": int(page["turns"])})
                    self._next += 1
            if kept["look"] in photo_scan.LOOKS:
                self._look = kept["look"]
        except (OSError, ValueError, KeyError, TypeError):
            return

    def _keep_list(self):
        partial = self.folder / (LIST + ".parcial")
        kept = {"look": self._look,
                "pages": [{"file": p["file"], "corners": p["corners"], "turns": p["turns"]} for p in self._pages]}
        with contextlib.suppress(OSError):
            self.folder.mkdir(parents=True, exist_ok=True)
            partial.write_text(json.dumps(kept), encoding="utf-8")
            os.replace(partial, self.folder / LIST)

    def _changed(self):
        self._keep_list()
        self.pagesChanged.emit()

    @Slot()
    def goOn(self):
        """After ``halfway``: the photo the camera left, and the pages drawn again."""
        for page in self._pages:
            self._draw(page)
        left = self._left_by_camera()
        if left is not None:
            self._add_file(left)

    # ---- The camera. ----
    def _left_by_camera(self):
        if not self.camera.is_dir():
            return None
        return next((f for f in sorted(self.camera.iterdir()) if f.is_file() and f.stat().st_size > 0), None)

    @Slot(result=bool)
    def takePhoto(self):
        if self._waiting.isActive():
            return False
        shutil.rmtree(self.camera, ignore_errors=True)
        self.camera.mkdir(parents=True, exist_ok=True)
        (self.data / "papiro-camara-hecha.txt").unlink(missing_ok=True)
        name = f"foto-{time.time_ns()}.jpg"
        (self.camera / name).touch()  # the only file the camera app may write
        (self.data / "papiro-camara.txt").write_text(name, encoding="utf-8")
        self._waiting.start()
        return True

    def _camera_back(self):
        answer = self.data / "papiro-camara-hecha.txt"
        if not answer.exists():
            return
        self._waiting.stop()
        how = answer.read_text(encoding="utf-8").strip()
        answer.unlink(missing_ok=True)
        photo = self._left_by_camera()
        print(f"Cámara: {how}{', con foto' if photo else ''}", flush=True)
        if how == "sin":
            self.failed.emit("camera")
        elif photo is not None and how == "si":
            self._add_file(photo)
        else:
            shutil.rmtree(self.camera, ignore_errors=True)

    # ---- Photos come in. ----
    def _add_file(self, file):
        self._more(1)
        self._apart.submit(self._bring, str(QUrl.fromLocalFile(str(file)).toString()), file)

    @Slot("QVariantList")
    def addPhotos(self, urls):
        self._more(len(urls))
        for url in urls:
            self._apart.submit(self._bring, str(url), None)

    def _more(self, how_many):
        self._coming += how_many
        self.workChanged.emit()

    def _bring(self, url, taken):
        import imagenes
        name = ""
        try:
            data = imagenes.bytes_of(url)
            picture = data and (imagenes.ready(data) or self.reader._photo_by_android(data))
            if picture:
                self.folder.mkdir(parents=True, exist_ok=True)
                kind = "jpg" if picture.startswith(b"\xff\xd8") else "png"
                name = f"foto-{time.time_ns()}.{kind}"
                (self.folder / name).write_bytes(picture)
        except Exception as failure:  # said on the screen; the rest go on
            print(f"Foto que no se puede leer: {failure!r}", flush=True)
            name = ""
        self._come.emit(0, name, taken is not None)

    def _arrived(self, _number, name, taken):
        self._more(-1)
        if taken:
            shutil.rmtree(self.camera, ignore_errors=True)
        if not name:
            self.failed.emit("photo")
            return
        page = {"id": self._next, "file": name, "page": "", "rev": 0, "corners": [], "turns": 0}
        self._next += 1
        self._pages.append(page)
        self._changed()
        self._draw(page)
        self.added.emit(len(self._pages) - 1)

    # ---- The page made from each. ----
    def _draw(self, page):
        page["rev"] += 1
        self._apart.submit(self._make_page, page["id"], page["rev"], self.folder / page["file"],
                           list(page["corners"]), page["turns"], self._look)

    def _make_page(self, number, rev, file, corners, turns, look):
        now = next((p for p in list(self._pages) if p["id"] == number), None)
        if now is None or now["rev"] != rev:
            return  # changed again, or gone
        started = time.perf_counter()
        try:
            pix = photo_scan.open_photo(file, SEEN)
            if not corners:
                corners = photo_scan.as_shares(pix, photo_scan.find_paper(pix))
            sheet = photo_scan.straighten(pix, photo_scan.in_pixels(pix, corners), turns, SHOWN)
            name = f"hoja-{number}-{rev}.jpg"
            (self.folder / name).write_bytes(photo_scan.clean(sheet, look).tobytes("jpg", jpg_quality=80))
            print(f"Hoja vista en {time.perf_counter() - started:.2f} s", flush=True)
        except Exception as failure:
            print(f"No se ha podido enderezar: {failure!r}", flush=True)
            name = ""
        self._drawn.emit(number, rev, [list(c) for c in corners], name)

    def _shown(self, number, rev, corners, name):
        page = next((p for p in self._pages if p["id"] == number), None)
        if page is None or page["rev"] != rev:
            if name:
                (self.folder / name).unlink(missing_ok=True)
            return
        if not name:
            self.failed.emit("photo")
            page["page"] = page["file"]  # as it is: better than nothing on the screen
        else:
            if page["page"] and page["page"] != page["file"]:
                (self.folder / page["page"]).unlink(missing_ok=True)
            page["page"] = name
            page["corners"] = [tuple(c) for c in corners]
        self._changed()

    # ---- Changing them. ----
    @Slot(str)
    def setLook(self, look):
        if look == self._look or look not in photo_scan.LOOKS:
            return
        self._look = look
        self.lookChanged.emit()
        for page in self._pages:
            self._draw(page)
        self._keep_list()

    @Slot(int)
    def turn(self, index):
        page = self._pages[index]
        page["turns"] = (page["turns"] + 1) % 4
        self._draw(page)

    @Slot("QVariantList", result=bool)
    def fits(self, corners):
        """Whether those four corners make a sheet."""
        return len(corners) == 4 and photo_scan.is_convex([tuple(map(float, c)) for c in corners])

    @Slot(int, "QVariantList")
    def setCorners(self, index, corners):
        self._pages[index]["corners"] = [tuple(min(1.0, max(0.0, float(v))) for v in c) for c in corners]
        self._draw(self._pages[index])

    @Slot(int)
    def remove(self, index):
        """Out of the list; its photo stays until the end, in case it is wanted back."""
        self._gone = (index, self._pages.pop(index))
        self._changed()

    @Slot(result=int)
    def bringBack(self):
        """The one just taken away, where it was."""
        if self._gone is None:
            return -1
        (index, page), self._gone = self._gone, None
        index = min(index, len(self._pages))
        self._pages.insert(index, page)
        self._changed()
        self._draw(page)  # the look may be another now
        return index

    @Slot(int, int)
    def move(self, index, to):
        if index != to and 0 <= to < len(self._pages):
            self._pages.insert(to, self._pages.pop(index))
            self._changed()

    @Slot()
    def forget(self):
        """All of it goes: it was made, or it is not wanted."""
        self._waiting.stop()
        self._pages, self._gone = [], None
        self._look = photo_scan.DOCUMENT
        shutil.rmtree(self.camera, ignore_errors=True)
        shutil.rmtree(self.folder, ignore_errors=True)
        self.lookChanged.emit()
        self.pagesChanged.emit()

    def close(self):
        """Another PDF takes the screen: what there is stays in its folder."""
        self._waiting.stop()
        self._stopped = True
        self._apart.shutdown(wait=False, cancel_futures=True)

    # ---- The PDF. ----
    @Slot(str, result=bool)
    def make(self, name):
        """A new PDF called ``name`` among the documents; with no name, one
        to put in the PDF that is open (it goes to the scratch folder)."""
        if self._making or not self._pages:
            return False
        self._making, self._done, self._stopped = len(self._pages), 0, False
        self.workChanged.emit()
        photos = [Photo(self.folder / p["file"], list(p["corners"]), p["turns"]) for p in self._pages]
        self._apart.submit(self._write, photos, self._look, name)
        return True

    @Slot()
    def stopMaking(self):
        self._stopped = True

    def _write(self, photos, look, name):
        started = time.perf_counter()

        def progress(done, _total):
            self._step.emit(done)
            return not self._stopped
        path, error = "", ""
        try:
            if name:
                from documentos import _free_name
                self.documents.mkdir(parents=True, exist_ok=True)
                target = _free_name(self.documents, combine.safe_name(name) + ".pdf")
            else:
                target = self.folder / "hojas.pdf"
            photo_scan.write_pdf(photos, target, look, progress)
            path = str(target)
            print(f"Escaneado: {len(photos)} páginas en {time.perf_counter() - started:.2f} s", flush=True)
        except (PhotoError, OSError, RuntimeError) as failure:
            print(f"No se pudo crear: {failure}", flush=True)
            error = "stopped" if str(failure) == "stopped" else "other"
        self._written.emit(path, len(photos), error)

    def _stepped(self, done):
        self._done = done
        self.workChanged.emit()

    def _finished(self, path, count, error):
        self._making = 0
        self.workChanged.emit()
        if error:
            if error != "stopped":
                self.failed.emit(error)
            return
        self.made.emit(path, count)
