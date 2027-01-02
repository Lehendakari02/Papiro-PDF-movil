"""Where the PDF received from other apps are kept, and saving them.

A PDF sent from another app ("Abrir con", "Compartir") or chosen with "Abrir"
can only be read for a while, so the app keeps its own copy in
``documentos``. What is marked on it is saved in that copy.

The same PDF received again must never take the place of a copy with
things already saved in it: each copy remembers the fingerprint of the file
it came from, and the same file opens the same copy. Another file with the
same name gets a name of its own («contrato (2).pdf»).
"""

import contextlib
import hashlib
import json
import os
from pathlib import Path

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import disk
from app.core.journal import Journal
from app.core.saving import put_in_place, write_copy
from app.core.versions import Versions

ARRIVING = ".llegando"  # the copy being received, inside the documents folder
LONGEST = 180  # bytes of a name
ORIGINS = "origenes.json"  # fingerprint of each received file -> name of its copy


def fingerprint(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def already_here(arrived, folder):
    """The copy made of this same file another time, or None."""
    known = _read_origins(Path(folder)).get(fingerprint(arrived))
    return Path(folder) / known if known and (Path(folder) / known).exists() else None


def place_received(arrived, folder, key=None):
    """Give a file just received its place in ``folder`` and return it.
    ``key``: the fingerprint of the file it was made from (a Word, a photo).

    If the same file was received before and its copy is still there, that
    copy is the one opened (with whatever was saved in it) and the file just
    received goes away.
    """
    arrived, folder = Path(arrived), Path(folder)
    if arrived.parent.name != ARRIVING:  # not a copy just received: opened where it is
        return arrived
    folder.mkdir(parents=True, exist_ok=True)
    origins = _read_origins(folder)
    key = key or fingerprint(arrived)
    known = origins.get(key)
    if known and (folder / known).exists():
        arrived.unlink(missing_ok=True)
        return folder / known
    target = _free_name(folder, arrived.name)
    os.replace(arrived, target)
    origins[key] = target.name
    _write_origins(folder, origins)
    return target


def kept_documents(folder):
    """The PDF kept in ``folder``: paths, in no order."""
    folder = Path(folder)
    return [p for p in folder.glob("*.pdf") if p.is_file()] if folder.is_dir() else []


def forget_document(path, folder, versions_folder, journal_folder):
    """Take one of the copies away, with all that was kept about it: its
    earlier versions and the changes not saved. Only ever a file of ``folder``."""
    path, folder = Path(path), Path(folder)
    if path.parent != folder or not path.is_file():
        return False
    path.unlink()
    origins = _read_origins(folder)
    _write_origins(folder, {key: name for key, name in origins.items() if name != path.name})
    versions = Versions(versions_folder)
    for version in versions.of(path):
        versions.forget(version)
    journal = Journal(journal_folder)
    journal.of(path).forget()
    for pending in journal.discarded():
        if Path(pending.path).absolute() == path.absolute():
            journal.forget(pending)
    return True


def fitting(name):
    """A name Android can keep, with its ending: 255 bytes at most, and the
    app puts things after it («(2)», «-firmado»)."""
    name = "".join("_" if ord(c) < 32 else c for c in name).lstrip(". ") or "documento.pdf"
    path = Path(name)
    stem, suffix = (path.stem, path.suffix) if len(path.suffix) < 12 else (name, "")
    while len((stem + suffix).encode("utf-8", "replace")) > LONGEST:
        stem = stem[:-1]
    return stem + suffix


def _free_name(folder, name):
    target = folder / fitting(name)
    stem, suffix = target.stem, target.suffix
    number = 2
    while target.exists():
        target = folder / f"{stem} ({number}){suffix}"
        number += 1
    return target


def _read_origins(folder):
    try:
        data = json.loads((folder / ORIGINS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_origins(folder, origins):
    file = folder / ORIGINS
    partial = file.with_name(file.name + ".parcial")
    with contextlib.suppress(OSError):
        with open(partial, "w", encoding="utf-8") as written:
            json.dump(origins, written, ensure_ascii=False)
            written.flush()
            disk.flush(written.fileno())
        os.replace(partial, file)


def save_in_place(document, path, versions_folder=None, password=None):
    """Save the open ``document`` in its own file, safely (``app.core.saving``):
    written whole next to it and then swapped in, so a power cut leaves the
    old file or the new one, never half of one. With ``versions_folder``, a
    copy of the file as it was is kept first (Versiones anteriores).

    The document stays open: on Android (Linux) the file it was read from
    lives on while it is open, so what was not changed is still read from it.
    Raises ``app.core.saving.SaveError``.
    """
    if versions_folder is not None:
        with contextlib.suppress(Exception):  # not keeping a version never stops saving
            Versions(versions_folder).keep(path)
    temp = write_copy(document, path, password)
    put_in_place(temp, path)
