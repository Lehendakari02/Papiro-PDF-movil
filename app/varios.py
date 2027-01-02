"""Varios archivos a la vez: the same done to many documents, or many joined in one.

The desktop program's work, one document after another (``app.core.many_files``
and ``combine``). It does it in a process of its own, which an Android app has
not: here, in a thread. What is chosen is copied into the app first (Android
lends the files only for a while) and what comes out waits in a folder until it
is shared, kept among «Tus documentos» or let go. The originals never change.
"""

import contextlib
import json
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

import pymupdf
from PySide6.QtCore import Property, QFile, QFileInfo, QIODevice, QObject, QUrl, Signal, Slot

import leer_letras
from documentos import ARRIVING
import otros
import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from fallos import Apart
from app.core import many_files as many
from app.core import other_formats
from app.core.combine import CombineError, NeedsPassword, Source, _open, free_name, merge, safe_name
from app.core.page_marks import BOTTOM_CENTER, PAGE, PageMarks
from app.core.saving import write_copy
from leer import awake

SETTING = "varios/tareas"
JOIN = "unir"
SIGN = "firmar"
PIECE = 1 << 20


class Many(QObject):
    addedChanged = Signal()
    progressChanged = Signal()
    finished = Signal(bool)  # whether something came out
    notTaken = Signal(int)   # how many of the files chosen cannot be used
    _in_screen = Signal(object)

    def __init__(self, reader, folder, documents):
        super().__init__()
        self.reader = reader
        self.folder, self.documents = Path(folder), Path(documents)
        self._added = []     # [{"path", "name", "size"}], what comes from the phone
        self._outcomes = []  # as told to the screen
        self._made = []      # the files that came out
        self._index = self._count = self._page = self._pages = 0
        self._name = ""
        self._job = 0
        self._letters = None
        self._apart = Apart("varios")
        self._in_screen.connect(lambda what: what())
        self._apart.submit(self._clean)

    # ---- which ones ----
    @Property("QVariantList", notify=addedChanged)
    def added(self):
        return self._added

    @Slot("QVariantList")
    def add(self, urls):
        """Files chosen in the phone: PDF, Word, Excel, pictures…"""
        self._apart.submit(self._add, self._job, [str(url) for url in urls])

    def _add(self, job, urls):
        bad, found = 0, []
        place = self.folder / "entran"
        for url in urls:
            address = QUrl(url)
            source = QFile(address.toLocalFile() if address.isLocalFile() else url)
            name = QFileInfo(url).fileName() or address.fileName() or "documento.pdf"
            target = None
            try:
                place.mkdir(parents=True, exist_ok=True)
                target = free_name(place / f"{safe_name(Path(name).stem) or 'documento'}{Path(name).suffix}")
                if not source.open(QIODevice.OpenModeFlag.ReadOnly):
                    raise OSError("cannot be read")
                with target.open("wb") as copy:
                    while piece := bytes(source.read(PIECE).data()):
                        copy.write(piece)
                target = otros.readable(target, self.reader._photo_by_android)
                kind = other_formats.kind_of(target)
                if kind == other_formats.UNKNOWN:
                    raise CombineError("not a document")
                found.append({"path": str(target), "name": target.stem if kind == other_formats.PDF else target.name,
                              "size": target.stat().st_size})
            except Exception as error:  # the others go on
                print(f"Varios: «{name}» no sirve: {error!r}", flush=True)
                bad += 1
                if target is not None:
                    target.unlink(missing_ok=True)
            finally:
                source.close()
                if f"/{ARRIVING}/" in source.fileName():  # sent from another app: this was its only copy
                    source.remove()
                    with contextlib.suppress(OSError):
                        Path(source.fileName()).parent.rmdir()
                        Path(source.fileName()).parent.parent.rmdir()

        def over():
            if job != self._job:
                return
            self._added = self._added + found
            print(f"Varios: añadidos {len(found)}", flush=True)
            self.addedChanged.emit()
            if bad:
                self.notTaken.emit(bad)
        self._in_screen.emit(over)

    @Slot(result="QVariantMap")
    def remembered(self):
        """What was asked for last time (never a password)."""
        with contextlib.suppress(ValueError, TypeError):
            return dict(json.loads(self.reader.settings.value(SETTING, "{}") or "{}"))
        return {}

    # ---- doing it ----
    @Property(int, notify=progressChanged)
    def count(self):
        """How many there are to do; 0: nothing going on."""
        return self._count

    @Property(int, notify=progressChanged)
    def index(self):
        return self._index

    @Property(str, notify=progressChanged)
    def name(self):
        return self._name

    @Property(int, notify=progressChanged)
    def page(self):
        return self._page

    @Property(int, notify=progressChanged)
    def pages(self):
        return self._pages

    @Property("QVariantList", notify=finished)
    def outcomes(self):
        """[{"name", "result", "notes", "files", "failedAt"}], in order."""
        return self._outcomes

    @Property(int, notify=finished)
    def madeCount(self):
        return len(self._made)

    @Property(int, notify=finished)
    def madePdfs(self):
        return sum(path.suffix.lower() == ".pdf" for path in self._made)

    @Property(str, notify=finished)
    def resultName(self):
        return self._made[0].name if len(self._made) == 1 else "Papiro.zip"

    @Slot("QVariantList", "QVariantList", "QVariantMap", str)
    def start(self, paths, works, choices, joined):
        """``works``: names of ``many_files`` and «unir», in any order.
        ``choices``: {"password", "continuous", "visible" (the signature; its certificate is open already)}; ``joined``: how the one with all of them is called."""
        works, choices = [str(one) for one in works], dict(choices)
        if self._count or not paths:
            return
        self.reader.settings.setValue(SETTING, json.dumps({"works": [w for w in works if w != many.PROTECT],
                                                           "continuous": bool(choices.get("continuous")),
                                                           "visible": bool(choices.get("visible", True))}))
        signing = self.reader.certified.forMany(bool(choices.get("visible", True))) if SIGN in works else None
        self._job += 1
        self._letters = leer_letras.Letters() if many.READ in works else None
        self._outcomes, self._made = [], []
        self._show(0, len(paths), "", 0, 0)
        awake(self.folder.parent, True)
        self._apart.submit(self._work, self._job, [Path(str(p)) for p in paths], works, choices, joined, self._letters, signing)

    def _show(self, index, count, name, page, pages):
        self._index, self._count, self._name, self._page, self._pages = index, count, name, page, pages
        self.progressChanged.emit()

    @staticmethod
    def _options(works, choices, folder):
        steps = []
        for work in sorted((w for w in works if w not in (JOIN, SIGN)), key=many.STEP_ORDER.index):
            marks = PageMarks(texts=((BOTTOM_CENTER, PAGE),)) if work == many.MARKS else None
            steps.append(many.Options(work, marks=marks, continuous=bool(choices.get("continuous")),
                                      kind="jpg", password=str(choices.get("password") or "")))
        return many.Options(many.STEPS, folder=folder, steps=tuple(steps),
                            keep_pdf=any(one.work not in (*many.EXPORTS, many.TO_PDF) for one in steps) or SIGN in works)

    def _work(self, job, paths, works, choices, joined, letters, signing):
        started = time.perf_counter()
        told, made = [], []
        kept_place, tempfile.tempdir = tempfile.tempdir, str(self.folder / "medias")
        reading = leer_letras.use(letters) if letters else contextlib.nullcontext()
        out = self.folder / "salen"

        def going(index, name, page=0, pages=0):
            if job != self._job:
                raise many.Stopped
            self._in_screen.emit(lambda: job == self._job and self._show(index, max(1, len(paths)), name, page, pages))
            time.sleep(0)  # the screen's turn

        try:
            shutil.rmtree(out, ignore_errors=True)
            for place in (out, Path(tempfile.tempdir)):
                place.mkdir(parents=True, exist_ok=True)
            paths = [self._as_it_is(path) for path in paths]
            if JOIN in works:
                one, bad = self._joined(paths, joined, going)
                told += bad
                works = [work for work in works if work != JOIN]
                paths = [] if one is None else [one]
                if one is not None and not set(works) - {SIGN}:
                    made.append(one.replace(out / one.name))
                    told.insert(0, self._told(joined, many.DONE, files=1))
                    paths = []
            if works == [SIGN]:  # nothing else to do to them, but a Word or a picture becomes a PDF
                works = [many.TO_PDF, SIGN]
            options = self._options(works, choices, out)
            with reading:
                for index, path in enumerate(paths):
                    going(index, path.stem)
                    outcome = many.do_one(many.Task(path), options,
                                          lambda page, pages, i=index, n=path.stem: going(i, n, page, pages))
                    if outcome.details:
                        print(f"Varios: {outcome.details}", flush=True)
                    pymupdf.TOOLS.store_shrink(100)  # nothing of a document done is needed any more
                    made += outcome.targets
                    told.append(self._told(path.stem, outcome.result, outcome.notes, len(outcome.targets), outcome.failed_at,
                                           many.TO_PDF in works and path.suffix.lower() != ".pdf"))
                    options = many.going_on(options, outcome)
            if signing is not None:
                made, told = self._signed(made, told, signing, str(choices.get("password") or "") if many.PROTECT in works else None, going)
        except many.Stopped:
            print("Varios: parado", flush=True)
        except Exception as error:  # said, never a dead screen
            print(f"Varios: {error!r}", flush=True)
            told.append(self._told("", many.FAILED))
        finally:
            shutil.rmtree(self.folder / "medias", ignore_errors=True)
            tempfile.tempdir = kept_place
            if letters is not None:
                letters.close()
            awake(self.folder.parent, False)

        def over():
            if job != self._job:
                return
            self._outcomes, self._made = told, made
            self._show(0, 0, "", 0, 0)
            print(f"Varios: hechos {len(made)} archivos de {len(told)} en {time.perf_counter() - started:.2f} s", flush=True)
            self.finished.emit(bool(made))
        self._in_screen.emit(over)

    @staticmethod
    def _signed(made, told, signing, password, going):
        """The PDF that came out, signed, in the place of those that were not."""
        from app.core import batch_signing

        pdfs = [path for path in made if path.suffix.lower() == ".pdf"]

        def next_one(done, path):
            going(min(done, len(pdfs) - 1), path.stem)
            return True
        how = signing["how"]
        results = batch_signing.sign_many(pdfs, signing["signer"], how and batch_signing.Placement(), signing["png"], signing["server"],
                                          lambda: False, next_one, {path: password for path in pdfs} if password else None, signing["close"])
        by_name = {one["name"]: one for one in told}
        for result in results:
            row = by_name.get(result.source.stem)
            if result.result == batch_signing.SIGNED:
                result.target.replace(result.source)  # with its own name: it is a copy already
                if row and row["result"] == many.NOTHING:
                    row["result"] = many.DONE
                if row:  # the old one went, but this one is good
                    row["notes"] = [note for note in row["notes"] if note != many.UNSIGNED] + [SIGN]
            else:
                print(f"Varios: sin firmar: {result.result}: {result.details}", flush=True)
                made = [path for path in made if path != result.source]
                if row:
                    row.update(result="sin firmar", files=row["files"] - 1)
        return made, told

    @staticmethod
    def _told(name, result, notes=(), files=0, failed_at="", changed=False):
        if changed and result == many.NOTHING:
            result = many.DONE
        return {"name": name, "result": result, "notes": list(notes), "files": files, "failedAt": failed_at}

    def _as_it_is(self, path):
        """The PDF being read, with what is not saved yet."""
        if str(path) != str(self.reader.path) or self.reader.password:
            return path
        place = self.folder / "abierto"
        place.mkdir(parents=True, exist_ok=True)
        with self.reader.lock:
            try:
                return Path(write_copy(self.reader.document, place / path.name, None)).replace(place / path.name)
            finally:
                self.reader._go_on()

    def _joined(self, paths, name, going):
        """(all of them in one PDF or None, those that could not be)."""
        place = self.folder / "unidos"
        shutil.rmtree(place, ignore_errors=True)
        place.mkdir(parents=True)
        sources, bad = [], []
        for index, path in enumerate(paths):
            going(index, path.stem)
            try:
                kind = other_formats.kind_of(path)
                if kind == other_formats.UNKNOWN:
                    raise CombineError("not a document")
                if kind != other_formats.PDF:
                    turned = free_name(place / f"{path.stem}.pdf")
                    other_formats.convert(path, turned, kind)
                    path = turned
                with _open(Source(path)):  # one that cannot be, told; the others go on
                    pass
                sources.append(Source(path))
            except NeedsPassword:
                bad.append(self._told(path.stem, many.PASSWORD))
            except Exception as error:
                print(f"Varios: {error!r}", flush=True)
                bad.append(self._told(path.stem, many.FAILED))
        if not sources:
            return None, bad
        target = free_name(place / f"{safe_name(name) or 'documento'}.pdf")
        merge(sources, target, progress=lambda done, total: going(min(done, len(paths) - 1), name))
        return target, bad

    @Slot()
    def stop(self):
        self._job += 1
        if self._letters is not None:
            self._letters.stop.set()
        self._show(0, 0, "", 0, 0)

    # ---- what came out ----
    @Slot(result=bool)
    def share(self):
        return self.reader.lendMany(self._made)

    @Slot(str, result=bool)
    def save(self, url):
        """One, as it is; several, in a .zip."""
        try:
            if len(self._made) == 1:
                data = self._made[0]
            else:
                data = self.folder / "Papiro.zip"
                with zipfile.ZipFile(data, "w", zipfile.ZIP_STORED) as pack:
                    for one in self._made:
                        pack.write(one, one.relative_to(self.folder / "salen"))
            return self.reader._write_out(url, data.read_bytes())
        except OSError as error:
            print(f"No se pudo guardar: {error}", flush=True)
            return False

    @Slot(result=int)
    def keep(self):
        """The PDF, among «Tus documentos». How many."""
        kept = 0
        try:
            self.documents.mkdir(parents=True, exist_ok=True)
            for path in self._made:
                if path.suffix.lower() == ".pdf":
                    target = free_name(self.documents / path.name)
                    shutil.copyfile(path, target.with_name(target.name + ".parcial"))
                    target.with_name(target.name + ".parcial").replace(target)
                    kept += 1
        except OSError as error:
            print(f"No se pudo guardar: {error}", flush=True)
            return -1
        print(f"Varios: {kept} en Tus documentos", flush=True)
        return kept

    @Slot()
    def forget(self):
        """Closed: nothing of it stays in the phone."""
        self.stop()
        self._added, self._outcomes, self._made = [], [], []
        self.addedChanged.emit()
        self._apart.submit(self._clean)

    def _clean(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def close(self):
        self.forget()
        self._apart.shutdown(wait=False)
