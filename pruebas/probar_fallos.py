"""When something goes wrong: said, written down, and nothing is lost.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_fallos.py [CARPETA]
"""

import sys
import time

import pymupdf
from pantalla import DATA, LOG, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QObject, QSize, QUrl
from PySide6.QtGui import QGuiApplication

import documentos
import fallos
import main
from app.core import clean_copy, combine, personal_data, prepare_send

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", ROOT / "pruebas" / "boe.pdf")


def notice():
    return s.window.findChild(QObject, "notice").property("message")


def broken(*_args, **_more):
    raise RuntimeError("roto a propósito")


# ---- What nobody thought of. ----
faults = s.opener.faults = fallos.Faults(DATA)
faults.watch()
faults.happened.connect(lambda: s.reader.fault.emit())
marks = s.reader.marks
real, marks.document = marks.document, None
check(not marks.addNote.__self__._do(type("Roto", (), {"apply": broken, "to_dict": dict})()), "un cambio que revienta no se da por hecho")
marks.document = real
check(wait(3, lambda: "Algo ha fallado" in notice()), f"un fallo no previsto se dice ({notice()})")
s.shot("fallo")
s.tap("deshacer-aviso")
report = QGuiApplication.clipboard().text()
check("RuntimeError: roto a propósito" in report and "Papiro PDF " in report, "y se copia un informe con lo que ha pasado")
check("Informe copiado" in notice(), "que dice que no se envía solo")
apart = fallos.Apart("prueba")
apart.submit(broken)
wait(0.5)
check(faults._log().entries()[-1].details.count("roto a propósito") >= 1, "lo que falla en segundo plano también se apunta")

# ---- Nothing stays waiting for ever. ----
kept = clean_copy.look, prepare_send.look, combine.split, main.search_document
clean_copy.look = prepare_send.look = combine.split = main.search_document = broken
s.reader.cleaning.look()
check(wait(5, lambda: dict(s.reader.cleaning.found).get("trouble")), "una copia que no se puede mirar se dice")
told = []
s.reader.sending.failed.connect(told.append)
s.reader.sending.look()
check(wait(5, lambda: told == ["other"]), "preparar para enviar, también")
s.reader.pageWork.failed.connect(told.append)
s.reader.pageWork.extract([0], "hoja")
check(wait(5, lambda: len(told) == 2 and not s.reader.pageWork.busy), "sacar páginas no se queda a medias")
over = []
s.reader.searchFinished.connect(lambda *what: over.append(what))
s.reader.search("artículo")
check(wait(5, lambda: bool(over)), "una búsqueda que revienta acaba")
clean_copy.look, prepare_send.look, combine.split, main.search_document = kept

# ---- What comes from other apps. ----
(DATA / "papiro-trae.txt").write_text("Apuntes de Drive.pdf", encoding="utf-8")
check(wait(6, lambda: notice() == "Trayendo «Apuntes de Drive.pdf»…"), f"lo que tarda en llegar se dice ({notice()})")
(DATA / "papiro-trae.txt").unlink()
(DATA / "papiro-fallo.txt").write_text("unreachable\nApuntes de Drive.pdf", encoding="utf-8")
check(wait(3, lambda: notice().startswith("No ha llegado «Apuntes")) and not (DATA / "papiro-fallo.txt").exists(),
      f"y lo que no llega, también ({notice()})")
long = "Resolución de la convocatoria " * 12 + ".pdf"
(DATA / "fuera").mkdir()
(DATA / "fuera" / "corto.pdf").write_bytes((ROOT / "pruebas" / "boe.pdf").read_bytes())
name = documentos.fitting(long)
check(len(name.encode()) <= 180 and name.endswith(".pdf"), "un nombre larguísimo se acorta, con su final")
check(documentos.fitting("..oculto\n.pdf") == "oculto_.pdf", "y no queda escondido ni con saltos de línea")

# ---- A very long page (a web page, a receipt). ----
with pymupdf.open() as doc:
    page = doc.new_page(width=400, height=14000)
    for y in range(60, 13900, 40):
        page.insert_text((40, y), f"Línea a la altura {y}", fontsize=14)
    doc.new_page()
    doc.save(DATA / "fuera" / "recibo.pdf")
s.open(DATA / "fuera" / "recibo.pdf")
wait(1.5)
drawn = [line for line in LOG if line.startswith("Dibujada la página 1:")][-1]
check(int(drawn.split(": ")[1].split()[0]) == 172, f"una página larguísima no se dibuja entera a todo tamaño ({drawn})")
check(any(line.startswith("Trozo de la página 1") for line in LOG), "pero lo que se ve, nítido, sin ampliar")
s.shot("pagina-larguisima")

# ---- Scans do not pile up in the memory. ----
emptied = []
shrink, pymupdf.TOOLS.store_shrink = pymupdf.TOOLS.store_shrink, emptied.append
images = s.reader.images
images._scans = {page.xref: 25_000_000 for page in s.reader.document}
for _ in range(4):
    images.requestImage("page/claro/1/50", QSize(), None)
pymupdf.TOOLS.store_shrink = shrink
check(emptied == [100] * 2, f"los escaneados no se acumulan en la memoria ({emptied})")

# ---- Changes that cannot be put back. ----
with pymupdf.open() as doc:
    doc.new_page()
    doc.save(DATA / "fuera" / "una.pdf")
s.open(DATA / "fuera" / "una.pdf")
check(s.reader.marks.addNote(0, 0.3, 0.3, "apunte"), "una nota sin guardar")
from app.core import notes  # noqa: E402

apply, notes.AddNote.apply = notes.AddNote.apply, broken
s.open(DATA / "fuera" / "una.pdf")
check(s.reader.name == "una" and s.reader.lostChanges == 1, "si no se puede volver a poner, el PDF se abre igual")
check("no se ha podido recuperar" in notice(), f"y se dice ({notice()})")
s.shot("cambio-apartado")
check(len(s.reader.setAside()) == 1, "el cambio sigue entre los apartados")
check(s.reader.bringBack(0) == 0 and len(s.reader.setAside()) == 1, "y ahí se queda mientras no se pueda poner")
notes.AddNote.apply = apply
check(s.reader.bringBack(0) == 1 and s.reader.marks.count(0) == 1, "después, vuelve")
finish()
