"""Convertir: the PDF as a Word document, slides, a spreadsheet, text or
pictures, to save or to share.

Reading the pages and writing the files is all the desktop program's
(``word_export``, ``pptx_export``, ``excel_export``, ``export`` and
``extract_images``). Here: apart from the screen and over a copy, so the open
PDF is never touched; and several files, in one .zip.
"""

import contextlib
import json
import shutil
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import export
from app.core.combine import Source
from app.core.printing import PageRangeError, parse_pages
from app.core.saving import write_copy

SETTING = "convertir/opciones"
KINDS = ("word", "powerpoint", "excel", "text", "images", "photos")


class Nothing(Exception):
    """The pages have nothing of what was asked for."""


class Stopped(Exception):
    pass


class Converting(QObject):
    workChanged = Signal()
    made = Signal("QVariantMap")   # {"name", "size", "files", "empty": pages without text, "tables"}
    failed = Signal(str)           # "pages", "nothing", "scan" (no text: to be recognised first) or "other"
    _in_screen = Signal(object)

    def __init__(self, reader, folder):
        super().__init__()
        self.reader = reader
        self.folder = Path(folder)
        self._done = self._total = 0
        self._asked = 0
        self._result = ""
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="convertir")
        self._in_screen.connect(lambda work: work())

    @Property(int, notify=workChanged)
    def done(self):
        return self._done

    @Property(int, notify=workChanged)
    def total(self):
        """0: nothing is being made."""
        return self._total

    @Property(str, notify=workChanged)
    def resultName(self):
        return Path(self._result).name

    @Slot(result="QVariantMap")
    def options(self):
        """As they were last time."""
        with contextlib.suppress(ValueError, TypeError):
            return dict(json.loads(self.reader.settings.value(SETTING, "{}") or "{}"))
        return {}

    def _progress(self, done, total):
        self._done, self._total = done, total
        self.workChanged.emit()

    @Slot("QVariantMap", str)
    def make(self, wanted, pages):
        """``wanted``: {"kind", "notes", "keepPages": bool, "format": "jpg"/"png", "sharp": dpi}. ``pages``: "" (all) or "1-3, 7"."""
        if self._total:
            return
        count = self.reader.pageCount
        try:
            numbers = parse_pages(pages, count) if pages.strip() else list(range(count))
        except PageRangeError:
            self.failed.emit("pages")
            return
        wanted = dict(wanted)
        self.reader.settings.setValue(SETTING, json.dumps({key: wanted[key] for key in ("notes", "keepPages", "format", "sharp")}))
        self._asked += 1
        self._result = ""
        self._progress(0, len(numbers) + 1)
        self._apart.submit(self._make, self._asked, wanted, numbers, self.reader.name or "documento")

    def _make(self, asked, wanted, pages, name):
        started = time.perf_counter()
        kind, out, error = wanted["kind"], None, ""

        def told(done, total):
            if asked != self._asked:
                raise Stopped
            self._in_screen.emit(lambda: asked == self._asked and self._progress(done, total + 1))
            time.sleep(0)

        try:
            self._clean()
            self.folder.mkdir(parents=True, exist_ok=True)
            with self.reader.lock:
                try:
                    source = Source(Path(write_copy(self.reader.document, self.folder / "base.pdf", self.reader.password)).replace(
                                        self.folder / "base.pdf"), self.reader.password or None)
                finally:
                    self.reader._go_on()
            files, empty, tables = self._files(kind, wanted, source, pages, name, told)
            if not files or kind != "images" and len(empty) == len(pages):
                raise Nothing(empty)
            if len(files) == 1:
                result = files[0]
            else:
                result = self.folder / f"{name}.zip"
                with zipfile.ZipFile(result, "w", zipfile.ZIP_STORED) as pack:  # (pictures are packed already)
                    for one in files:
                        pack.write(one, one.name)
                        one.unlink()  # not twice in the phone
            told(len(pages), len(pages))
            self._result = str(result)
            out = {"name": result.name, "size": result.stat().st_size, "files": len(files), "empty": len(empty), "tables": tables}
        except Stopped:
            print("Convertir: parado", flush=True)
        except Nothing as problem:
            error = "scan" if problem.args[0] else "nothing"
        except Exception as problem:  # a document made in a way nobody thought of: said, never a dead screen
            print(f"No se pudo convertir: {problem!r}", flush=True)
            error = "other"
        finally:
            with contextlib.suppress(OSError):
                (self.folder / "base.pdf").unlink(missing_ok=True)
        if out:
            print(f"Convertido a {kind}: {out['files']} archivos, {out['size']} bytes, {len(pages)} páginas en "
                  f"{time.perf_counter() - started:.2f} s", flush=True)

        def over():
            if asked != self._asked:
                return
            self._progress(0, 0)
            if out:
                self.made.emit(out)
            elif error:
                print(f"Convertir no: {error}", flush=True)
                self.failed.emit(error)
        self._in_screen.emit(over)

    def _files(self, kind, wanted, source, pages, name, told):
        """(files made, pages without text, tables)."""
        # Each one is read when it is asked for: they are big, and the app starts without them.
        notes = bool(wanted.get("notes", True))
        if kind == "word":
            from app.core.word_export import export_word
            made, empty = export_word(source, pages, self.folder / f"{name}.docx", notes, bool(wanted.get("keepPages")), told)
        elif kind == "powerpoint":
            from app.core.pptx_export import export_powerpoint
            made, empty = export_powerpoint(source, pages, self.folder / f"{name}.pptx", notes, told)
        elif kind == "excel":
            from app.core.excel_export import NoTables, export_excel
            try:
                made, tables, empty = export_excel(source, pages, self.folder / f"{name}.xlsx", notes, told)
            except NoTables as problem:
                raise Nothing(problem.empty if len(problem.empty) == len(pages) else []) from problem
            return [made], empty, tables
        elif kind == "text":
            try:
                made, empty = export.export_text(source, pages, self.folder / f"{name}.txt", told, even_empty=False)
            except export.NoText as problem:
                raise Nothing(pages) from problem
        elif kind == "images":
            form = export.PNG if wanted.get("format") == "png" else export.JPEG
            targets = [self.folder / one for one in export.image_names(name, pages, self.reader.pageCount, form)]
            sharp = int(wanted.get("sharp") or export.DEFAULT_RESOLUTION)
            return export.export_images(source, pages, targets, form, sharp, notes, told), [], 0
        else:
            from app.core.extract_images import NoPictures, extract_images
            try:
                return extract_images(source, pages, self.folder, told, stem=name), [], 0
            except NoPictures as problem:
                raise Nothing([]) from problem
        return [made], empty, 0

    @Slot()
    def stop(self):
        self._asked += 1
        self._progress(0, 0)

    @Slot(result=bool)
    def share(self):
        def lent(target):
            shutil.copyfile(self._result, target)
            return target
        return self.reader._lend(self.resultName, lent)

    @Slot(str, result=bool)
    def save(self, url):
        try:
            return self.reader._write_out(url, Path(self._result).read_bytes())
        except OSError as error:
            print(f"No se pudo guardar lo convertido: {error}", flush=True)
            return False

    @Slot()
    def forget(self):
        """Nothing of it stays in the phone once it is not wanted."""
        self.stop()
        self._apart.submit(self._clean)

    def _clean(self):
        with contextlib.suppress(OSError):
            shutil.rmtree(self.folder)

    def close(self):
        self.forget()
        self._apart.shutdown(wait=False)
