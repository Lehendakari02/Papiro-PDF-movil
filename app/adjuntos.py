"""Archivos adjuntos: the files a PDF carries inside, as an e-mail does.

Reading, adding and taking them away is the desktop program's
(``app.core.attachments``, the standard place of a PDF: any reader lists
them). Here: the list, and files that come and go by Android's chooser.
"""

import threading
from pathlib import Path

from PySide6.QtCore import Property, QFileInfo, QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import attachments
from imagenes import bytes_of

PHONE_PROGRAMS = (".apk", ".apks", ".xapk", ".dex")  # what installs or runs on Android


class Attached(QObject):
    filesChanged = Signal()
    added = Signal(str)  # "" if attached; else why not: "file", "big" or "other"
    _read = Signal(str, object)

    def __init__(self, reader):
        super().__init__()
        self.reader = reader
        self.marks = reader.marks
        self._files = None
        self.marks.historyChanged.connect(self._forget)
        self._read.connect(self._add)

    def _forget(self):
        self._files = None
        self.filesChanged.emit()

    def _list(self):
        if self._files is None:
            with self.marks.lock:
                self._files = attachments.listing(self.marks.document)
        return self._files

    @Property("QVariantList", notify=filesChanged)
    def files(self):
        return [{"name": one.file_name, "size": one.size, "about": one.description, "page": -1 if one.page is None else one.page,
                 "program": one.is_program or one.file_name.lower().endswith(PHONE_PROGRAMS)} for one in self._list()]

    @Slot(str)
    def add(self, url):
        """Read apart (it can be big); the answer comes with ``added``."""
        threading.Thread(target=lambda: self._read.emit(QFileInfo(url).fileName() or "adjunto", bytes_of(url)), daemon=True).start()

    def _add(self, name, data):
        why = "file" if data is None else "big" if len(data) > attachments.MAX_SIZE else self._put(name, data)
        self.added.emit(why)

    def _put(self, name, data):
        with self.marks.lock:
            taken = attachments.embedded_names(self.marks.document)
        order = attachments.AddAttachment(attachments.unique_name(taken, name), name, data)
        if not self.marks._do(order):
            return "other"
        print(f"Adjunto puesto: {len(data)} bytes", flush=True)
        return ""

    @Slot(int, result=bool)
    def remove(self, index):
        """Only one of the document's list: one on a page is taken away there, as a note is."""
        one = self._list()[index]
        if one.on_page:
            return False
        with self.marks.lock:
            order = attachments.RemoveAttachment(one.key[1]).prepared(self.marks.document)
        return self.marks._do(order)

    def _data(self, index):
        with self.marks.lock:
            return attachments.data_of(self.marks.document, self._list()[index].key)

    @Slot(int, result=bool)
    def share(self, index):
        def lent(target):
            Path(target).write_bytes(attachments.data_of(self.marks.document, one.key))  # (the lock is held)
            return target
        one = self._list()[index]
        try:
            return self.reader._lend(attachments.safe_name(one.file_name), lent)
        except attachments.AttachmentError as error:
            print(f"No se pudo sacar el adjunto: {error}", flush=True)
            return False

    @Slot(int, str, result=bool)
    def save(self, index, url):
        try:
            return self.reader._write_out(url, self._data(index))
        except attachments.AttachmentError as error:
            print(f"No se pudo sacar el adjunto: {error}", flush=True)
            return False
