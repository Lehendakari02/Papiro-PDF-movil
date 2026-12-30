"""Preparar para enviar: a copy of the PDF, ready to go to somebody.

What was filled in and written becomes part of the page, the hidden data go,
it takes less space, and it may ask for a password. All of it is the desktop
program's (``app.core.prepare_send``, ``compress`` and ``protection``). Here:
one after another over a copy, apart from the screen. The open PDF never
changes.
"""

import contextlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import compress, prepare_send, protection
from app.core.combine import CombineError, Source
from app.core.saving import SaveError, write_copy

SETTING = "enviar/opciones"
AS_IT_IS, LIGHTER = 0, -1  # else, the most megabytes it may take


class Sending(QObject):
    foundChanged = Signal()
    busyChanged = Signal()
    ready = Signal("QVariantMap")   # the copy is made: how it went
    failed = Signal(str)            # "password", "form", "protected" or "other"
    _seen = Signal(int, object)
    _over = Signal(int, object, str)

    def __init__(self, reader, folder):
        super().__init__()
        self.reader = reader
        self.folder = Path(folder)
        self._found = {}
        self._busy = False
        self._asked = 0
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="enviar")
        self._seen.connect(self._looked)
        self._over.connect(self._finished)

    @Property("QVariantMap", notify=foundChanged)
    def found(self):
        """What the document has: {} until it is known."""
        return self._found

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, constant=True)
    def result(self):
        return str(self.folder / "lista.pdf")

    @Slot(result="QVariantMap")
    def options(self):
        """As they were last time (never the password)."""
        with contextlib.suppress(ValueError, TypeError):
            return dict(json.loads(self.reader.settings.value(SETTING, "{}") or "{}"))
        return {}

    @Slot()
    def look(self):
        self._asked += 1
        self._found = {}
        self.foundChanged.emit()
        self._apart.submit(self._look, self._asked)

    def _copy(self):
        """The PDF as it is now, with what is not saved yet."""
        self.folder.mkdir(parents=True, exist_ok=True)
        with self.reader.lock:
            try:
                return Source(Path(write_copy(self.reader.document, self.folder / "base.pdf", self.reader.password)).replace(self.folder / "base.pdf"),
                              self.reader.password or None)
            finally:
                self.reader._go_on()

    def _look(self, asked):
        found = {}
        try:
            seen = prepare_send.look(self._copy())
            found = {"size": seen.size, "fields": seen.fields, "annotations": seen.annotations,
                     "attachments": seen.attachments, "hidden": len(seen.hidden) + (seen.old_versions > 0),
                     "signed": seen.signed, "dynamic": seen.xfa == "dynamic", "protection": seen.protection}
        except (CombineError, SaveError, OSError) as error:
            print(f"No se pudo mirar la copia: {error}", flush=True)
        self._seen.emit(asked, found)

    def _looked(self, asked, found):
        if asked != self._asked:
            return
        self._found = found
        self.foundChanged.emit()
        if not found:
            self.failed.emit("other")

    @Slot("QVariantMap", str, "QVariantList")
    def prepare(self, wanted, password, forbidden):
        """``wanted``: {"form", "notes", "hidden", "attachments", "pdfa": bool, "weight": int}. With a
        ``password``, it is needed to open the copy or, with ``forbidden``
        things, only to be allowed them."""
        if self._busy:
            return
        wanted = {key: int(value) if key == "weight" else bool(value) for key, value in dict(wanted).items()}
        self.reader.settings.setValue(SETTING, json.dumps(wanted))
        self._set_busy(True)
        self._asked += 1
        self._apart.submit(self._make, self._asked, wanted, password, [str(one) for one in forbidden])

    def _make(self, asked, wanted, password, forbidden):
        started = time.perf_counter()
        ready, light, locked = (self.folder / name for name in ("lista.pdf", "ligera.pdf", "cerrada.pdf"))
        done, error = None, ""
        try:
            weight = wanted.get("weight", AS_IT_IS)
            source = self._copy()
            report = prepare_send.prepare(source, ready, prepare_send.Options(
                flatten_form=wanted.get("form", False), flatten_annotations=wanted.get("notes", False),
                hidden_data=wanted.get("hidden", False), attachments=wanted.get("attachments", False),
                max_size=weight * 1_000_000 if weight > 0 else None, pdfa=wanted.get("pdfa", False)))
            if weight == LIGHTER:
                with contextlib.suppress(compress.NotSmaller):  # as light as it can be
                    compress.compress(Source(ready), light, compress.STRONG)
                    light.replace(ready)
            if password:
                if forbidden:
                    protection.restrict(Source(ready), locked, password, forbidden)
                else:
                    protection.protect(Source(ready), locked, password)
                locked.replace(ready)
            pdfa = report.pdfa
            done = {"before": report.before, "after": ready.stat().st_size, "over": report.over_limit,
                    "openFreely": report.password_removed and not password,
                    "pdfa": bool(pdfa and not pdfa.missing_fonts),
                    "missing": ", ".join(pdfa.missing_fonts) if pdfa else ""}
        except prepare_send.DynamicXfa:
            error = "form"
        except (prepare_send.ProtectedPdfa, protection.ProtectionError) as problem:
            print(f"No se pudo preparar: {problem}", flush=True)
            error = "protected"
        except Exception as problem:  # a document made in a way nobody thought of: said, never a dead screen
            print(f"No se pudo preparar: {problem!r}", flush=True)
            error = "other"
        finally:
            for rest in (self.folder / "base.pdf", light, locked):
                with contextlib.suppress(OSError):
                    rest.unlink(missing_ok=True)
        if done:
            print(f"Copia lista: de {done['before']} a {done['after']} bytes en {time.perf_counter() - started:.2f} s", flush=True)
        self._over.emit(asked, done, error)

    def _finished(self, _asked, done, error):
        self._set_busy(False)
        if error:
            self.failed.emit(error)
        else:
            self.ready.emit(done)

    def _set_busy(self, busy):
        self._busy = busy
        self.busyChanged.emit()

    @Property(str, notify=foundChanged)
    def name(self):
        """One every web portal takes."""
        return prepare_send.portal_name(self.reader.name or "documento") + ".pdf"

    @Slot(str, result=bool)
    def save(self, url):
        try:
            return self.reader._write_out(url, Path(self.result).read_bytes())
        except OSError as error:
            print(f"No se pudo guardar la copia: {error}", flush=True)
            return False

    @Slot(result=bool)
    def share(self):
        def lent(target):
            target.write_bytes(Path(self.result).read_bytes())
            return target
        return self.reader._lend(self.name, lent)

    @Slot()
    def forget(self):
        """Nothing of the copy stays in the phone once it is not wanted."""
        self._asked += 1
        self._apart.submit(self._clean)

    def _clean(self):
        for old in self.folder.glob("*.pdf"):
            with contextlib.suppress(OSError):
                old.unlink()

    def close(self):
        self.forget()
        self._apart.shutdown(wait=False)
