"""Firmar con certificado: a copy of the PDF signed with legal value, and what
the signatures a PDF already has are worth.

Signing (PAdES) and checking are the desktop program's (``app.core.signing``
and ``app.core.signature_check``, over pyHanko). Here: where the certificate
is on a phone. It is either a file (.p12, .pfx), kept in the app as it came,
closed with its password, which is asked for each time and never kept; or one
installed in the phone, whose key never leaves Android: the Java side is
handed what has to be signed (``papiro-certificado.txt``) and answers with the
signature (``papiro-certificado-hecho.txt``).

pyHanko takes half a second to load on a computer: only when it is needed,
and apart from the screen.
"""

import base64
import contextlib
import logging
import sys
import time
import types
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pymupdf
from PySide6.QtCore import Property, QFileInfo, QObject, QUrl, Signal, Slot

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core import my_signature
from app.core.combine import safe_name
from app.core.forms import sign_places
from app.core.i18n import tr
from app.core.saving import write_copy
from app.core.signing_base import (
    BOX_SIZE,
    DEFAULT_TIMESTAMP_SERVER,
    CertificateExpired,
    DocumentClosed,
    NotAllowed,
    NotForSigning,
    SigningError,
    TimestampFailed,
    Visible,
)
from documentos import _free_name
from imagenes import bytes_of

ON_PHONE = hasattr(sys, "getandroidapilevel")
FILE, PHONE = "archivo", "movil"
CHOOSING_S, SIGNING_S = 600, 120  # how long Android's own screens are waited for
MOST = 5_000_000  # a certificate file takes some kilobytes: something else was chosen
# Where Android keeps the authorities it trusts (the newest place first).
AUTHORITIES = ("/apex/com.android.conscrypt/cacerts", "/system/etc/security/cacerts")
SWITCHES = {"visible": True, "drawn": True, "timestamp": False, "close": False}


def _light(name, **what):
    """A module pyHanko names when it loads, with only what it looks at."""
    if name not in sys.modules:
        sys.modules[name] = types.ModuleType(name)
        for word, value in what.items():
            setattr(sys.modules[name], word, value)


def _lighten():
    """What pyHanko brings for things not done here is left out of the phone:
    aiohttp and certifi ask the internet (the time of a signature is asked
    for with Python's own library), and tzlocal looks for the time zone where
    Android does not keep it: Python's own way finds it."""
    _light("aiohttp", **{name: type(name, (), {}) for name in ("BasicAuth", "ClientSession", "ClientTimeout", "TCPConnector")},
           **{name: type(name, (Exception,), {}) for name in ("ClientError", "ClientResponseError", "ContentTypeError")})
    _light("certifi", where=lambda: None)
    _light("tzlocal", get_localzone=lambda: datetime.now().astimezone().tzinfo)


def _signing():
    _lighten()
    # What it finds wrong is in its answer; the whole story, not in Android's log.
    logging.getLogger("pyhanko").setLevel(logging.CRITICAL)
    logging.getLogger("pyhanko_certvalidator").setLevel(logging.CRITICAL)
    from app.core import signing
    return signing


def _name(name):
    fields = name.native
    value = fields.get("common_name") or fields.get("organization_name") or ""
    return ", ".join(value) if isinstance(value, list) else str(value)


def seen(certificate):
    """What the panel says of a certificate."""
    return {"name": _name(certificate.subject), "issuer": _name(certificate.issuer),
            "until": f"{certificate.not_valid_after:%d/%m/%Y}"}


