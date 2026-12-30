"""Reading in other ways: aloud, only the text, how many words it has, its layers.

What is read, and in what order, is worked out by the desktop program
(``app.core.read_aloud``: columns, headers and page numbers sorted out), in a
thread apart: the screen never waits. The voices are the phone's (app/voces.py).
"""

import contextlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QLocale, QObject, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import layers, read_aloud, voices, word_count
from app.core.drawing import MARKUP_KINDS, page_drawings
from app.core.reading import reading_text
from app.core.read_aloud import Place, Script
from app.core.selection import selection_rects
from app.core.speaking import FAILED, FINISHED, VOICES, WORD, Speaker
from app.core.translation import detect_language

OFF, WAITING, READING, PAUSED = "", "espera", "lee", "pausa"
KEPT_PAGES = 90  # letters kept: «Solo el texto» shows many pages at once


def make_engine(folder):
    if "ANDROID_PRIVATE" not in os.environ:
        return voices.make_engine()
    from voces import AndroidVoices
    return AndroidVoices(folder)


class Reading(QObject):
    stateChanged = Signal()
    voiceChanged = Signal()
    # Where the voice is: page, paragraph, the sentence (from, to) of its text,
    # and what to paint: {page: [[x0, y0, x1, y1]…]} of the sentence and of the word.
    placeChanged = Signal(int, int, int, int, "QVariantMap")
    wordChanged = Signal("QVariantMap")
    # Something to say: "sin-texto", "sin-voces", "otro-idioma", "fin", "fallo".
    noted = Signal(str, str)
    placeFound = Signal(int, int)             # …the paragraph to begin with
    textReady = Signal(int, "QVariantList")   # «Solo el texto»: a page's paragraphs
    marksReady = Signal(int, "QVariantList")  # …what is marked in each one
    counted = Signal(str, "QVariantMap")      # "seleccion", "pagina" or "documento"
    _told = Signal(str, int, object)
    _found = Signal(int, object)

    def __init__(self, reader, folder, engine=None):
        super().__init__()
        self.reader = reader
        self.marks = reader.marks
        self.settings = reader.settings
        self.folder = Path(folder)
        self._state = OFF
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="leer")
        self._script = None      # only used in the thread apart
        self._speaker = Speaker(self._told.emit, engine or (lambda: make_engine(self.folder)))
        self._voices = None      # None: not listed yet
        self._voice = None
        self._language = None    # of the document
        self._now = None         # what is being read: _Said
        self._asked = 0          # number of the place asked for: older answers are dropped
        self._ticket = 0
        self._start = 0          # where in the paragraph the voice began this time
        self._word = 0           # …and the word it is in
        self._stale = False      # paused, and it must begin again (another voice, or a call)
        self._shown = {}         # page -> its paragraphs, those on «Solo el texto»
        self._nearest = None     # the language already said to have no voice
        self._sentence = None
        self._counts = 0
        self._told.connect(self._voice_told)
        self._found.connect(self._go_on)
        self.marks.pagesChanged.connect(self._other_pages)
        self.marks.pageChanged.connect(self._other_text)

    # ---- the letters, in the thread apart ----
    def _paragraphs(self, page):
        marks = self.marks
        if self._script is None:
            with marks.lock:
                heights = [marks.document[n].rect.height for n in range(marks.document.page_count)]
            self._script = Script(len(heights), heights.__getitem__, KEPT_PAGES)
        for near in self._script.missing(page):
            self._script.give(near, marks._text(near))
        return self._script.paragraphs(page) or []

    def _forget(self):
        self._script = None

    def _other_pages(self, _places):
        self._shown = {}
        self._apart.submit(self._forget)
        self.stop()

    def _other_text(self, page):
        self._apart.submit(lambda: self._script and self._script.forget([page]))

    # ---- reading aloud ----
    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    def _set_state(self, state):
        if state != self._state:
            self._state = state
            awake(self.folder, state in (WAITING, READING))
            self.stateChanged.emit()

    @Slot(int, float)
    def start(self, page, top):
        """From the first line seen: the page, and how far down it (0 to 1)."""
        self._nearest = None
        self._ask(lambda: self._seen(page, top))
        if self._voices is None:
            self._speaker.want_voices()

    def _seen(self, page, top):
        self._paragraphs(page)
        with self.marks.lock:
            height = self.marks.document[page].rect.height
        return self._script.at_height(page, top * height) or Place(page + 1)

    @Slot(int, float, float, result=bool)
    def startAt(self, page, fx, fy):
        """From the sentence touched. False: there is no text there."""
        word = self.marks.wordAt(page, fx, fy)
        if not word:
            return False

        def touched():
            self._paragraphs(page)
            return self._script.at_letter(page, word["start"]) or Place(page)
        self._ask(touched)
        return True

    @Slot(int, int)
    def startParagraph(self, page, paragraph):
        """From a paragraph of «Solo el texto»."""
        self._ask(lambda: Place(page, paragraph))

    @Slot(int)
    def step(self, way):
        """The next paragraph (1), or this one again and then the one before (-1)."""
        if self._now is None:
            return
        place, begun = self._now.place, self._word > 40
        if way > 0:
            self._ask(lambda: Place(place.page, place.paragraph + 1))
        elif begun:
            self._ask(lambda: Place(place.page, place.paragraph))
        else:
            self._ask(lambda: self._before(place))

    def _before(self, place):
        if place.paragraph > 0:
            return Place(place.page, place.paragraph - 1)
        for page in range(place.page - 1, -1, -1):
            found = self._paragraphs(page)
            if found:
                return Place(page, len(found) - 1)
        return Place(place.page)

    def _ask(self, where):
        """Looks for what to read, apart; ``_go_on`` says it."""
        self._asked += 1
        self._speaker.stop()
        self._ticket = 0
        self._set_state(WAITING)
        self._apart.submit(self._look, self._asked, where)

    def _look(self, number, where):
        said = None
        try:
            place = where()
            page, paragraph, offset = place.page, place.paragraph, place.offset
            count = self.marks.document.page_count
            while page < count and number == self._asked:
                found = self._paragraphs(page)
                if paragraph < len(found):
                    said = _Said(Place(page, paragraph, offset), found[paragraph], self)
                    if self._language is None:
                        self._language = detect_language(self._script.sample()) or ""
                    break
                page, paragraph, offset = page + 1, 0, 0
        except Exception as failure:  # a damaged page: said, never a dead screen
            print(f"Leer: {failure!r}", flush=True)
        self._found.emit(number, said)

    def _go_on(self, number, said):
        if number != self._asked or self._state == OFF:
            return
        if said is None:
            self.noted.emit("sin-texto" if self._now is None else "fin", "")
            self.stop()
            return
        self._now = said
        self._word = said.place.offset
        if self._voices is not None:
            self._say(self._word)

    def _say(self, start):
        now = self._now
        self._voice = self._voice_for(now.passage)
        if self._voice is None:
            self.noted.emit("sin-voces", "")
            self.stop()
            return
        stop = read_aloud.stretch(now.passage.text, start)
        self._start, self._word, self._stop_at = start, start, stop
        self._stale = False
        self._show(start, 0)
        text = read_aloud.spoken(now.passage.text)[start:stop]
        self._ticket = self._speaker.speak(text, self._voice, self.speed)
        self._set_state(READING)
        self.voiceChanged.emit()
        print(f"Voz: página {now.place.page + 1}, párrafo {now.place.paragraph + 1}, {self._voice.language}", flush=True)

    def _show(self, offset, length):
        now = self._now
        sentence = read_aloud.sentence_at(now.passage.text, offset)
        if (now, sentence) != self._sentence:
            self._sentence = (now, sentence)
            page = now.passage.place(offset)[0]
            self.placeChanged.emit(page if length else now.passage.place(sentence[0])[0],
                                   now.place.paragraph, *sentence, now.rects(*sentence))
        self.wordChanged.emit(now.rects(offset, offset + length) if length else {})

    def _voice_told(self, what, ticket, value):
        if what == VOICES:
            self._voices = list(value)
            print(f"Voces: {len(self._voices)}", flush=True)
            self.voiceChanged.emit()
            if self._now is not None and self._state == WAITING:
                self._say(self._word)
        elif what == FAILED and self._state != OFF and ticket in (0, self._ticket):
            print(f"Voz: {value}", flush=True)
            if type(value).__name__ == "Interrupted":
                self._stale = True
                self._set_state(PAUSED)
            else:
                self.noted.emit("sin-voces" if self._voices is None else "fallo", "")
                self.stop()
        elif ticket != self._ticket or self._now is None:
            return
        elif what == WORD:
            self._word = self._start + value[0]
            self._show(self._word, value[1])
        elif what == FINISHED:
            if self._stop_at < len(self._now.passage.text):
                self._say(self._stop_at)
            else:
                place = self._now.place
                self._ask(lambda: Place(place.page, place.paragraph + 1))

    @Slot()
    def playOrPause(self):
        if self._state == READING:
            self._speaker.pause()
            self._set_state(PAUSED)
        elif self._state == PAUSED:
            if self._stale:
                self._say(self._word)
            else:
                self._speaker.resume()
                self._set_state(READING)

    @Slot()
    def stop(self):
        if self._state == OFF:
            return
        self._asked += 1
        self._ticket = 0
        self._speaker.stop()
        self._now = self._sentence = None
        self._set_state(OFF)
        self.wordChanged.emit({})

    def close(self):
        """Another PDF takes over."""
        self.stop()
        awake(self.folder, False)
        self._speaker.close(0.5)
        self._apart.shutdown(wait=False, cancel_futures=True)

    # ---- the voice and its speed ----
    @Property("QVariantList", constant=True)
    def speeds(self):
        return list(read_aloud.SPEEDS)

    @Property(float, notify=voiceChanged)
    def speed(self):
        with contextlib.suppress(TypeError, ValueError):
            kept = float(self.settings.value(read_aloud.SPEED_SETTING, 1.0))
            if kept in read_aloud.SPEEDS:
                return kept
        return 1.0

    @Slot(float)
    def setSpeed(self, speed):
        self.settings.setValue(read_aloud.SPEED_SETTING, speed)
        self.voiceChanged.emit()
        self._again()

    def _chosen(self):
        try:
            kept = json.loads(self.settings.value(read_aloud.VOICES_SETTING, "{}"))
        except (TypeError, ValueError):
            return {}
        return kept if isinstance(kept, dict) else {}

    def _language_of(self, passage):
        if len(passage.text.split()) >= read_aloud.FEWEST_WORDS:
            own = detect_language(passage.text)
            if own and any(voice.base == own for voice in self._voices):
                return own
        return self._language or None

    def _voice_for(self, passage):
        language = self._language_of(passage)
        locale = QLocale.system().name().replace("_", "-")
        self._spoken = voices.base_of(language or locale)
        voice = voices.choose(self._voices, language, self._chosen(), locale)
        if voice and not voices.speaks(voice, language) and self._chosen().get(self._spoken) != voice.id \
                and self._nearest != language:  # said once, not at every paragraph
            self._nearest = language
            self.noted.emit("otro-idioma", _name(language))
        return voice

    @Property("QVariantList", notify=voiceChanged)
    def voiceList(self):
        """[id, language, country, whether it is the one reading], those of the text's language first."""
        spoken = getattr(self, "_spoken", "")
        found = sorted(self._voices or (), key=lambda v: (v.base != spoken, _name(v.base), v.language, -v.quality, v.name))
        now = self._voice.id if self._voice else ""
        return [[v.id, *_full_name(v.language), v.id == now] for v in found]

    @Slot(str)
    def chooseVoice(self, voice_id):
        kept = self._chosen()
        kept[getattr(self, "_spoken", "")] = voice_id
        self.settings.setValue(read_aloud.VOICES_SETTING, json.dumps(kept))
        self._again()
        self.voiceChanged.emit()

    def _again(self):
        """Another voice or speed: from the word it was in."""
        if self._now is None:
            return
        if self._state == READING:
            self._say(self._word)
        elif self._state == PAUSED:
            self._speaker.stop()
            self._ticket = 0
            self._stale = True

    @Slot(bool)
    def keepAwake(self, on):
        """The screen stays on while the page goes by itself."""
        awake(self.folder, on or self._state in (WAITING, READING))

    # ---- only the text ----
    @Slot(int, float)
    def wantPlace(self, page, top):
        """Which paragraph is the first seen, to open «Solo el texto» there."""
        self._apart.submit(self._find_place, page, top)

    def _find_place(self, page, top):
        place = Place(page)
        with contextlib.suppress(Exception):  # a damaged page: from its beginning
            place = self._seen(page, top)
        self.placeFound.emit(page, place.paragraph if place.page == page else 0)

    @Slot(str)
    def copyText(self, text):
        QGuiApplication.clipboard().setText(text)

    def _text_size(self):
        with contextlib.suppress(TypeError, ValueError):
            return max(14, min(48, int(self.settings.value("solo-texto/letra", 19))))
        return 19

    textSize = Property(int, _text_size, constant=True)

    def _text_serif(self):
        return str(self.settings.value("solo-texto/con-remates", "false")).lower() == "true"

    textSerif = Property(bool, _text_serif, constant=True)

    def _scroll_speed(self):
        with contextlib.suppress(TypeError, ValueError):
            return max(1, min(20, int(self.settings.value("auto_scroll_speed", 5))))
        return 5

    scrollSpeed = Property(int, _scroll_speed, constant=True)

    @Slot(str, "QVariant")
    def keep(self, name, value):
        """For the next time: the size of the letter, its kind, the speed."""
        self.settings.setValue(name, value)

    @Slot(int)
    def wantText(self, page):
        self._apart.submit(self._page_text, page)

    def _page_text(self, page):
        found = []
        try:
            passages = self._paragraphs(page)
            with self.marks.lock:
                height = self.marks.document[page].rect.height
            self._shown[page] = passages
            marked = self._marked(page, passages)
            for passage, its_marks in zip(passages, marked):
                its_page, letter = passage.place(0)
                top = self.marks._text(page).box(letter)[1] / height if its_page == page else 0.0
                found.append({"text": passage.text, "heading": passage.heading, "marks": its_marks, "top": max(0.0, min(1.0, top))})
        except Exception as failure:
            print(f"Solo el texto: {failure!r}", flush=True)
        self.textReady.emit(page, found)

    def _marked(self, page, passages):
        """What is marked in each paragraph: "from,to,kind,colour;…", for its letters."""
        with self.marks.lock:
            drawn = [one for one in page_drawings(self.marks.document, page) if one.kind in MARKUP_KINDS]
        if not drawn:
            return [""] * len(passages)
        text, on = self.marks._text(page), {}
        for letter in range(len(text)):
            x0, y0, x1, y1 = text.box(letter)
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            for one in drawn:
                if any(a <= x <= c and b <= y <= d for a, b, c, d in one.rects):
                    on[letter] = (one.kind, QColor.fromRgbF(*one.color[:3]).name())
        found = []
        for passage in passages:
            runs = []
            for offset in range(len(passage.text)):
                its_page, letter = passage.place(offset)
                look = on.get(letter) if its_page == page else None
                if look and runs and runs[-1][1] == offset and runs[-1][2] == look:
                    runs[-1][1] = offset + 1
                elif look:
                    runs.append([offset, offset + 1, look])
            found.append(";".join(f"{first},{last},{kind},{color}" for first, last, (kind, color) in runs))
        return found

    @Slot(int)
    def wantMarks(self, page):
        """Something was marked, or taken away, on a page being shown."""
        def look():
            with contextlib.suppress(Exception):  # it is seen again when the page is
                self.marksReady.emit(page, self._marked(page, self._shown[page]))
        self._apart.submit(look)

    @Slot(int, int, int, int, result="QVariant")
    def chosen(self, page, paragraph, first, last):
        """Some letters of a paragraph, as a selection on the pages, or None."""
        passages = self._shown.get(page, ())
        if not 0 <= paragraph < len(passages) or last <= first:
            return None
        (p0, c0), (p1, c1) = passages[paragraph].place(first), passages[paragraph].place(last - 1)
        return {"page": p0, "start": c0, "endPage": p1, "stop": c1 + 1}

    # ---- how many words ----
    @Slot(int, "QVariant")
    def count(self, page, selection):
        """The page, the whole document and what is selected, as Word counts them."""
        self._counts += 1
        text = ""
        if selection:
            text = self.marks.selectedText(*(int(selection[k]) for k in ("page", "start", "endPage", "stop")))
        self._apart.submit(self._count, self._counts, page, text)

    def _count(self, number, page, selected):
        started = time.perf_counter()
        if selected:
            self.counted.emit("seleccion", _as_map(word_count.count(selected)))
        marks, words, letters, alone, scanned = self.marks, 0, 0, 0, 0
        try:
            self.counted.emit("pagina", _as_map(word_count.count(reading_text(marks._text(page)).text)))
        except Exception as failure:
            print(f"Contar: {failure!r}", flush=True)
        for each in range(marks.document.page_count):
            if number != self._counts:
                return
            try:
                counted = word_count.count(reading_text(_read(marks, each)).text)
            except Exception:  # a damaged page: the others are counted
                continue
            words, letters, alone = words + counted.words, letters + counted.letters, alone + counted.letters_alone
            scanned += counted.words == 0
        whole = _as_map(word_count.Count(words, letters, alone))
        whole["empty"] = scanned
        self.counted.emit("documento", whole)
        print(f"Palabras: {words} en {time.perf_counter() - started:.2f} s", flush=True)

    @Slot()
    def stopCounting(self):
        self._counts += 1

    # ---- the layers of a plan or a map ----
    @Slot(result="QVariantList")
    def layerList(self):
        with self.marks.lock:
            found = layers.listed(self.marks.document)
        return [{"name": each.name, "rank": each.key[1], "depth": each.depth, "kind": each.kind,
                 "on": each.on, "locked": each.locked, "opens": each.opens} for each in found]

    @Slot(str, int, bool, result=bool)
    def showLayer(self, name, rank, on):
        with self.marks.lock:
            return layers.show(self.marks.document, (((name, rank), on),))

    @staticmethod
    def same_layers(old, new):
        layers.show(new, layers.shown(old))

    @Slot(result=bool)
    def keepLayers(self):
        """«Que se abra así»: a change of the PDF, that can be undone."""
        with self.marks.lock:
            shown = layers.shown(self.marks.document)
        return self.marks._do(layers.SetLayers(shown).prepared(self.marks.document))


