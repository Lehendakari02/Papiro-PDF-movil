"""Buscar en todos tus documentos: the same words, looked for in every PDF
kept in the app.

With the rules of the search of the desktop program (``app.core.search``:
accents, the ñ, words cut at the end of a line…). There, a process of its own
does it (``app.core.library``); Android does not let an app start them, so here
it goes in a thread that gives way to the screen after every page.
"""

import contextlib
import threading
import time
from pathlib import Path

import pymupdf
from PySide6.QtCore import QObject, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core.library import MOST_HITS_PER_DOCUMENT
from app.core.search import search_document

SHOWN = 4      # results told of each document: the rest are seen inside it
PAUSE = 0.002  # seconds, after each page: the screen goes first


class Everywhere(QObject):
    found = Signal(int, "QVariantMap")    # {"path", "now", "name", "total", "more", "hits": [{"page", "before", "match", "after"}]}
    progress = Signal(int, int, int)      # the search, documents looked at, and how many there are
    finished = Signal(int, int, int)      # the search, results, and documents that ask for their password
    _told = Signal(int, object)

    def __init__(self, reader):
        super().__init__()
        self.reader = reader
        self._asked = 0
        self._told.connect(self._tell)

    def _tell(self, number, what):
        if number == self._asked:  # (not one of a search left behind)
            what()

    @Slot(str, result=int)
    def start(self, query):
        """Looks for ``query``; what is found comes in ``found``, a document at
        a time, the last one read first. Empty: stops the one in progress."""
        self._asked += 1
        if query.strip():
            paths = [one["path"] for one in self.reader.documents()]
            threading.Thread(target=self._look, args=(self._asked, query, paths), daemon=True).start()
        return self._asked

    @Slot()
    def close(self):
        self._asked += 1

    def _open(self, path):
        if path == self.reader.path:
            return self.reader._own_copy()  # with what has been changed and not saved
        document = pymupdf.open(path)
        if document.needs_pass:
            opener = self.reader.opener
            document.authenticate(opener.passwords.get(path, "") if opener else "")
        return document

    def _look(self, number, query, paths):
        started = time.perf_counter()
        results = locked = 0
        for at, path in enumerate(paths):
            total, first = 0, []
            with contextlib.suppress(Exception):  # a damaged one: the others are still looked at
                with self._open(path) as document:
                    if document.needs_pass and document.is_encrypted:
                        locked += 1
                        continue
                    for _page, hits in search_document(document, query):
                        if number != self._asked:
                            return
                        total += len(hits)
                        first += [{"page": h.page, "before": h.before, "match": h.match, "after": h.after}
                                  for h in hits[:SHOWN - len(first)]]
                        if total >= MOST_HITS_PER_DOCUMENT:
                            break
                        time.sleep(PAUSE)
            if total:
                results += total
                answer = {"path": path, "now": path == self.reader.path, "name": Path(path).stem, "total": total,
                          "more": total >= MOST_HITS_PER_DOCUMENT, "hits": first}
                self._told.emit(number, lambda answer=answer: self.found.emit(number, answer))
            self._told.emit(number, lambda at=at: self.progress.emit(number, at + 1, len(paths)))
        print(f"Buscar en todos «{query}»: {results} en {len(paths)} documentos, "
              f"{time.perf_counter() - started:.2f} s", flush=True)
        self._told.emit(number, lambda: self.finished.emit(number, results, locked))
