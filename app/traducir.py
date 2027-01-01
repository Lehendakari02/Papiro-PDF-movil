"""Traducir: the page being read, or what is selected, in another language.

The work is the desktop program's (``app.core.translation``): its languages,
downloaded once from Papiro's page when they are asked for, and the way of
cutting a text in sentences. Nothing of the PDF leaves the phone. What
changes is the engine: Python's packages of CTranslate2 and SentencePiece do
not exist for Android, so the same two are in one library of ours
(android/traducir/), called with ctypes: the screen goes on meanwhile.
"""

import contextlib
import ctypes
import os
import sys
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from ctypes import POINTER, byref, c_char_p, c_int, c_void_p, string_at
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import i18n, translation
from app.core.reading import reading_text

LIBRARY = "libpapiro_traducir.so"
KEPT = 60                # pages kept translated, to go back to them at once
translation.BATCH = 4    # sentences at a time: a phone is slower, and stopping has to answer
FORGET_AFTER = 60_000    # closed this long (ms): the models leave the memory


def _library():
    """Ours: with the app's Python in the phone; where PAPIRO_TRADUCIR says, in the tests."""
    told = os.environ.get("PAPIRO_TRADUCIR")
    lib = ctypes.CDLL(told or next((str(Path(p) / LIBRARY) for p in sys.path if (Path(p) / LIBRARY).is_file()), LIBRARY))
    errors = POINTER(c_void_p)
    for name, result, arguments in (
        ("papiro_open", c_void_p, (c_char_p, c_int, errors)),
        ("papiro_translate", c_void_p, (c_void_p, c_char_p, c_char_p, c_int, errors)),
        ("papiro_free", None, (c_void_p,)),
        ("papiro_close", None, (c_void_p,)),
    ):
        function = getattr(lib, name)
        function.restype, function.argtypes = result, arguments
    return lib


def download(folder, model, progress, cancelled):
    """From Papiro's page, trusting whom the phone trusts: Python knows no authorities on Android."""
    import novedad

    translation.download(folder, model, progress, cancelled, novedad.Connection())


class Engine:
    """One model in memory: ``translation.Engine``, with our library."""

    lib = None

    def __init__(self, folder):
        self.handle = None
        try:
            if Engine.lib is None:
                Engine.lib = _library()
        except (OSError, AttributeError) as error:
            raise translation.TranslationError(f"the translation engine is missing: {error}") from error
        why = c_void_p()
        self.handle = self.lib.papiro_open(os.fsencode(folder), translation._threads(), byref(why))
        if not self.handle:
            raise translation.TranslationError(f"the model in {Path(folder).name} cannot be used: {self._taken(why)}")

    def _taken(self, pointer):
        try:
            return string_at(pointer).decode("utf-8", "replace") if pointer else ""
        finally:
            self.lib.papiro_free(pointer)

    def translate(self, sentences, prefix=""):
        if not sentences:
            return []
        lines = "\n".join(" ".join(sentence.replace("\0", " ").split()) for sentence in sentences)
        why = c_void_p()
        said = self.lib.papiro_translate(self.handle, lines.encode("utf-8", "replace"), prefix.encode(),
                                         translation.Engine.BEAM, byref(why))
        if not said:
            raise translation.TranslationError(f"the model could not translate: {self._taken(why)}")
        out = self._taken(said).split("\n")[:-1]
        if len(out) != len(sentences):
            raise translation.TranslationError("the model did not give every sentence")
        return [translation._tidy(sentence) for sentence in out]

    def __del__(self):
        if self.handle:
            self.lib.papiro_close(self.handle)
            self.handle = None


