"""«Firmar con certificado» and «Comprobar firmas»: with the test certificate,
a file and one that plays being inside the phone.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_certificado.py [CARPETA]
"""

import base64
import sys
import threading
import time

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QObject, QUrl

import papiro_core  # noqa: F401
import certificado

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
P12 = ROOT / "papiro" / "tests" / "ejemplos" / "certificado-prueba.p12"
certificado._signing()  # (pyHanko may be named from here on, without aiohttp)
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter  # noqa: E402
from pyhanko.sign import fields  # noqa: E402

plain = DATA / "contrato.pdf"
with pymupdf.open() as doc:
    for n in range(3):
        doc.new_page().insert_text((72, 90), f"Contrato, hoja {n + 1}", fontsize=20)
    doc.save(plain)
spots = DATA / "con huecos.pdf"
with plain.open("rb") as source, spots.open("wb") as out:
    writer = IncrementalPdfFileWriter(source)
    for name, box in (("Firma del trabajador", (72, 600, 262, 670)), ("Firma de la empresa", (330, 600, 520, 670))):
        fields.append_signature_field(writer, fields.SigFieldSpec(name, on_page=0, box=box))
    writer.write(out)


def says(name="certificado-dice"):
    return s.window.findChild(QObject, name).property("text")


def panel():
    return s.window.findChild(QObject, "certificatePanel")


def ask():
    s.tap("documento", 0.8)
    s.tap("menu-certificado", 0.8)
    check(s.popup("certificatePanel"), "el menú abre «Firmar con certificado»")


def password(text):
    s.window.findChild(QObject, "certificado-contrasena").setProperty("text", text)
    wait(0.2)


def opened(name):
    return wait(20, lambda: s.reader.name == name and s.popup("certificatePanel") is False or s.reader.name == name)


def reports():
    s.tap("documento", 0.8)
    s.tap("menu-firmas", 0.5)
    check(s.popup("signaturesPanel"), "el menú abre «Comprobar firmas»")
    wait(20, lambda: not s.reader.certified.checking)
    wait(0.5)
    return s.reader.certified.report


s.open(plain)
work = s.reader.certified
check(not work.certificate, "al principio no hay certificado")
ask()
s.shot("k1-sin-certificado")
check(not work.takeFile(QUrl.fromLocalFile(str(plain)).toString()) and "p12" in says(), f"un PDF no es un certificado ({says()})")
check(work.takeFile(QUrl.fromLocalFile(str(P12)).toString()), "se elige el archivo")
wait(0.4)
password("mala")
s.tap("certificado-seguir", 0.3)
check(wait(10, lambda: "contraseña" in says()), f"con otra contraseña, se dice ({says()})")
s.shot("k2-contrasena-mala")
check(not work.file.exists() and not list(work.folder.iterdir()), "y no se guarda nada")
s.reader.marks.addNote(0, 0.6, 0.3, "Sin guardar todavía")
password("prueba")
s.tap("certificado-seguir", 0.3)
check(wait(10, lambda: s.window.property("placing") == "certificado"), "con la suya, a elegir el sitio")
check(work.file.exists() and "PRUEBA" in work.certificate["name"], f"queda para otra vez ({work.certificate['name']})")
check(b"prueba" not in (DATA / "ajustes.ini").read_bytes() if (DATA / "ajustes.ini").exists() else True, "la contraseña no")
wait(0.4)
s.shot("k3-colocar")
s.tap_at(s.bring(0, 0.4, 0.5), 0.4)
s.tap("firma-poner", 0.2)
check(opened("contrato-firmado"), "la copia firmada se abre")
wait(0.8)
s.shot("k4-firmado")
check(s.reader.signed and s.reader.pageCount == 3, "y es un PDF firmado")
check(len(list(s.reader.marks.document[0].annots())) == 1, "con lo que estaba sin guardar")
check(not list(work.folder.glob("base-*")), "sin dejar copias escondidas")
found = reports()
check(len(found) == 1 and found[0]["intact"] and found[0]["after"] == "same", f"la firma está entera ({found})")
check(not found[0]["trusted"] and not found[0]["good"], "de una autoridad que no se conoce")
s.shot("k5-comprobar")
s.back()

# Unseen, and nothing may change after it.
s.open(plain)
work = s.reader.certified
ask()
s.tap("certificado-visible", 0.3)
s.item("certificado-cerrar") and s.reader.certified.setOption("close", True)
password("prueba")
s.tap("certificado-seguir", 0.2)
check(opened("contrato-firmado (2)"), "sin que se vea: se firma sin elegir sitio")
wait(0.5)
work = s.reader.certified
ask()
password("prueba")
s.tap("certificado-seguir", 0.2)
check(wait(20, lambda: "ningún cambio" in says()), f"cerrado: no admite otra firma ({says()})")
s.shot("k6-cerrado")
s.back()
work.setOption("close", False)
work.setOption("visible", True)

