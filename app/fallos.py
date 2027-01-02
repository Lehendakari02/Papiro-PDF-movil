"""What nobody thought of: an error that no one was waiting for.

It never closes the app nor goes by in silence: it is written down in the
phone (the desktop program's ``app.core.error_log``), the screen says it and
offers a report to copy. Nothing is ever sent: the person pastes it where
they want.
"""

import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal

LOG = "errores.jsonl"
QUIET = 60.0  # seconds: said once, however many come together


class Apart(ThreadPoolExecutor):
    """One thread for the slow work of a part of the app. What goes wrong in
    it is told: a plain executor keeps it to itself."""

    def __init__(self, name, **more):
        super().__init__(1, thread_name_prefix=name, **more)

    def submit(self, work, *what, **how):
        asked = super().submit(work, *what, **how)
        asked.add_done_callback(_told)
        return asked


def _told(asked):
    error = None if asked.cancelled() else asked.exception()
    if error is not None:
        sys.excepthook(type(error), error, error.__traceback__)


class Faults(QObject):
    happened = Signal()  # one to be said on the screen

    def __init__(self, folder):
        super().__init__()
        self._file = folder / LOG
        self._seen, self._lock, self._said = set(), threading.Lock(), -QUIET

    def watch(self):
        sys.excepthook = self._take
        threading.excepthook = lambda told: self._take(told.exc_type, told.exc_value, told.exc_traceback)

    def _take(self, kind, error, trace):
        if issubclass(kind, (KeyboardInterrupt, SystemExit)) or error is None:
            return
        print("".join(traceback.format_exception(kind, error, trace)), file=sys.stderr, flush=True)
        last = traceback.extract_tb(trace)[-1:] if trace else []
        where = (kind, last[0].filename, last[0].lineno) if last else (kind, "", 0)
        with self._lock:
            again = where in self._seen  # a page drawn many times fails many times
            self._seen.add(where)
            say = time.monotonic() - self._said > QUIET
            if say:
                self._said = time.monotonic()
        if not again:
            self._log().record(kind, error, trace)
        print(f"Fallo no previsto: {kind.__name__}", flush=True)
        if say:
            self.happened.emit()

    def _log(self):
        from app.core.error_log import ErrorLog  # (only when it is needed: the app opens sooner)
        return ErrorLog(self._file)

    def report(self):
        from PySide6.QtCore import QSysInfo, qVersion

        from version import VERSION
        return self._log().build_report([f"Papiro PDF {VERSION}", f"{QSysInfo.prettyProductName()}, {QSysInfo.currentCpuArchitecture()}",
                                         f"Qt: {qVersion()}"])