class _Said:
    """A paragraph being read, and where its letters are on the pages."""

    def __init__(self, place, passage, reading):
        self.place, self.passage = place, passage
        self._where = {}
        for page in set(passage.pages):
            with reading.marks.lock:
                self._where[page] = (reading.marks._text(page), tuple(reading.marks.document[page].rect))

    def rects(self, start, stop):
        """{page: fractions of it}, without waiting for a page being drawn."""
        found = {}
        for page, first, last in self.passage.spans(start, stop):
            text, (x0, y0, x1, y1) = self._where[page]
            wide, high = x1 - x0, y1 - y0
            found.setdefault(str(page), []).extend(
                [(a - x0) / wide, (b - y0) / high, (c - x0) / wide, (d - y0) / high]
                for a, b, c, d in selection_rects(text, first, last))
        return found


def _read(marks, page):
    """A page's letters without keeping them: a long PDF has millions."""
    from app.core.search import read_page_text
    with marks.lock:
        return read_page_text(marks.document[page])


def _as_map(counted):
    return {"words": counted.words, "letters": counted.letters, "alone": counted.letters_alone,
            "minutes": counted.minutes}


def _name(code):
    """«español», in its own words."""
    base = voices.base_of(code or "")
    return QLocale(base).nativeLanguageName() if QLocale(base).name() != "C" else base


def _full_name(code):
    """«español de España», or «català» and «Espanya»."""
    parts = code.replace("_", "-").split("-")
    if len(parts) < 2:
        return _name(code), ""
    locale = QLocale("_".join(parts[:2]))
    name, country = locale.nativeLanguageName() or _name(code), locale.nativeTerritoryName()
    return name, "" if country in name else country


def awake(folder, on):
    """Tells the Java side whether the screen may go off by itself."""
    if "ANDROID_PRIVATE" in os.environ:
        with contextlib.suppress(OSError):
            (Path(folder) / "papiro-despierta.txt").write_text("1" if on else "0", encoding="utf-8")
