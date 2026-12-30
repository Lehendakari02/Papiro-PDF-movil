"""A new version of the app: asking GitHub, downloading it and handing it to Android.

The desktop program's way (``app.core.updates``), over the releases of this
repository: what is downloaded must have the size and the fingerprint GitHub
publishes. It asks once a day at most, says nothing if there is no network, and
can be turned off. Nothing is sent but the name of the program.

Here: which .apk is this phone's, the authorities Android trusts (Python knows
none there) and the order to the Java side (``papiro-instalar.txt``), which
opens Android's own installing screen. Android only puts it over this one if
both are signed with the same key.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import unquote

from PySide6.QtCore import Property, QObject, Signal, Slot

import papiro_core  # noqa: F401
from version import VERSION

# A copy of its own: other pieces (app.core.translation) go on downloading from
# the desktop program's page with theirs.
_found = importlib.util.find_spec("app.core.updates")
_spec = importlib.util.spec_from_loader("papiro_novedades", type(_found.loader)("papiro_novedades", _found.origin))
updates = sys.modules[_spec.name] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(updates)
updates.REPOSITORY = "Lehendakari02/Papiro-PDF-movil"
updates.LATEST_URL = f"https://api.github.com/repos/{updates.REPOSITORY}/releases/latest"
updates.DOWNLOAD_PREFIX = f"https://github.com/{updates.REPOSITORY}/releases/download/"
updates.RELEASES_PAGE = f"https://github.com/{updates.REPOSITORY}/releases"

DAY = 24 * 3600
# Where Android keeps the authorities it trusts (the newest place first).
AUTHORITIES = ("/apex/com.android.conscrypt/cacerts", "/system/etc/security/cacerts")
PROCESSORS = {"aarch64": "arm64", "arm64": "arm64", "armv8l": "arm64", "x86_64": "x86_64"}
WANTED, LOOKED, SKIPPED = updates.CHECK_SETTING, "version_mirada", updates.SKIPPED_SETTING


def trusting_android(folders=AUTHORITIES):
    """Safe connections, checked against the authorities of the phone."""
    for folder in folders:
        kept = []
        with contextlib.suppress(OSError):
            for file in Path(folder).iterdir():
                with contextlib.suppress(OSError):
                    kept += re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----",
                                       file.read_text("ascii", "replace"), re.S)
        if kept:
            return ssl.create_default_context(cadata="\n".join(kept))
    return ssl.create_default_context()


class Connection:
    """``updates`` opens every address with it; the authorities are read once."""

    context = None

    def __call__(self, url, timeout):
        try:
            return self._open(url, timeout)
        except urllib.error.HTTPError as error:
            # GitHub answers so many questions an hour to each address, and
            # phones on mobile data share theirs with thousands: then, its page.
            if error.code not in (403, 429) or url != updates.LATEST_URL:
                raise
        return self._from_the_page(timeout)

    def _open(self, url, timeout, method="GET"):
        if self.context is None:
            self.context = trusting_android()
        request = urllib.request.Request(
            url, method=method, headers={"User-Agent": "Papiro-PDF", "Accept": "application/vnd.github+json, */*"})
        return urllib.request.urlopen(request, timeout=timeout, context=self.context)

    def _from_the_page(self, timeout):
        """The latest version as GitHub would describe it, from where its page leads and the list of its files."""
        with self._open(f"{updates.RELEASES_PAGE}/latest", timeout, "HEAD") as answer:
            page = answer.url
        tag = unquote(page.partition("/releases/tag/")[2])
        if not tag:
            raise urllib.error.HTTPError(page, 404, "no version yet", {}, None)
        files, folder = [], f"{updates.DOWNLOAD_PREFIX}{tag}/"
        try:
            with self._open(folder + updates.CHECKSUMS_NAME, timeout) as answer:
                sums = answer.read(100_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            sums = ""  # published, its files not there yet
        for sha256, name in re.findall(r"^([0-9a-fA-F]{64}) [ *](\S+\.apk)$", sums, re.M):
            with self._open(folder + name, timeout, "HEAD") as answer:
                size = int(answer.headers.get("Content-Length") or 0)
            files.append({"name": name, "browser_download_url": folder + name, "size": size, "digest": f"sha256:{sha256}"})
        return io.BytesIO(json.dumps({"tag_name": tag, "html_url": page, "assets": files}).encode())


def asset_for(release, machine=None):
    """This phone's .apk: Papiro-PDF-1.0.0-arm64.apk. None if there is none."""
    ending = f"-{PROCESSORS.get(machine or platform.machine(), '?')}.apk"
    return next((asset for name, asset in release.assets.items() if name.endswith(ending)), None)


