"""Filling in forms and signing with the finger: the phone's side of it.

The fields and the signature are the desktop program's own
(``app.core.forms``, ``app.core.my_signature``, ``app.core.pictures``): a
filled form is a standard PDF form, and the signature a picture put on the
page as a standard annotation. Every change goes through ``Annotations``, so
it can be undone, it is in the journal and it is saved like the rest.

The signature is drawn once, and "Mis datos" (``app.core.my_data``) written once;
both are kept only in the app's own folder.
"""

import json
from pathlib import Path

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from PySide6.QtCore import Property, QBuffer, QIODevice, QObject, QPointF, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

from app.core import my_signature
from app.core.commands import new_name
from app.core.forms import CHECK, COMBO, LIST, RADIO, TEXT, FillField, FillFields, page_fields
from app.core.my_data import ID, IBAN, KEYS, MyData, choice_for, iban_looks_wrong, id_looks_wrong
from app.core.my_signature import SIGNATURE
from app.core.pictures import AddPicture

INK = "#1a237e"      # the blue of a pen: it is told apart from what is printed
PAD_WIDTH = 1400     # pixels of the signature as it is drawn
SMALLEST = 40.0      # points: a signature narrower than this cannot be read


class Forms(QObject):
    """The form of the open PDF, and the person's signature."""

    signatureChanged = Signal()
    dataChanged = Signal()

    def __init__(self, marks, folder, data):
        super().__init__()
        self.marks = marks
        self.document = marks.document
        self.lock = marks.lock
        self.folder = Path(folder)
        self._data_file = Path(data)
        self._data = self._read_data()
        self._version = 0  # part of the picture's address: Qt keeps it by address

    # ---- The form. ----
    @Property(bool, constant=True)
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
        try:
            return MyData.from_setting(json.loads(self._data_file.read_text(encoding="utf-8")))
        except (OSError, ValueError):  # not written yet
            return MyData.from_setting({})

    @Property("QStringList", constant=True)
    def dataKeys(self):
        return list(KEYS)

    @Property(bool, notify=dataChanged)
    def hasData(self):
        return not self._data.empty

    @Slot(str, result=str)
    def datum(self, key):
        return self._data.values.get(key, "")

    @Slot(str, str, result=bool)
    def looksWrong(self, key, text):
        """A DNI or an IBAN that does not add up."""
        return bool(text.strip()) and (id_looks_wrong(text) if key == ID else iban_looks_wrong(text) if key == IBAN
                                       else False)

    @Slot("QVariantMap", result=bool)
    def keepData(self, values):
        data = MyData.from_setting(dict(values))
        if data == self._data:
            return True
        try:
            self._data_file.parent.mkdir(parents=True, exist_ok=True)
            partial = self._data_file.with_suffix(".parcial")
            partial.write_text(json.dumps(data.to_setting(), ensure_ascii=False), encoding="utf-8")
            partial.replace(self._data_file)  # whole or not at all
        except OSError as error:
            print(f"No se pudieron guardar los datos: {error}", flush=True)
            return False
        self._data = data
        print(f"Mis datos guardados: {len(data.filled())}", flush=True)  # never which
        self.dataChanged.emit()
        return True

    def _mine(self, field):
        """One's own datum that a field asks for, or ""."""
        if field.kind not in (TEXT, COMBO) or field.password:
            return ""
        key = self._data.datum_for(field.label, field.name)
        value = self._data.value(key) if key else ""
        if value and field.kind == COMBO and not field.editable:
            value = choice_for(value, field.choices) or ""
        return value[:field.max_length] if field.max_length else value

    @Slot(result=int)
    def fillWithData(self):
        """Every empty field that asks for one of one's data gets it, as one
        change. How many; -1 if it could not be done."""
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

    # ---- The signature. ----
    @Property(str, notify=signatureChanged)
    def signature(self):
        """The address of the picture of the signature kept, or ""."""
        path = my_signature.picture_path(self.folder, SIGNATURE)
        return f"{QUrl.fromLocalFile(str(path)).toString()}?{self._version}" if path.exists() else ""

    @Property(float, notify=signatureChanged)
    def signatureRatio(self):
        """Its height divided by its width."""
        png = my_signature.load(self.folder, SIGNATURE)
        if png is None:
            return 0.4
        width, height = my_signature.size_of(png)
        return height / max(1, width)

    @Slot("QVariantList", float, float, result=bool)
    def keepSignature(self, strokes, width, height):
        """Keeps what was drawn on the pad (strokes of [x, y], in the pad's own
        size) as the signature: only the ink, on nothing."""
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
            my_signature.save(self.folder, SIGNATURE, my_signature.clean(bytes(buffer.data().data())))
        except (my_signature.SignatureError, OSError) as error:
            print(f"No se pudo guardar la firma: {error}", flush=True)
            return False
        self._version += 1
        print("Firma guardada en la app", flush=True)
        self.signatureChanged.emit()
        return True

    @Slot()
    def forgetSignature(self):
        my_signature.forget(self.folder, SIGNATURE)
        self._version += 1
        print("Firma quitada de la app", flush=True)
        self.signatureChanged.emit()

    @Slot(int, float, float, float, str, result=bool)
    def sign(self, page, fx, fy, fraction, what):
        """Puts the signature on a page: its top left corner and its width, as
        fractions of the page. It is kept whole inside the page."""
        png = my_signature.load(self.folder, SIGNATURE)
        if png is None or not 0 <= page < self.document.page_count:
            return False
        with self.lock:
            r = self.document[page].rect
        width = min(max(SMALLEST, fraction * r.width), r.width)
        height = width * self.signatureRatio
        if height > r.height:
            width, height = width * r.height / height, r.height
        x = min(max(r.x0, r.x0 + fx * r.width), r.x1 - width)
        y = min(max(r.y0, r.y0 + fy * r.height), r.y1 - height)
        if not self.marks._do(AddPicture(page, (x, y, x + width, y + height), png, new_name(), what)):
            return False
        print(f"Firmado en la página {page + 1}", flush=True)
        return True