class Translating(QObject):
    changed = Signal()
    keptChanged = Signal()
    _over = Signal(int, str, dict)
    _step = Signal(int, str, int)

    def __init__(self, reader, folder):
        super().__init__()
        self.reader = reader
        self.folder = Path(folder)
        self.translator = translation.Translator(self.folder, Engine)
        self.download = download  # (the tests give another)
        self._state, self._percent, self._missing = "", 0, []
        self._asked = None          # (page, None) or (None, words selected)
        self._found = ""            # the language the text is in
        self._page = 0
        self._sure = ""             # the one of this PDF, for a few words that do not tell
        self._text = ""
        self._done = OrderedDict()
        self._job = 0
        self._cancel = threading.Event()
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="traducir")
        self._over.connect(self._finished)
        self._step.connect(self._stepped)
        self._rest = QTimer(self, singleShot=True, interval=FORGET_AFTER)
        self._rest.timeout.connect(self._forget)
        # The PDF changed: what was translated may not be what it says now.
        reader.marks.pagesChanged.connect(self._other)
        reader.marks.pageChanged.connect(self._other)
        self._apart.submit(translation.tidy_downloads, self.folder)

    # ---- the languages ----
    @Property("QVariantList", constant=True)
    def languages(self):
        """[code, name], in the order they are offered."""
        return [[code, i18n.tr(name)] for code, name in translation.LANGUAGES.items()]

    def _get_source(self):
        code = str(self.reader.settings.value(translation.SOURCE_SETTING, "") or "")
        return code if code in translation.LANGUAGES else ""

    def _get_target(self):
        code = str(self.reader.settings.value(translation.TARGET_SETTING, "") or "")
        return code if code in translation.LANGUAGES else translation.default_target(i18n.language())

    source = Property(str, _get_source, notify=changed)  # "": found out
    target = Property(str, _get_target, notify=changed)

    @Slot(str, str)
    def choose(self, source, target):
        self.reader.settings.setValue(translation.SOURCE_SETTING, source)
        self.reader.settings.setValue(translation.TARGET_SETTING, target)
        self.changed.emit()
        self.again()

    @Slot(str, str, result=int)
    def toDownload(self, source, target):
        """The megabytes that going from one to the other needs; 0: they are here; -1: there is no way."""
        models = translation.route(source, target)
        if models is None:
            return -1
        size = translation.download_size(translation.missing_models(self.folder, models))
        return max(1, round(size / 1e6)) if size else 0

    @Property("QVariantList", notify=keptChanged)
    def kept(self):
        """What is downloaded: [{"name", "from", "to", "megabytes"}]."""
        return [{"name": model.name, "from": i18n.tr(translation.LANGUAGES[model.source]),
                 "to": i18n.tr(translation.LANGUAGES[model.target]), "megabytes": max(1, round(size / 1e6))}
                for model, size in translation.installed(self.folder)]

    @Slot(str)
    def remove(self, name):
        for model in translation.MODELS.values():
            if model.name == name:
                self.translator.forget()
                translation.remove(self.folder, model)
        print(f"Traducir: quitado {name}", flush=True)
        self.keptChanged.emit()
        if self._state == "falta":
            self.again()

    # ---- what is going on ----
    # "", leyendo, traduciendo, hecho, falta (a download), bajando, sin-red, parado,
    # sin-texto, sin-idioma, igual, imposible or fallo.
    @Property(str, notify=changed)
    def state(self):
        return self._state

    @Property(int, notify=changed)
    def percent(self):
        return self._percent

    @Property(str, notify=changed)
    def text(self):
        return self._text

    @Property(str, notify=changed)
    def found(self):
        """The language the text is in, chosen or found out."""
        return self._found

    @Property(int, notify=changed)
    def megabytes(self):
        return max(1, round(translation.download_size(self._missing) / 1e6)) if self._missing else 0

    def _tell(self, state, percent=0, text=""):
        if state != self._state:
            print(f"Traducir: {state}", flush=True)
        self._state, self._percent, self._text = state, percent, text
        self.changed.emit()

    @Slot(int)
    def page(self, page):
        self._begin((page, None))

    @Slot(str, int)
    def words(self, text, page):
        """What is selected, and the page it is on: a few words do not tell their language."""
        self._page = page
        self._begin((None, text))

    @Slot()
    def again(self):
        if self._asked is not None:
            self._begin(self._asked)

    def _begin(self, asked):
        self._rest.stop()
        self._cancel.set()
        self._cancel = threading.Event()
        self._job += 1
        self._asked = asked
        source, target = self._get_source(), self._get_target()
        kept = self._done.get((asked, source, target))
        if kept is not None:
            self._done.move_to_end((asked, source, target))
            self._found = kept[0]
            self._tell("hecho", 100, kept[1])
            return
        self._tell("leyendo")
        self._apart.submit(self._work, self._job, asked, source, target, self._cancel)

    def _work(self, job, asked, source, target, cancel):
        if cancel.is_set():
            return
        started = time.perf_counter()
        told = {"asked": asked, "source": source, "target": target}
        try:
            text = asked[1] if asked[0] is None else self._words_of(asked[0])
            if not translation.has_words(text):
                self._over.emit(job, "sin-texto", told)
                return
            found = source or translation.detect_language(text)
            if not found and asked[0] is None:  # a few words: as the page they are on
                found = self._sure or translation.detect_language(self._words_of(self._page))
            if not found:
                self._over.emit(job, "sin-idioma", told)
                return
            told["found"] = found
            models = translation.route(found, target)
            if found == target or models is None:
                self._over.emit(job, "igual" if found == target else "imposible", told)
                return
            told["missing"] = translation.missing_models(self.folder, models)
            if told["missing"]:
                self._over.emit(job, "falta", told)
                return
            told["text"] = self.translator.translate(
                text, found, target, cancelled=cancel.is_set,
                progress=lambda done, total: self._step.emit(job, "traduciendo", 100 * done // max(1, total)))
        except translation.TranslationCancelled:
            self._over.emit(job, "parado", told)
        except Exception as error:  # said, never a dead screen
            print(f"Traducir: {error!r}", flush=True)
            self._over.emit(job, "fallo", told)
        else:
            print(f"Traducido: {len(text)} letras, {found} a {target}, en {time.perf_counter() - started:.2f} s", flush=True)
            self._over.emit(job, "hecho", told)

    def _words_of(self, page):
        return reading_text(self.reader.marks._text(page)).text

    def _stepped(self, job, state, percent):
        if job == self._job:
            self._tell(state, percent)

    def _finished(self, job, state, told):
        if state == "hecho":  # kept even if another was asked for meanwhile
            self._done[(told["asked"], told["source"], told["target"])] = (told["found"], told["text"])
            while len(self._done) > KEPT:
                self._done.popitem(last=False)
        if job != self._job:
            return
        self._found = told.get("found", "")
        if self._found and told["asked"][0] is not None:
            self._sure = self._found
        self._missing = told.get("missing", [])
        self._tell(state, 100, told.get("text", ""))

    @Slot()
    def stop(self):
        self._cancel.set()
        if self._state in ("leyendo", "traduciendo"):  # said at once; the sentences begun end by themselves
            self._job += 1
            self._tell("parado")

    # ---- downloading a language ----
    @Slot()
    def fetch(self):
        if not self._missing or self._state == "bajando":
            return
        self._cancel = threading.Event()
        self._job += 1
        self._tell("bajando")
        self._apart.submit(self._fetch, self._job, self._asked, list(self._missing), self._cancel)

    def _fetch(self, job, asked, missing, cancel):
        total, before, last = translation.download_size(missing), 0, -1

        def step(received, _size):
            nonlocal last
            percent = 100 * (before + received) // max(1, total)
            if percent != last:
                last = percent
                self._step.emit(job, "bajando", percent)

        told = {"asked": asked, "missing": missing}
        try:
            for model in missing:
                self.download(self.folder, model, step, cancel.is_set)
                before += model.size
        except translation.TranslationCancelled:
            self._over.emit(job, "falta", told | {"found": self._found})
        except Exception as error:  # no network, no room…
            print(f"Traducir: {error!r}", flush=True)
            self._over.emit(job, "sin-red", told | {"found": self._found})
        else:
            print("Idioma descargado", flush=True)
            self._step.emit(job, "leyendo", 100)
            self.keptChanged.emit()
            if job == self._job:
                self._apart.submit(self._work, job, asked, self._get_source(), self._get_target(), cancel)

    # ---- the rest ----
    @Slot()
    def copy(self):
        QGuiApplication.clipboard().setText(self._text)
        print("Copiado", flush=True)

    @Slot()
    def rest(self):
        """The panel closed: nothing goes on, and soon the memory is given back."""
        self._cancel.set()
        self._job += 1
        self._asked = None
        self._tell("")
        self._rest.start()

    def _forget(self):
        self._apart.submit(self.translator.forget)

    def _other(self, changed):
        pages = changed if isinstance(changed, int) else None
        for key in [k for k in self._done if pages is None or k[0][0] in (None, pages)]:
            del self._done[key]

    def close(self):
        """Another PDF takes over."""
        self._cancel.set()
        self._job += 1
        self._rest.stop()
        with contextlib.suppress(RuntimeError):
            self._apart.submit(self.translator.forget)
        self._apart.shutdown(wait=False)
