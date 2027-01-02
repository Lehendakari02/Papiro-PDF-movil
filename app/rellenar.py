"""Filling in forms and signing with the finger: the phone's side of it.

The fields and the signature are the desktop program's own
(``app.core.forms``, ``app.core.my_signature``, ``app.core.pictures``): a
filled form is a standard PDF form, and the signature a picture put on the
page as a standard annotation. Every change goes through ``Annotations``, so
it can be undone, it is in the journal and it is saved like the rest.

Stamps (✓, ✗, ●, today's date) are the desktop's marks too, and the initials
work like the signature, on one page or on every page.

The signature and the initials are drawn once, and "Mis datos" (``app.core.my_data``), one's own
and those of other people or companies, written once;
both are kept only in the app's own folder.
"""

import json
from pathlib import Path

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from PySide6.QtCore import Property, QBuffer, QIODevice, QObject, QPointF, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

from app.core import my_signature, notes, stamps
from app.core.commands import new_name
from app.core.forms import CHECK, COMBO, LIST, RADIO, TEXT, FillField, FillFields, page_fields, sign_places
from app.core.my_data import (COMPANY, COMPANY_ID, IBAN, ID, PERSON, REP_ID, MyData, Profiles, choice_for,
                              iban_looks_wrong, id_looks_wrong, keys_of)
from app.core.my_signature import INITIALS, SIGNATURE
from app.core.pictures import INITIALS_WIDTH, SIGNATURE_WIDTH, AddPicture, AddPictures

INK = "#1a237e"      # the blue of a pen: it is told apart from what is printed
PAD_WIDTH = 1400     # pixels of the signature as it is drawn
SMALLEST = {SIGNATURE: 40.0, INITIALS: 16.0}  # points: narrower than this cannot be read
MARK_SIZES = (5.0, 72.0)  # points: how small and how big a ✓ or the date can be


