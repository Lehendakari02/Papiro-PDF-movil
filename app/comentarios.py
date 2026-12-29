"""Comments on what is marked or drawn, and the answers to notes: the phone's side.

A mark or a drawing of this program says something of its own ("Comentar").
What came from another program, or has been answered already, is a
conversation: it, and its answers, as Adobe and Edge write and show them
(``app.core.conversations``), so what is answered on the phone is read there.
"""

from PySide6.QtCore import QLocale, QDateTime, QObject, Property, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import arrange, conversations
from app.core.notes import NOTE, Remove


def about(item):
    """What a thing of a page has to say: {"comment", "sayable", "answers"}."""
    thread = getattr(item, "thread", ())
    return {"comment": (thread[0].text if thread else getattr(item, "comment", "")).strip(),
            "answers": max(0, len(thread) - 1),
            "sayable": bool(thread) or getattr(item, "can_say", False)}


class Comments(QObject):
    authorChanged = Signal()

    def __init__(self, marks, pieces, settings):
        super().__init__()
        self.marks = marks
        self.pieces = pieces
        self.settings = settings

    # The name the answers are signed with: only if the person writes one.
    def _author(self):
        return str(self.settings.value(conversations.AUTHOR_SETTING, "") or "")

    def _set_author(self, name):
        name = " ".join(name.split())[:conversations.MAX_AUTHOR]
        if name != self._author():
            self.settings.setValue(conversations.AUTHOR_SETTING, name)
            self.authorChanged.emit()

    author = Property(str, _author, _set_author, notify=authorChanged)

    @Slot(int, str, result="QVariant")
    def read(self, page, name):
        """What is said on something: {"page", "name", "note", "own" (one
        comment, of one's own, with no answers), "messages": [{"index",
        "author", "when", "text"}]}, or None."""
        item = self.pieces._find(page, name)
        if item is None or not about(item)["sayable"]:
            return None
        thread, local = item.thread, QLocale()
        messages = [{"index": i, "author": m.author, "text": m.text,
                     "when": local.toString(QDateTime.fromString(m.when, "yyyy-MM-ddTHH:mm"),
                                            QLocale.FormatType.ShortFormat) if m.when else ""}
                    for i, m in enumerate(thread) if m.text.strip()]
        return {"page": page, "name": name, "note": item.kind == NOTE, "own": not thread,
                "text": getattr(item, "comment", "") if not thread else "", "messages": messages}

    def _order(self, page, name, index, text):
        """The change that writes ``text``: the comment of one's own, an answer
        (``index`` -1) or another wording of what is there. None: no change."""
        item, text = self.pieces._find(page, name), text.strip()
        if item is None:
            return None
        if not item.thread:
            return arrange.with_comment(item.order(), text) if getattr(item, "can_say", False) else None
        if not text:
            return None
        if index < 0:
            return conversations.reply(page, item.thread, text, self._author())
        if index >= len(item.thread) or item.thread[index].text == text:
            return None
        return conversations.edited(page, item.thread[index], text)

    @Slot(int, str, int, str, result=bool)
    def write(self, page, name, index, text):
        order = self._order(page, name, index, text)
        if order is None or not self.marks._do(order):
            return False
        print(f"Comentario en la página {page + 1}: «{text.strip()[:40]}»", flush=True)
        return True

    @Slot(int, str, int, str)
    def draft(self, page, name, index, text):
        """What is being written so far: it comes back if the app is closed by force."""
        if self.marks.journal is not None:
            self.marks.journal.write_draft(self._order(page, name, index, text) if text.strip() else None)

    @Slot()
    def forget(self):
        if self.marks.journal is not None:
            self.marks.journal.write_draft(None)

    @Slot(int, str, int, result=bool)
    def remove(self, page, name, index):
        """Takes away an answer (or, the first one, all of it)."""
        item = self.pieces._find(page, name)
        if item is None or not 0 <= index < len(item.thread):
            return False
        if index == 0:
            return self.marks.remove(page, name)
        if not self.marks._do(Remove(conversations.answer_order(page, item.thread[index], item.rect))):
            return False
        print(f"Respuesta borrada en la página {page + 1}", flush=True)
        return True
