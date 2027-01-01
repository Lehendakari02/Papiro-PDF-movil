"""Opening what is not a PDF: Word, Excel, a photo, a file with no use.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_otros.py [CARPETA]
"""

import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QColor, QImage

import main
import papiro_core  # noqa: F401

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
kept = main.DOCUMENTS
office = ROOT / "papiro" / "tests" / "ejemplos" / "office"
opener = s.opener
place = DATA / "fuera"
place.mkdir()


def ask(path):
    before = opener.engine
    opener.engine.reader.openUrl(QUrl.fromLocalFile(str(path)).toString())
    return wait(30, lambda: opener.engine is not before)


def notice():
    return opener.engine.rootObjects()[0].findChild(QObject, "notice").property("message")


def arrived():
    return [p.name for p in (kept / main.ARRIVING).iterdir()]


with pymupdf.open() as doc:
    doc.new_page().insert_text((72, 90), "Carta a la comunidad", fontsize=14)
    doc.save(place / "carta.pdf")
said = []
s.reader.turning.connect(said.append)
check(ask(office / "gastos.xls"), "un Excel se abre")
check(said == ["gastos.xls"], f"y mientras, dice qué hace ({said})")
check(opener.engine.reader.name == "gastos" and (kept / "gastos.pdf").exists(), "como un PDF más de la app")
check(opener.engine.reader.pageCount >= 1 and arrived() == [], f"sin dejar nada a medias ({arrived()})")
first = opener.engine.reader.path
check(ask(office / "gastos.xls") and opener.engine.reader.path == first and len(list(kept.glob("gastos*.pdf"))) == 1,
      "otra vez el mismo: el mismo PDF, no otro")
check(ask(office / "apuntes.doc") and "apuntes" in opener.engine.reader.name, "un Word antiguo")
check(ask(office / "tema.ppt"), "un PowerPoint")

photo = QImage(400, 200, QImage.Format.Format_RGB32)
photo.fill(QColor("#8db4e2"))
photo.save(str(place / "Foto.jpg"), "JPEG")
check(ask(place / "Foto.jpg") and opener.engine.reader.pageCount == 1, "una foto")

now = opener.engine
(place / "cosa.zip").write_bytes(b"\x00\x01nada" * 50)
now.reader.openUrl(QUrl.fromLocalFile(str(place / "cosa.zip")).toString())
check(wait(5, lambda: "cosa.zip" in notice()) and opener.engine is now, f"lo que no sabe abrir, lo dice ({notice()})")
(place / "rota.docx").write_bytes(b"PK\x03\x04" + b"word/" * 50)
now.reader.openUrl(QUrl.fromLocalFile(str(place / "rota.docx")).toString())
check(wait(10, lambda: "rota.docx" in notice()), f"y lo dañado ({notice()})")

# Sent from another app, with no ending in its name.
sent = kept / main.ARRIVING / "Factura 3.2"
sent.write_bytes((place / "carta.pdf").read_bytes())
main.INBOX.write_text(f"{sent}\ncontent://x\n", encoding="utf-8")
check(wait(5, lambda: opener.engine is not now) and (kept / "Factura 3.2.pdf").exists(), "un PDF sin .pdf en el nombre")
now = opener.engine
sent = kept / main.ARRIVING / "roto.pdf"
sent.write_bytes(b"%PDF-1.7 y nada mas")
main.INBOX.write_text(f"{sent}\ncontent://x\n", encoding="utf-8")
check(wait(5, lambda: "roto.pdf" in notice()) and not (kept / "roto.pdf").exists(), "un PDF dañado no se queda en la lista")
check(arrived() == [], "y no queda nada por el camino")
finish()