class Forms(QObject):
    """The form of the open PDF, and the person's signature."""

    dataChanged = Signal()
    anyChanged = Signal()

    def __init__(self, marks, folder, data):
        super().__init__()
        self.marks = marks
        self.lock = marks.lock
        marks.pageChanged.connect(lambda _page: self.anyChanged.emit())  # «Crear formulario» makes one where there was none
        self.folder = Path(folder)
        self._data_file = Path(data)
        self._profiles = self._read_data()
        self._who = 0  # whose data is offered: the last used in this document
        self.stamps = None  # the stamps of one's own (app/sellos.py)
        self._version = 0  # part of the picture's address: Qt keeps it by address

    @property
    def document(self):
        return self.marks.document  # it can be another after saving (Reader._go_on)

    # ---- The form. ----
    @Property(bool, notify=anyChanged)
    def any(self):
        """The PDF has a form to fill in."""
        with self.lock:
            return bool(self.document.is_form_pdf)

    def _fields(self, page):
        if not 0 <= page < self.document.page_count:
            return []
        with self.lock:
            return [f for f in page_fields(self.document, page) if not f.read_only and not f.calculated]

    @Slot(int, result="QVariantList")
    def fields(self, page):
        """The fields of a page: [{"page", "name", "kind", "title", "value", "rect"
        (fractions), "choices", "multiline", "longest", "editable", "secret", "on", "checked"}]."""
        found = self._fields(page)
        return [{"page": page, "index": i, "name": f.name, "kind": f.kind, "title": f.title, "value": f.value,
                 "rect": self.marks._fractions(page, (f.rect,))[0], "choices": list(f.choices),
                 "multiline": f.multiline, "longest": f.max_length, "editable": f.editable,
                 "secret": f.password, "on": f.on, "checked": f.checked, "mine": self._mine(f)} for i, f in enumerate(found)]

    @Slot(int, result="QVariantList")
    def signPlaces(self, page):
        """Those of a page ready for a signature with a certificate: [{"name", "rect"}]."""
        with self.lock:
            if not self.document.is_form_pdf or not 0 <= page < self.document.page_count:
                return []
            found = sign_places(self.document, page)
            return [{"name": name, "rect": self.marks._fractions(page, (box,))[0]} for name, box in found]

    @Slot(int, int, int, result="QVariant")
    def beside(self, page, index, step):
        """The next field to write or choose in (``step`` 1; -1: the one
        before), on this page or the ones after; None if there are no more."""
        while 0 <= page < self.document.page_count:
            fields = self.fields(page)
            index = index + step if index is not None else (0 if step > 0 else len(fields) - 1)
            while 0 <= index < len(fields):
                if fields[index]["kind"] in (TEXT, COMBO, LIST):
                    return fields[index]
                index += step
            page, index = page + step, None
        return None

    @Slot(int, int, str, result=bool)
    def fill(self, page, index, value):
        """Writes a field (or chooses, for a list)."""
        fields = self._fields(page)
        if not 0 <= index < len(fields):
            return False
        field = fields[index]
        if field.max_length:
            value = value[:field.max_length]
        return self._put(field, value)

    @Slot(int, int, result=bool)
    def toggle(self, page, index):
        """A touch on a check box or an option."""
        fields = self._fields(page)
        if not 0 <= index < len(fields) or fields[index].kind not in (CHECK, RADIO):
            return False
        field = fields[index]
        if field.kind == RADIO and field.checked:
            return True  # an option is changed by choosing another
        return self._put(field, "" if field.checked else field.on, self._group_value(field, fields))

    @staticmethod
    def _group_value(field, fields):
        """What a group of options has chosen now, to put it back when undone."""
        return next((f.value for f in fields if f.name == field.name and f.checked), "")

    def _put(self, field, value, before=None):
        before = field.value if before is None else before
        if value == before:
            return True
        if not self.marks._do(FillField(field.page, field.name, field.kind, before, value)):
            return False
        print(f"Campo rellenado en la página {field.page + 1}: {field.title}", flush=True)  # never what was written
        return True

    # ---- Mis datos. ----
    def _read_data(self):
        """{"yo": one's own, "perfiles": the others}; before there were
        profiles, one's own alone."""
        try:
            stored = json.loads(self._data_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):  # not written yet
            stored = {}
        if not isinstance(stored, dict):
            stored = {}
        if "yo" in stored:
            return Profiles.from_settings(stored["yo"], stored.get("perfiles"))
        return Profiles.from_settings(stored, [])

    def _write_data(self, profiles):
        """Whole or not at all."""
        if profiles == self._profiles:
            return True
        mine, others = profiles.to_settings()
        try:
            self._data_file.parent.mkdir(parents=True, exist_ok=True)
            partial = self._data_file.with_suffix(".parcial")
            partial.write_text(json.dumps({"yo": mine, "perfiles": others}, ensure_ascii=False), encoding="utf-8")
            partial.replace(self._data_file)
        except OSError as error:
            print(f"No se pudieron guardar los datos: {error}", flush=True)
            return False
        self._profiles = profiles
        self._who = min(self._who, len(profiles.profiles) - 1)
        self.dataChanged.emit()
        return True

    @Property("QVariantList", notify=dataChanged)
    def profiles(self):
        """Whose data there is, one's own first (its title is "")."""
        return [{"title": p.title, "company": p.kind == COMPANY, "empty": p.empty} for p in self._profiles.profiles]

    @Property(bool, notify=dataChanged)
    def hasData(self):
        return not self._profiles.empty

    @Slot(int, result="QStringList")
    def dataKeys(self, who):
        return list(self._profiles.profiles[who].keys)

    @Slot(int, str, result=str)
    def datum(self, who, key):
        return self._profiles.profiles[who].values.get(key, "")

    @Slot(str, str, result=bool)
    def looksWrong(self, key, text):
        """A DNI, a CIF or an IBAN that does not add up."""
        return bool(text.strip()) and (id_looks_wrong(text) if key in (ID, COMPANY_ID, REP_ID)
                                       else iban_looks_wrong(text) if key == IBAN else False)

    @Slot(int, str, "QVariantMap", result=bool)
    def keepData(self, who, title, values):
        """What is written of one of them. Without a title it keeps the one it had."""
        every = list(self._profiles.profiles)
        old = every[who]
        every[who] = MyData.from_setting(dict(values), old.kind, (title.strip() or old.title) if who else "")
        if not self._write_data(Profiles(tuple(every))):
            return False
        print(f"Mis datos guardados: {len(every[who].filled())}", flush=True)  # never which
        return True

    @Slot(bool, str, result=int)
    def addProfile(self, company, title):
        """Someone else's data, still to be written: which one it is, or -1."""
        titles = {p.title for p in self._profiles.profiles}
        name = title
        number = 2
        while name in titles:
            name = f"{title} {number}"
            number += 1
        new = MyData.from_setting({}, COMPANY if company else PERSON, name)
        if not self._write_data(Profiles((*self._profiles.profiles, new))):
            return -1
        print("Perfil añadido", flush=True)
        return len(self._profiles.profiles) - 1

    @Slot(int, result=bool)
    def removeProfile(self, who):
        """Never one's own."""
        every = list(self._profiles.profiles)
        if not 0 < who < len(every):
            return False
        del every[who]
        if self._who >= who:
            self._who = 0
        print("Perfil quitado", flush=True)
        return self._write_data(Profiles(tuple(every)))

    @Slot()
    def dropEmptyProfiles(self):
        """One added and left without a single datum is not kept."""
        mine, *others = self._profiles.profiles
        self._write_data(Profiles((mine, *(p for p in others if not p.empty))))

    def _mine(self, field):
        """The datum that a field asks for, of whoever is being used, or ""."""
        if field.kind not in (TEXT, COMBO) or field.password:
            return ""
        data = self._profiles.profiles[self._who]
        key = data.datum_for(field.label, field.name)
        value = data.value(key) if key else ""
        if value and field.kind == COMBO and not field.editable:
            value = choice_for(value, field.choices) or ""
        return value[:field.max_length] if field.max_length else value

    @Slot(int, result=int)
    def fillWithData(self, who):
        """Every empty field that asks for one of the data gets it, as one
        change. How many; -1 if it could not be done."""
        self._who = who
        fills = []
        for page in range(self.document.page_count):
            for field in self._fields(page):
                value = "" if field.value else self._mine(field)
                if value:
                    fills.append(FillField(field.page, field.name, field.kind, "", value))
        if fills and not self.marks._do(FillFields(tuple(fills))):
            return -1
        print(f"Rellenado con mis datos: {len(fills)} huecos", flush=True)
        return len(fills)

    # ---- The signature, the initials and the stamps. ----
    @Slot(str, result=str)
    def picture(self, kind):
        """The address of the picture kept of the signature ("firma") or the
        initials ("iniciales"), or ""."""
        if kind not in my_signature.KINDS:
            return ""
        path = my_signature.picture_path(self.folder, kind)
        return f"{QUrl.fromLocalFile(str(path)).toString()}?{self._version}" if path.exists() else ""

    @Slot(str, result=float)
    def ratio(self, kind):
        """Height divided by width of what is put: a picture, a mark or the date."""
        if kind in stamps.MARKS:
            return 1.0
        if kind == stamps.TODAY:
            _lines, (x0, y0, x1, y1) = self._date_box(stamps.DEFAULT_SIZE)
            return (y1 - y0) / (x1 - x0)
        png = self._png(kind)
        if png is None:
            return 0.4
        width, height = my_signature.size_of(png)
        return height / max(1, width)

    @Slot(int, str, result=float)
    def firstWidth(self, page, kind):
        """How wide it is put at first, as a fraction of the page: the desktop
        program's own sizes."""
        if not 0 <= page < self.document.page_count:
            return 0.2
        if kind == stamps.TODAY:
            _lines, (x0, _y0, x1, _y1) = self._date_box(stamps.DEFAULT_SIZE)
            points = x1 - x0
        else:
            points = {SIGNATURE: SIGNATURE_WIDTH, INITIALS: INITIALS_WIDTH}.get(kind, stamps.DEFAULT_SIZE)
            if kind not in stamps.MARKS and kind not in my_signature.KINDS:
                made = self.stamps.made(kind)
                points = made[1] if made else points
        with self.lock:
            return min(0.9, points / self.document[page].rect.width)

    def _png(self, kind):
        """The picture of the signature, the initials or a stamp of one's own."""
        if kind in my_signature.KINDS:
            return my_signature.load(self.folder, kind)
        made = self.stamps.made(kind) if self.stamps is not None else None
        return made[0] if made else None

    @Property(str, constant=True)
    def today(self):
        return stamps.Stamp(stamps.TODAY).text()

    def _date_box(self, size):
        return notes.box_layout(self.today, notes.SANS, size, (0.0, 0.0), 10000.0)

    @Slot(str, "QVariantList", float, float, result=bool)
    def keepSignature(self, kind, strokes, width, height):
        """Keeps what was drawn on the pad (strokes of [x, y], in the pad's own
        size) as the signature or the initials: only the ink, on nothing."""
        scale = PAD_WIDTH / max(1.0, width)
        image = QImage(PAD_WIDTH, max(1, round(height * scale)), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(INK), 3.2 * scale, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
        drawn = 0
        for stroke in strokes:
            points = [QPointF(float(p[0]) * scale, float(p[1]) * scale) for p in stroke]
            if not points:
                continue
            drawn += len(points)
            if len(points) == 1:
                painter.drawPoint(points[0])
                continue
            # Through the middle of each step, so a quick hand gives no corners.
            path = QPainterPath(points[0])
            for a, b in zip(points[1:], points[2:]):
                path.quadTo(a, (a + b) / 2)
            path.lineTo(points[-1])
            painter.drawPath(path)
        painter.end()
        if drawn < 2:
            return False
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        try:
            my_signature.save(self.folder, kind, my_signature.clean(bytes(buffer.data().data())))
        except (my_signature.SignatureError, OSError) as error:
            print(f"No se pudo guardar la firma: {error}", flush=True)
            return False
        self._version += 1
        print("Iniciales guardadas en la app" if kind == INITIALS else "Firma guardada en la app", flush=True)
        return True

    @Slot(str, int, float, float, float, bool, str, result=bool)
    def put(self, kind, page, fx, fy, fraction, everywhere, what):
        """Puts it on a page: its top left corner and its width, as fractions
        of the page. It is kept whole inside the page. ``everywhere``: the
        initials, on every page in the same place."""
        if not 0 <= page < self.document.page_count:
            return False
        with self.lock:
            r = self.document[page].rect
        own = kind not in my_signature.KINDS and kind not in stamps.MARKS and kind != stamps.TODAY
        low = 24.0 if own else SMALLEST.get(kind, MARK_SIZES[0])
        width = min(max(low, fraction * r.width), r.width)
        if kind in stamps.MARKS:
            width = min(width, MARK_SIZES[1])
        ratio = self.ratio(kind)
        if width * ratio > r.height:
            width = r.height / ratio
        height = width * ratio
        x = min(max(r.x0, r.x0 + fx * r.width), r.x1 - width)
        y = min(max(r.y0, r.y0 + fy * r.height), r.y1 - height)
        if kind in stamps.MARKS:
            order = stamps.mark_order(kind, page, x + width / 2, y + height / 2, width)
        elif kind == stamps.TODAY:
            _lines, box = self._date_box(stamps.DEFAULT_SIZE)
            size = stamps.DEFAULT_SIZE * width / (box[2] - box[0])
            look = stamps.text_look(stamps.Stamp(kind), min(max(size, MARK_SIZES[0]), MARK_SIZES[1]))
            order = notes.new_text_box(page, (x, y), self.today, **look)
        else:
            png = self._png(kind)
            if png is None:
                return False
            if own:
                what = self.stamps.made(kind)[2]
            rect = (x, y, x + width, y + height)
            if everywhere:
                order = AddPictures(png, self._every_page(rect, r), what)
            else:
                order = AddPicture(page, rect, png, new_name(), what)
        if not self.marks._do(order):
            return False
        if own:
            self.stamps.was_put(kind)
        where = "en todas las páginas" if everywhere else f"en la página {page + 1}"
        print(f"Firmado {where}" if kind == SIGNATURE else f"Puesto {kind} {where}", flush=True)
        return True

    def _every_page(self, rect, size):
        """The same place on every page: as far from the nearer sides, so what
        is in a corner stays in the corner of a page of another size."""
        x0, y0, x1, y1 = rect
        width, height = x1 - x0, y1 - y0
        places = []
        with self.lock:
            for number in range(self.document.page_count):
                other = self.document[number].rect
                left = x0 if (x0 + x1) / 2 <= size.width / 2 else other.width - (size.width - x0)
                top = y0 if (y0 + y1) / 2 <= size.height / 2 else other.height - (size.height - y0)
                left = max(0.0, min(other.width - width, left))
                top = max(0.0, min(other.height - height, top))
                places.append((number, (left, top, left + width, top + height), new_name()))
        return tuple(places)
