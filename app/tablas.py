"""The data of a form apart from it, and a document filled in with each row
of a table.

«Datos del formulario»: emptying it, taking its data out to a file (Excel,
CSV, FDF) and bringing them back (``app.core.form_data``). «Rellenar en
serie»: a form or a letter with {Nombre}, and a table: one PDF for each row
(``app.core.series``). All of it is the desktop program's; here, apart from
the screen, with files that come and go by Android's own chooser.
"""

import contextlib
import shutil
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QFileInfo, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import form_data, series
from app.core.combine import CombineError, Source
from app.core.saving import SaveError, write_copy
from imagenes import bytes_of

KINDS = {"xlsx": form_data.XLSX, "csv": ".csv", "fdf": form_data.FDF}
SHOWN_ROWS = 200  # to choose one from


class Tables(QObject):
    counted = Signal(int, int)              # fields of the form, and how many have something
    rowsFound = Signal("QVariantList")      # a table of several rows: which one? [text, …]
    brought = Signal("QVariantMap")         # {"changed", "same", "unknown", "problems"}
    failed = Signal(str)                    # "file" (not read), "empty" (no data), "other"
    tableChanged = Signal()
    workChanged = Signal()
    made = Signal("QVariantMap")            # the series: {"written", "leftOut", "problems", "together"}
    _in_screen = Signal(object)

    def __init__(self, reader, folder):
        super().__init__()
        self.reader = reader
        self.marks = reader.marks
        self.folder = Path(folder)
        self._table = None
        self._bring = None       # the table a row is being chosen from
        self._template = None
        self._columns = {}       # place id → column
        self._done, self._total = 0, 0
        self._result = ""
        self._stop = False
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="tablas")
        self._in_screen.connect(lambda work: work())

    # ---- Data of the form. ----
    @Slot()
    def count(self):
        def work():
            with self.marks.lock:
                answers = form_data.read_answers(self.marks.document)
            total, full = len(answers), len(form_data.filled(answers))
            self._in_screen.emit(lambda: self.counted.emit(total, full))
        self._apart.submit(work)

    @Slot(result=bool)
    def empty(self):
        """Every field as in a form not filled in yet; undone at once."""
        return self.reader.pageWork._send(
            lambda doc: form_data.emptying(form_data.read_answers(doc)), "vaciado", 0, 0)

    @Slot(str, result=str)
    def fileName(self, kind):
        return f"{self.reader.name or 'formulario'}{KINDS[kind]}"

    def _written(self, kind, target):
        with self.marks.lock:
            answers = form_data.read_answers(self.marks.document)
        form_data.write(answers, target, f"{self.reader.name}.pdf")
        return target

    @Slot(str, result=bool)
    def shareData(self, kind):
        return self.reader._lend(self.fileName(kind), lambda target: self._written(kind, target))

    @Slot(str, str, result=bool)
    def saveData(self, kind, url):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            target = self._written(kind, self.folder / f"datos{KINDS[kind]}")
            data = target.read_bytes()
            target.unlink(missing_ok=True)
        except (SaveError, OSError) as error:
            print(f"No se pudieron guardar los datos: {error}", flush=True)
            return False
        return self.reader._write_out(url, data)

    def _received(self, url):
        """A copy of the file chosen, with its own ending."""
        data = bytes_of(url)
        if data is None:
            raise form_data.DataError(form_data.NOT_READ)
        self.folder.mkdir(parents=True, exist_ok=True)
        target = self.folder / f"recibido{Path(QFileInfo(url).fileName() or url).suffix.lower()}"
        # What it is, by what it holds: Android may give a name with no ending.
        if data.startswith(b"PK"):
            target = target.with_suffix(".xlsx")
        elif target.suffix == ".xlsx":
            target = target.with_suffix(".csv")
        target.write_bytes(data)
        return target

    @Slot(str)
    def bring(self, url):
        """Data from a file into the form."""
        def work():
            try:
                path = self._received(url)
                try:
                    data = form_data.read(path)
                finally:
                    path.unlink(missing_ok=True)
                if isinstance(data, series.Table):
                    with self.marks.lock:
                        answers = form_data.read_answers(self.marks.document)
                    down = form_data.standing(data, answers)
                    if down is None:
                        name = series.name_column(data)
                        rows = [row[name] or f"{data.number(i)}" for i, row in enumerate(data.rows[:SHOWN_ROWS])]
                        self._bring = data
                        self._in_screen.emit(lambda: self.rowsFound.emit(rows))
                        return
                    data = down
                self._in_screen.emit(lambda: self._put(data))
            except (form_data.DataError, series.TableError) as error:
                print(f"No se pudieron traer los datos: {error}", flush=True)
                why = "empty" if str(error) in (form_data.NO_DATA, series.EMPTY) else "file"
                self._in_screen.emit(lambda: self.failed.emit(why))
            except Exception as error:  # a file made in a way nobody thought of
                print(f"No se pudieron traer los datos: {error!r}", flush=True)
                self._in_screen.emit(lambda: self.failed.emit("file"))
        self._apart.submit(work)

    @Slot(int)
    def bringRow(self, row):
        if self._bring is not None and 0 <= row < len(self._bring.rows):
            self._put(form_data.from_row(self._bring, row))
        self._bring = None

    def _put(self, data):
        with self.marks.lock:
            what = form_data.bring(form_data.read_answers(self.marks.document), data)
        if what.order is not None and not self.marks._do(what.order):
            self.failed.emit("other")
            return
        print(f"Datos traídos: {what.changed} campos, {what.same} iguales, {len(what.unknown)} sin sitio", flush=True)
        self.brought.emit({"changed": what.changed, "same": what.same, "unknown": list(what.unknown),
                           "problems": [{"why": why, "field": name, "value": value} for why, name, value in what.problems]})

    # ---- In series. ----
    @Slot(str)
    def openTable(self, url):
        def work():
            try:
                path = self._received(url)
                try:
                    table = series.read_table(path)
                finally:
                    path.unlink(missing_ok=True)
                template = series.with_columns(series.look(self._copy()), table)
            except Exception as error:  # not a table, or damaged: said
                print(f"No se pudo leer la tabla: {error!r}", flush=True)
                self._in_screen.emit(lambda: self.failed.emit("file"))
                return
            shown = Path(QFileInfo(url).fileName() or "").stem
            self._in_screen.emit(lambda: self._opened(table, template, shown))
        self._apart.submit(work)

    def _copy(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        with self.reader.lock:
            try:
                return Source(Path(write_copy(self.reader.document, self.folder / "modelo.pdf", self.reader.password)),
                              self.reader.password or None)
            finally:
                self.reader._go_on()

    def _opened(self, table, template, _shown):
        self._table, self._template = table, template
        self._columns = series.guess(template, table)
        self._name = series.name_column(table)
        print(f"Tabla: {len(table.rows)} filas, {len(table.columns)} columnas, {len(template.places)} sitios", flush=True)
        self.tableChanged.emit()

    @Property(bool, notify=tableChanged)
    def hasTable(self):
        return self._table is not None

    @Property(int, notify=tableChanged)
    def rowCount(self):
        return len(self._table.rows) if self._table else 0

    @Property("QStringList", notify=tableChanged)
    def columns(self):
        return list(self._table.columns) if self._table else []

    @Property("QVariantList", notify=tableChanged)
    def places(self):
        """Where data can go: [{"id", "name", "page", "column" (-1: nothing), "example"}]."""
        if not self._table:
            return []
        first = self._table.rows[0]
        found = []
        for place in self._template.places:
            column = self._columns.get(place.id, -1)
            found.append({"id": place.id, "name": place.shown_name, "page": place.page + 1, "column": column,
                          "example": first[column] if column >= 0 else ""})
        return found

    @Property(int, notify=tableChanged)
    def nameColumn(self):
        return self._name if self._table else -1

    @Slot(str, int)
    def setColumn(self, place, column):
        self._columns[place] = column
        self.tableChanged.emit()

    @Slot(int)
    def setNameColumn(self, column):
        self._name = column
        self.tableChanged.emit()

    @Property(int, notify=workChanged)
    def done(self):
        return self._done

    @Property(int, notify=workChanged)
    def total(self):
        """0: nothing is being made."""
        return self._total

    def _progress(self, done, total):
        self._done, self._total = done, total
        self.workChanged.emit()

    @Slot(bool, bool)
    def make(self, together, flatten):
        """One PDF for each row or, ``together``, all of them in one."""
        if self._total or self._table is None:
            return
        self._stop = False
        self._progress(0, len(self._table.rows))
        places = self._template.places
        plan = series.Plan(places, tuple(self._columns.get(place.id, -1) for place in places), str(self.folder / "serie"),
                           self.reader.name or "", self._name, flatten, together)
        self._apart.submit(self._make, self._table, plan)

    def _make(self, table, plan):
        started = time.perf_counter()

        class Stopped(Exception):
            pass

        def told(done, total):
            if self._stop:
                raise Stopped
            self._in_screen.emit(lambda: self._progress(done, total))
            time.sleep(0)

        out = None
        folder = Path(plan.folder)
        try:
            shutil.rmtree(folder, ignore_errors=True)
            report = series.fill(self._copy(), table, plan, told)
            if report.written:
                if plan.together:
                    result = report.together
                else:
                    result = self.folder / f"{plan.stem or 'Todos'}.zip"
                    with zipfile.ZipFile(result, "w", zipfile.ZIP_STORED) as pack:  # (a PDF is packed already)
                        for one in report.written:
                            pack.write(one, one.name)
                self._result = result
            out = {"written": len(report.written), "leftOut": report.left_out, "together": plan.together,
                   "problems": [{"why": p.what, "row": p.label, "field": p.place, "value": p.value} for p in report.problems]}
        except Stopped:
            print("Serie: parada", flush=True)
        except (CombineError, SaveError, OSError) as error:
            print(f"No se pudo hacer la serie: {error}", flush=True)
            self._in_screen.emit(lambda: self.failed.emit("other"))
        except Exception as error:  # said, never a dead screen
            print(f"No se pudo hacer la serie: {error!r}", flush=True)
            self._in_screen.emit(lambda: self.failed.emit("other"))
        if out:
            print(f"Serie: {out['written']} copias en {time.perf_counter() - started:.2f} s", flush=True)

        def over():
            self._progress(0, 0)
            if out:
                self.made.emit(out)
        self._in_screen.emit(over)

    @Slot()
    def stop(self):
        self._stop = True

    @Property(str, notify=workChanged)
    def resultName(self):
        return Path(self._result).name

    @Slot(result=bool)
    def shareResult(self):
        def lent(target):
            shutil.copyfile(self._result, target)
            return target
        return self.reader._lend(self.resultName, lent)

    @Slot(str, result=bool)
    def saveResult(self, url):
        try:
            return self.reader._write_out(url, Path(self._result).read_bytes())
        except OSError as error:
            print(f"No se pudo guardar la serie: {error}", flush=True)
            return False

    @Slot()
    def forget(self):
        """People's data: nothing of it stays once it is not needed."""
        self._stop = True
        self._table = self._bring = None
        self.tableChanged.emit()
        self._apart.submit(self._clean)

    def _clean(self):
        with contextlib.suppress(OSError):
            shutil.rmtree(self.folder)

    def close(self):
        self._stop = True
        self._apart.submit(self._clean)
        self._apart.shutdown(wait=False)