class PhoneKey:
    """The certificates installed in Android, through the Java side."""

    def __init__(self, folder):
        self.order_file = Path(folder) / "papiro-certificado.txt"
        self.answer_file = Path(folder) / "papiro-certificado-hecho.txt"
        self._number = int(time.time() * 1000)  # never one used before
        self.given_up = False

    def ask(self, *lines, seconds):
        """The lines of the answer, or None: said no, or nobody answered."""
        self._number += 1
        self.given_up = False
        self.answer_file.unlink(missing_ok=True)
        partial = self.order_file.with_name(self.order_file.name + ".parcial")
        partial.write_text("\n".join((str(self._number), *lines)), encoding="utf-8")
        partial.replace(self.order_file)
        until = time.monotonic() + seconds
        while time.monotonic() < until and not self.given_up:
            with contextlib.suppress(OSError, UnicodeDecodeError):
                number, how, *rest = self.answer_file.read_text(encoding="utf-8").split("\n")
                if number == str(self._number):
                    self.answer_file.unlink(missing_ok=True)
                    return rest if how == "si" else None
            time.sleep(0.04)
        return None

    def choose(self):
        """Android's list: (alias, its certificate and the authorities), or None."""
        said = self.ask("elegir", seconds=CHOOSING_S)
        return (said[0], [base64.b64decode(line) for line in said[1:] if line]) if said else None

    def read(self, alias):
        said = self.ask("leer", alias, seconds=SIGNING_S)
        return [base64.b64decode(line) for line in said[1:] if line] if said else None

    def sign(self, alias, data, algorithm):
        said = self.ask("firmar", alias, algorithm, base64.b64encode(data).decode(), seconds=SIGNING_S)
        if not said:
            raise SigningError("Android did not sign")
        return base64.b64decode(said[0])


def phone_signer(phone, alias, ders):
    """pyHanko's signer for a certificate whose key stays inside Android."""
    signing = _signing()
    from asn1crypto import x509
    from pyhanko.sign.signers import Signer
    from pyhanko_certvalidator.registry import SimpleCertificateStore

    certificate, *others = [x509.Certificate.load(der) for der in ders]
    kind = certificate.public_key.algorithm
    java = {"rsa": "RSA", "ec": "ECDSA"}.get(kind)
    if java is None:
        raise NotForSigning(f"A key of a kind not used for signing: {kind}")

    class PhoneSigner(Signer):
        async def async_sign_raw(self, data, digest_algorithm, dry_run=False):
            size = certificate.public_key.byte_size
            if dry_run:  # only how long it is: Android is not bothered twice
                return bytes(size if kind == "rsa" else 2 * size + 9)
            return phone.sign(alias, data, f"{digest_algorithm.upper().replace('-', '')}with{java}")

    return PhoneSigner(signing_cert=certificate,
                       cert_registry=SimpleCertificateStore.from_certs(signing.build_chain(certificate, others)))


def trusted_authorities(folders=AUTHORITIES):
    """The ones Android trusts (FNMT among them), as asn1crypto certificates."""
    from asn1crypto import pem, x509

    for folder in folders:
        roots = []
        with contextlib.suppress(OSError):
            for file in Path(folder).iterdir():
                with contextlib.suppress(Exception):  # one that cannot be read: the others go on
                    data = file.read_bytes()
                    roots.append(x509.Certificate.load(pem.unarmor(data)[2] if pem.detect(data) else data))
        if roots:
            return roots
    return []