class News(QObject):
    """One for the whole app: opening another PDF does not stop a download."""

    changed = Signal()
    found = Signal(str)  # there is a new version, and it has not been said today

    def __init__(self, settings, data, opener=None, current=VERSION, machine=None, by_itself=None):
        super().__init__()
        self._settings, self._data = settings, Path(data)
        self._opener = opener or Connection()
        self._current, self._machine = current, machine
        # On the computer nobody asks by itself: only on the phone.
        self._by_itself = bool(os.environ.get("ANDROID_PRIVATE")) if by_itself is None else by_itself
        self._state, self._percent = "", 0
        self._release = self._asset = self._thread = None
        self._cancel = threading.Event()

    def _tell(self, state, percent=0):
        if state != self._state:
            print(f"Versión: {state}", flush=True)
        self._state, self._percent = state, percent
        self.changed.emit()

    # "" (not asked), mirando, al-dia, sin-red, hay, bajando, fallo or instalando.
    @Property(str, notify=changed)
    def state(self):
        return self._state

    @Property(int, notify=changed)
    def percent(self):
        return self._percent

    @Property(str, constant=True)
    def current(self):
        return self._current

    @Property(str, notify=changed)
    def version(self):
        return self._release.version if self._release else ""

    @Property(int, notify=changed)
    def megabytes(self):
        return max(1, round(self._asset.size / 1e6)) if self._asset else 0

    @Property(str, notify=changed)
    def page(self):
        return self._release.page if self._release else updates.RELEASES_PAGE

    def _get_wanted(self):
        return self._settings.value(WANTED, True, type=bool)

    def _set_wanted(self, on):
        self._settings.setValue(WANTED, bool(on))
        self.changed.emit()

    wanted = Property(bool, _get_wanted, _set_wanted, notify=changed)

    @property
    def busy(self):
        return self._thread is not None and self._thread.is_alive()

    def _begin(self, what, *args):
        self._thread = threading.Thread(target=what, args=args, daemon=True)
        self._thread.start()

    @Slot(bool)
    def look(self, by_hand=False):
        """Asks GitHub, apart. By itself: once a day, if it is wanted, without a word if it fails."""
        if self.busy:
            return
        if not by_hand:
            waited = time.time() - float(self._settings.value(LOOKED, 0) or 0)
            if not self._by_itself or not self._get_wanted() or 0 <= waited < DAY:
                return
        if by_hand:
            self._tell("mirando")
        self._begin(self._look, by_hand)

    def _look(self, by_hand):
        try:
            release = updates.newer_release(self._current, self._opener)
        except updates.UpdateError as error:
            print(f"Versión: {error}", flush=True)
            if by_hand:
                self._tell("sin-red")
            return
        self._settings.setValue(LOOKED, time.time())
        # A version is published some minutes before its files are there.
        asset = asset_for(release, self._machine) if release else None
        if asset is None:
            if by_hand:
                self._tell("al-dia")
            return
        self._release, self._asset = release, asset
        self._tell("hay")
        if not by_hand and self._settings.value(SKIPPED, "") != release.version:
            self.found.emit(release.version)

    @Slot()
    def skip(self):
        """This version is not mentioned again; it stays in the panel."""
        if self._release:
            self._settings.setValue(SKIPPED, self._release.version)

    @Slot()
    def fetch(self):
        """Downloads it, checks it and opens Android's installing screen."""
        if self._asset is None or self.busy:
            return
        self._cancel.clear()
        self._tell("bajando")
        self._begin(self._fetch)

    @Slot()
    def cancel(self):
        self._cancel.set()

    def _fetch(self):
        folder, asset = self._data / updates.UPDATE_FOLDER, self._asset
        kept = folder / asset.name
        try:
            if not self._whole(kept):
                shutil.rmtree(folder, ignore_errors=True)  # an older one, or half of it
                updates.download(self._release, asset, folder, self._step, self._cancel.is_set, self._opener)
            order = self._data / "papiro-instalar.txt"
            partial = order.with_name(order.name + ".parcial")
            partial.write_text(kept.name + "\n", encoding="utf-8")
            partial.replace(order)  # whole or not at all: the Java side reads it at once
        except updates.UpdateCancelled:
            self._tell("hay")
        except (updates.UpdateError, OSError) as error:
            print(f"Versión: {error}", flush=True)
            self._tell("fallo")
        else:
            self._tell("instalando")

    def _whole(self, file):
        """Already here from before (Android's screen was closed, say)."""
        asset = self._asset
        if not asset.sha256 or not file.is_file() or file.stat().st_size != asset.size:
            return False
        with file.open("rb") as data:
            return hashlib.file_digest(data, "sha256").hexdigest() == asset.sha256

    def _step(self, received, total):
        percent = received * 100 // total
        if percent != self._percent:
            self._tell("bajando", percent)

    def clean(self):
        """The .apk already installed is not kept."""
        folder = self._data / updates.UPDATE_FOLDER
        for file in folder.glob("*.apk") if folder.is_dir() else ():
            version = re.search(r"-(\d+(?:\.\d+)+)-", file.name)
            if version is None or not updates.is_newer(version.group(1), self._current):
                file.unlink(missing_ok=True)
