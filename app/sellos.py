"""The stamps of one's own: «Recibido» with its number, stamps with words and
stamps made of a picture (the seal of a company, a logo).

Everything about them is of the desktop program (``app.core.stamps``) and is
kept as there. They go on the page as the signature does (app/rellenar.py),
which asks here for the picture.
"""

import contextlib
import json
import threading
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import my_signature, stamps

RECEIVED = "recibido"
WORDS = "propio:"    # and which one
PICTURE = "imagen:"  # and its file


class Stamps(QObject):
    changed = Signal()
    added = Signal(bool)  # a picture was read: kept or not
    _read = Signal(object, str)

    def __init__(self, settings, folder, photo):
        super().__init__()
        self.settings = settings
        self.folder = Path(folder)
        self._photo = photo  # what reads the photos Qt does not know
        self._title = "RECIBIDO"
        self._now = None     # the «Recibido» in hand: when it was made
        self._read.connect(self._keep_picture)

    def _get(self, key, default):
        with contextlib.suppress(ValueError, TypeError):
            return json.loads(self.settings.value(key, "") or "null") or default
        return default

    def _set(self, key, value):
        self.settings.setValue(key, json.dumps(value, ensure_ascii=False))
        self.settings.sync()
        self.changed.emit()

    def _words(self):
        return stamps.own_stamps(self._get(stamps.OWN_SETTING, []))

    def _pictures(self):
        return stamps.picture_stamps(self._get(stamps.PICTURES_SETTING, []))

    def _received(self):
        return stamps.Received.from_setting(self._get(stamps.RECEIVED_SETTING, {}))

    # ---- What the menu shows. ----
    @Property("QVariantList", notify=changed)
    def own(self):
        """[{"kind", "name"}], those with words first."""
        return ([{"kind": f"{WORDS}{n}", "name": " ".join(one.words.splitlines())} for n, one in enumerate(self._words())]
                + [{"kind": PICTURE + file, "name": name} for name, file in self._pictures()])

    @Property("QVariantMap", notify=changed)
    def received(self):
        kept, now = self._received(), datetime.now()
        return {"numbered": kept.numbered, "time": kept.with_time, "yearly": kept.yearly, "heading": kept.heading,
                "next": kept.number_now(now), "shown": kept.entry_text(kept.number_now(now), now)}

    @Slot("QVariantMap")
    def setReceived(self, how):
        kept, now = self._received(), datetime.now()
        following = how.get("next", kept.number_now(now))
        # (Through the desktop's own reader, which cleans what is written.)
        made = replace(kept, numbered=bool(how.get("numbered", kept.numbered)), with_time=bool(how.get("time", kept.with_time)),
                       yearly=bool(how.get("yearly", kept.yearly)), heading=str(how.get("heading", kept.heading)),
                       next_number=int(following), year=now.year)
        self._set(stamps.RECEIVED_SETTING, stamps.Received.from_setting(made.to_setting()).to_setting())

    @Slot(str, str, bool, result=bool)
    def addWords(self, words, color, dated):
        new = stamps.own_stamp(words, color, dated)
        kept = self._words()
        if not new.words or new in kept:
            return False
        self._set(stamps.OWN_SETTING, [one.to_setting() for one in [*kept, new][-stamps.MOST_OWN:]])
        return True

    @Slot(str, str)
    def addPicture(self, url, name):
        """A photo of a seal, or a logo: its paper goes. Apart; ``added`` tells."""
        def read():
            import imagenes
            png = None
            try:
                data = imagenes.bytes_of(url)
                if data:
                    data = imagenes.ready(data) or self._photo(data)
                if data:
                    png = stamps.clean_picture(data)
            except (my_signature.SignatureError, OSError, MemoryError) as error:
                print(f"No se puede hacer el sello: {error}", flush=True)
            self._read.emit(png, name)
        threading.Thread(target=read, daemon=True).start()

    def _keep_picture(self, png, name):
        done = False
        if png:
            with contextlib.suppress(OSError, ValueError):
                self._set(stamps.PICTURES_SETTING, stamps.add_picture_stamp(
                    self.folder, self._get(stamps.PICTURES_SETTING, []), name, png))
                done = True
        print(f"Sello con imagen: {'guardado' if done else 'no se pudo'}", flush=True)
        self.added.emit(done)

    @Slot(str)
    def remove(self, kind):
        if kind.startswith(WORDS):
            which = int(kind[len(WORDS):])
            self._set(stamps.OWN_SETTING, [one.to_setting() for n, one in enumerate(self._words()) if n != which])
        elif kind.startswith(PICTURE):
            self._set(stamps.PICTURES_SETTING, stamps.forget_picture_stamp(
                self.folder, self._get(stamps.PICTURES_SETTING, []), kind[len(PICTURE):]))

    # ---- What goes on the page. ----
    def made(self, kind, fresh=False):
        """(its picture, its width in points, what it says), or None."""
        if kind == RECEIVED:
            if fresh or self._now is None:
                self._now = datetime.now()
            kept = self._received()
            lines = stamps.received_lines(kept, self._now, self._title)
            png = stamps.received_picture(lines, 1 if kept.heading else 0)
            return png, my_signature.size_of(png)[0] / stamps.RECEIVED_ZOOM, " ".join(lines)
        if kind.startswith(WORDS):
            kept, which = self._words(), int(kind[len(WORDS):])
            if which >= len(kept):
                return None
            png, words = stamps.own_picture(kept[which])
            return png, my_signature.size_of(png)[0] / stamps.RECEIVED_ZOOM, words
        if kind.startswith(PICTURE):
            png = stamps.load_picture(self.folder, kind[len(PICTURE):])
            name = next((name for name, file in self._pictures() if file == kind[len(PICTURE):]), "")
            return (png, stamps.PICTURE_WIDTH, name) if png else None
        return None

    def was_put(self, kind):
        """«Recibido» is on a page: its number is given."""
        if kind == RECEIVED and self._received().numbered:
            self._set(stamps.RECEIVED_SETTING, self._received().given(self._now or datetime.now()).to_setting())
        self._now = None

    @Slot(str, str, result=str)
    def picture(self, kind, title):
        """The address of its picture, to see it in hand or in the menu.
        ``title``: «RECIBIDO» in the language of the app."""
        self._title = title
        made = self.made(kind, fresh=True)
        if made is None:
            return ""
        self.folder.mkdir(parents=True, exist_ok=True)
        seen = self.folder / ("ver-" + "".join(c if c.isalnum() else "-" for c in kind) + ".png")
        seen.write_bytes(made[0])
        return f"{QUrl.fromLocalFile(str(seen)).toString()}?{time.monotonic_ns()}"