class Certified(QObject):
    changed = Signal()
    chosen = Signal()             # there is a certificate to sign with
    unlocked = Signal()           # its password is right: it can sign
    signed = Signal(str)          # the copy, already among the documents
    failed = Signal(str)          # why, a word: see _why
    checkedChanged = Signal()
    _in_screen = Signal(object)

    def __init__(self, reader, data, documents, authorities=AUTHORITIES):
        super().__init__()
        self.reader = reader
        self.folder = Path(data) / "certificado"
        self.documents = Path(documents)
        self.authorities = authorities
        self.phone = PhoneKey(data)
        self._busy, self._asked = "", 0
        self._signer = None      # ready to sign, with its password already given
        self._waiting = None     # the file just chosen, till its password is right
        self._places, self._report, self._checking = [], [], False
        self._apart = ThreadPoolExecutor(1, thread_name_prefix="certificado")
        self._in_screen.connect(lambda work: work())

    # ---- What there is to sign with. ----
    def _setting(self, name, default=""):
        return self.reader.settings.value("certificado/" + name, default)

    def _keep(self, **values):
        for name, value in values.items():
            self.reader.settings.setValue("certificado/" + name, value)

    @property
    def file(self):
        return self.folder / "certificado.p12"

    @Property(bool, constant=True)
    def inPhone(self):
        """Whether one installed in the phone can be used (not on a computer)."""
        return ON_PHONE

    @Property(str, notify=changed)
    def busy(self):
        """"", "abrir", "elegir" (Android's list is up) or "firmar"."""
        return self._busy

    @Property("QVariantMap", notify=changed)
    def certificate(self):
        """{"kind", "name", "issuer", "until", "file"}, or {}: none yet. One
        file just chosen has only its name till its password is given."""
        if self._waiting is not None:
            return {"kind": FILE, "name": "", "issuer": "", "until": "", "file": self._waiting[0]}
        kind = self._setting("tipo")
        if kind not in (FILE, PHONE) or (kind == FILE and not self.file.exists()):
            return {}
        return {"kind": kind, **{name: self._setting(name) for name in ("name", "issuer", "until", "file")}}

    @Property(bool, notify=changed)
    def ready(self):
        return self._signer is not None

    @Slot(str, result=bool)
    def takeFile(self, url):
        """The .p12 chosen: its password comes next."""
        data = bytes_of(url)
        if data is None:
            self.failed.emit("file")
            return False
        name = Path(QFileInfo(url).fileName() or QUrl(url).fileName() or "").name  # (Qt asks Android what it is called)
        # A .p12 is a DER sequence; anything else, said before asking for a password.
        if not data.startswith(b"\x30") or len(data) > MOST:
            self.failed.emit("notCertificate")
            return False
        self._waiting, self._signer = (name, data), None
        print("Certificado: archivo elegido", flush=True)
        self.changed.emit()
        return True

    @Slot()
    def takeFromPhone(self):
        def work():
            answer = self.phone.choose()
            if answer is None:
                return None
            alias, ders = answer
            signer = phone_signer(self.phone, alias, ders)
            _signing().check_usable(signer.signing_cert)
            return alias, signer

        def over(found):
            if found is None:
                return
            alias, self._signer = found
            self._waiting = None
            self.file.unlink(missing_ok=True)
            self._keep(tipo=PHONE, alias=alias, file="", **seen(self._signer.signing_cert))
            print("Certificado: uno del móvil", flush=True)
            self.chosen.emit()
        self._do("elegir", work, over)

    @Slot(str)
    def unlock(self, password):
        """Makes it ready to sign: a file, with its password; one of the
        phone needs none (Android asks for what it wants)."""
        waiting, kind, alias = self._waiting, self._setting("tipo"), self._setting("alias")

        def work():
            signing = _signing()
            if waiting is None and kind == PHONE:
                ders = self.phone.read(alias)
                if not ders:
                    raise LookupError("The certificate is not in the phone any more")
                signer = phone_signer(self.phone, alias, ders)
                signing.check_usable(signer.signing_cert)
                return signer
            self.folder.mkdir(parents=True, exist_ok=True)
            file = self.file
            if waiting is not None:
                file = self.folder / "nuevo.p12"
                file.write_bytes(waiting[1])
            try:
                signer = signing.load_p12_signer(file, password)
                if waiting is not None:  # its password is right: this one from now on
                    file.replace(self.file)
                return signer
            finally:
                if waiting is not None:
                    file.unlink(missing_ok=True)

        def over(signer):
            self._signer = signer
            if waiting is not None:
                self._waiting = None
                self._keep(tipo=FILE, alias="", file=waiting[0], **seen(signer.signing_cert))
            print("Certificado: abierto", flush=True)
            self.unlocked.emit()
        self._do("abrir", work, over)

    @Slot()
    def lock(self):
        """The password is not remembered: the next signature asks for it."""
        self._signer = None
        self.changed.emit()

    @Slot()
    def dropChosen(self):
        """The file just chosen, without a password yet, is let go."""
        self._waiting = None
        self.changed.emit()

    @Slot()
    def forget(self):
        self._signer = self._waiting = None
        self.file.unlink(missing_ok=True)
        self._keep(tipo="", alias="", name="", issuer="", until="", file="")
        self.changed.emit()

    # ---- How it is signed. ----
    @Slot(str, result=bool)
    def option(self, name):
        kept = self._setting(name, None)
        return SWITCHES[name] if kept is None else str(kept).lower() == "true"

    @Slot(str, bool)
    def setOption(self, name, on):
        if name in SWITCHES:
            self._keep(**{name: on})

    @Property("QVariantList", notify=changed)
    def places(self):
        """Those the document has for a signature: {"name", "page"}."""
        return [{"name": name, "page": page} for name, page, _box in self._places]

    @Slot()
    def lookForPlaces(self):
        self._places = []
        self.changed.emit()

        if not self.reader.forms.any:
            return

        def work():
            found, number = [], 0
            while True:
                with self.reader.lock:  # let go between pages: the screen draws them
                    document = self.reader.document
                    if number >= document.page_count:
                        return found
                    found += [(name, number, box) for name, box in sign_places(document, number)]
                number += 1
                time.sleep(0)

        def over(found):
            self._places = list(found)
            if found:
                print(f"Certificado: {len(found)} huecos de firma", flush=True)
        self._do("", work, over, quiet=True)

    @Slot(result=str)
    def look(self):
        """What a visible signature shows, as a picture to be placed."""
        if self._signer is None:
            return ""
        signing = _signing()
        page = signing.appearance(*BOX_SIZE, signing.signer_name(self._signer),
                                  datetime.now().astimezone().strftime("%d/%m/%Y %H:%M"), self._drawn())
        with pymupdf.open(stream=page, filetype="pdf") as doc:
            png = doc[0].get_pixmap(dpi=220).tobytes("png")
        return "data:image/png;base64," + base64.b64encode(png).decode()

    @Property(float, constant=True)
    def ratio(self):
        return BOX_SIZE[1] / BOX_SIZE[0]

    @Slot(int, result=float)
    def firstWidth(self, page):
        with self.reader.lock:
            return min(0.9, BOX_SIZE[0] / self.reader.document[page].rect.width)

    def _drawn(self):
        """The handwritten signature kept in the app, if it is wanted."""
        return my_signature.load(self.reader.forms.folder, my_signature.SIGNATURE) if self.option("drawn") else None

    @Property(bool, notify=changed)
    def hasDrawn(self):
        return my_signature.picture_path(self.reader.forms.folder, my_signature.SIGNATURE).exists()

    def _base(self):
        """The PDF as it is now, with what is not saved yet. One already
        signed gets it at the end, so that its signatures stay good."""
        self.folder.mkdir(parents=True, exist_ok=True)
        base = self.folder / f"base-{time.time_ns()}.pdf"
        with self.reader.lock:
            try:
                return Path(write_copy(self.reader.document, base, self.reader.password)).replace(base)
            finally:
                self.reader._go_on()

    @Slot(int, float, float, float)
    def signAt(self, page, fx, fy, width):
        """Visible, there: its corner and its width, as fractions of the page."""
        with self.reader.lock:
            shown = self.reader.document[page].rect
        x, y, w = fx * shown.width, fy * shown.height, width * shown.width
        self._sign(Visible(page, (x, y, x + w, y + w * self.ratio), self._drawn()))

    @Slot(int)
    def signInPlace(self, number):
        name, page, box = self._places[number]
        self._sign(Visible(page, box, self._drawn(), name))

    @Slot()
    def signUnseen(self):
        self._sign(None)

    def _sign(self, visible):
        signer = self._signer
        if signer is None:
            self.failed.emit("password")
            return
        server = DEFAULT_TIMESTAMP_SERVER if self.option("timestamp") else ""
        close = self.option("close")
        name = self.reader.name or "documento"
        password = self.reader.password

        def work():
            started = time.perf_counter()
            base = self._base()
            try:
                self.documents.mkdir(parents=True, exist_ok=True)
                signed = tr("-firmado")  # (also the desktop program's)
                bare = name.removesuffix("-firmado").removesuffix(signed)
                target = _free_name(self.documents, safe_name(bare + signed) + ".pdf")
                _signing().sign_pdf(base, target, signer, visible, server, password, close)
            finally:
                base.unlink(missing_ok=True)
            print(f"Firmado con certificado en {time.perf_counter() - started:.2f} s", flush=True)
            return target

        def over(target):
            self._signer = None  # the password was for this one
            self.signed.emit(str(target))
        self._do("firmar", work, over)

    def forMany(self, seen):
        """To sign many at once (app/varios.py): seen, in a corner of the last page."""
        signing = {"signer": self._signer, "how": seen, "png": self._drawn() if seen else None,
                   "server": DEFAULT_TIMESTAMP_SERVER if self.option("timestamp") else "", "close": self.option("close")}
        self.lock()  # the password was for these
        return signing

    # ---- What the signatures of the PDF are worth. ----
    @Property("QVariantList", notify=checkedChanged)
    def report(self):
        return self._report

    @Property(bool, notify=checkedChanged)
    def checking(self):
        return self._checking

    @Slot()
    def check(self):
        """The file as it was saved: what is not saved yet is not signed."""
        self._report, self._checking = [], True
        self.checkedChanged.emit()
        path, password = self.reader.path, self.reader.password

        def work():
            _signing()
            from app.core import signature_check
            return [self._told(one, signature_check) for one in signature_check.check_signatures(
                path, trusted_authorities(self.authorities), [], password)]

        def over(found):
            self._report, self._checking = found, False
            print(f"Firmas comprobadas: {len(found)}, valen {sum(one['good'] for one in found)}", flush=True)
            self.checkedChanged.emit()

        def wrong():
            self._checking = False
            self.checkedChanged.emit()
        self._do("", work, over, wrong=wrong)

    @staticmethod
    def _told(one, words):
        after = {words.UNCHANGED: "same", words.MORE_SIGNATURES: "signatures", words.FORM_FILLED: "filled",
                 words.ANNOTATED: "notes"}.get(one.after, "changed")
        return {"signer": one.signer, "issuer": one.issuer, "page": -1 if one.page is None else one.page,
                "when": one.signed_at.astimezone().strftime("%d/%m/%Y %H:%M") if one.signed_at else "",
                "stamped": one.timestamped, "intact": one.intact, "trusted": one.trusted, "after": after,
                "overstepped": one.overstepped, "good": one.good, "problem": bool(one.problem)}

    # ---- Apart from the screen, one thing after another. ----
    def _do(self, busy, work, over, quiet=False, wrong=None):
        if busy:
            if self._busy:
                return
            self._busy = busy
            self._asked += 1
            self.changed.emit()
        asked = self._asked

        def apart():
            found, why = None, ""
            try:
                found = work()
            except Exception as problem:  # said, never a dead screen
                why = self._why(problem)
                print(f"Certificado: no se pudo ({why}): {problem!r}", flush=True)

            def end():
                if busy:
                    if asked != self._asked:
                        return
                    self._busy = ""
                if why:
                    if wrong:
                        wrong()
                    if not quiet:
                        self.failed.emit(why)
                else:
                    over(found)
                self.changed.emit()
            self._in_screen.emit(end)
        self._apart.submit(apart)

    @staticmethod
    def _why(problem):
        for kind, word in ((CertificateExpired, "expired"), (NotForSigning, "notForSigning"), (NotAllowed, "notAllowed"),
                           (DocumentClosed, "closed"), (TimestampFailed, "timestamp"), (LookupError, "gone"),
                           (ImportError, "engine")):
            if isinstance(problem, kind):
                return word
        text = str(problem)
        if isinstance(problem, SigningError) and ("password" in text.lower() or "certificate file" in text):
            return "password"
        return "phone" if "Android" in text else "other"

    @Slot()
    def stop(self):
        """Android's list was left without an answer (the app was, too)."""
        if self._busy == "elegir":
            self.phone.given_up = True
            self._asked += 1
            self._busy = ""
            self.changed.emit()

    def close(self):
        self.phone.given_up = True
        self._apart.shutdown(wait=False, cancel_futures=True)