# In the places the document has for it.
s.open(spots)
wait(0.8)
s.shot("k7-huecos")
s.tap_at(s.bring(0, 0.25, 0.25), 0.8)
check(s.popup("certificatePanel") and wait(5, lambda: panel().property("inPlace") == 0), "tocar el hueco del trabajador lo elige")
s.shot("k8-en-el-hueco")
password("prueba")
s.tap("certificado-seguir", 0.2)
check(opened("con huecos-firmado"), "se firma en él")
wait(0.8)
s.shot("k9-hueco-firmado")
check([one["name"] for one in s.reader.forms.signPlaces(0)] == ["Firma de la empresa"], "queda el de la empresa")

# One inside the phone: Android's part is played here.
signing = certificado._signing()
inside = signing.load_p12_signer(P12, "prueba")
done = []


def android():
    order = DATA / "papiro-certificado.txt"
    while not done:
        time.sleep(0.03)
        if not order.exists():
            continue
        number, what, *rest = order.read_text(encoding="utf-8").split("\n")
        order.unlink()
        if what in ("elegir", "leer"):
            answer = ["Mi FNMT", base64.b64encode(inside.signing_cert.dump()).decode()]
        else:
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
            check(rest[1] == "SHA256withRSA", f"se pide como lo llama Java ({rest[1]})")
            key = serialization.load_der_private_key(inside.signing_key.dump(), None)
            answer = [base64.b64encode(key.sign(base64.b64decode(rest[2]), PKCS1v15(), hashes.SHA256())).decode()]
        partial = DATA / "contesta.parcial"
        partial.write_text("\n".join([number, "si", *answer]), encoding="utf-8")
        partial.replace(DATA / "papiro-certificado-hecho.txt")


threading.Thread(target=android, daemon=True).start()
work = s.reader.certified
ask()
s.tap("certificado-otro", 0.4)
check(work.file.exists(), "elegir otro no quita el que hay")
s.shot("k14-otro")
s.tap("certificado-quitar", 0.4)
check(not work.certificate and not work.file.exists(), "quitarlo, sí")
work.takeFromPhone()
check(wait(10, lambda: work.certificate.get("kind") == "movil"), "se elige uno del móvil")
s.tap("certificado-otro-sitio", 0.2) if s.item("certificado-otro-sitio") else None
s.tap("certificado-hueco-0", 0.4)
s.shot("k10-del-movil")
s.tap("certificado-seguir", 0.2)
check(opened("con huecos-firmado (2)"), "la segunda firma, con la clave dentro de Android")
wait(0.6)
found = reports()
check(len(found) == 2 and all(one["intact"] and not one["overstepped"] for one in found)
      and found[0]["after"] in ("signatures", "filled"), f"las dos valen ({[(one['intact'], one['after']) for one in found]})")
s.shot("k11-dos-firmas")
done.append(1)
s.back()

# A file closed the old way (RC2), as Windows and some browsers still do.
old = signing.load_p12_signer(ROOT / "pruebas" / "certificado-antiguo.p12", "prueba")
check(old.signing_cert.dump() == inside.signing_cert.dump(), "un .p12 de los antiguos también se abre")

# Known authorities, and a PDF changed after it was signed.
from asn1crypto import pem  # noqa: E402

folder = DATA / "autoridades"
folder.mkdir()
(folder / "a.0").write_bytes(pem.armor("CERTIFICATE", inside.signing_cert.dump()))
check(len(certificado.trusted_authorities([DATA / "nada", folder])) == 1, "las autoridades se leen como las guarda Android")
s.reader.certified.authorities = [folder]
found = reports()
check(all(one["trusted"] and one["good"] for one in found), "con una autoridad conocida, valen")
s.shot("k12-valen")
s.back()
changed = DATA / "tocado.pdf"
data = bytearray((ROOT / "papiro" / "tests" / "ejemplos" / "firmado.pdf").read_bytes())
at = data.find(b"stream") + 30
data[at] ^= 1
changed.write_bytes(data)
s.open(changed)
wait(0.5)
found = reports()
check(len(found) == 1 and not found[0]["intact"], "uno tocado por dentro: no vale")
s.shot("k13-tocado")
s.back()
check(s.reader.certified.reader is s.reader, "sigue en pie")
finish()
