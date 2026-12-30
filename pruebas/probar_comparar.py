"""Comparar with another version, and the files a PDF carries inside.

    python pruebas/probar_comparar.py [folder for the screenshots]
"""

import sys
from pathlib import Path

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QObject, QUrl

DATA.mkdir(exist_ok=True)
FIRST = ["Contrato de alquiler", "El plazo será de treinta días hábiles desde la firma.", "La renta se paga por adelantado cada mes.",
         "Los gastos de luz corren a cargo del inquilino.", "No se admiten animales de compañía en la vivienda."]
SECOND = [FIRST[0], FIRST[1].replace("treinta", "cuarenta"), FIRST[2], FIRST[4], "La fianza se devuelve al terminar el contrato."]


def contract(name, lines, **how):
    doc = pymupdf.open()
    for number in range(3):
        page = doc.new_page(width=595, height=842)
        for row, words in enumerate(lines if number == 1 else [f"Hoja {number + 1}, igual en las dos."]):
            page.insert_text((60, 100 + 60 * row), words, fontsize=14)
    doc.save(DATA / name, **how)
    return QUrl.fromLocalFile(str(DATA / name)).toString()


old = contract("antes.pdf", FIRST)
contract("ahora.pdf", SECOND)
closed = contract("cerrado.pdf", FIRST, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="clave", owner_pw="clave")
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", DATA / "ahora.pdf")
work = s.reader.comparing


def ask():
    s.tap("documento", 0.8)
    s.tap("menu-comparar", 0.8)
    check(s.popup("comparePanel") and s.whole("comparar-elegir"), "«Comparar con otro» se abre")


ask()
s.shot("p1-comparar")
work.start(old, True, "")
check(wait(15, lambda: work.changes), "compara")
wait(0.6)
kinds = [one["kind"] for one in work.changes]
check(kinds == ["changed", "removed", "added"], f"dice lo cambiado, lo quitado y lo añadido ({[(c['kind'], c['old'], c['new']) for c in work.changes]})")
check([one["page"] for one in work.changes] == [1, 1, 1] and all(one["rects"] for one in work.changes), "cada uno en su sitio")
s.shot("p2-cambios")
s.tap("cambio-0", 1.0)
check(s.state("comparing") and not s.popup("comparePanel") and s.page == 1 and s.seen("cambio"), "tocar uno lo enseña en su página")
s.shot("p3-uno")
s.tap("cambio-despues", 1.0)
check(s.state("changeNow") == 1 and s.whole("cambio-lista"), "«Siguiente»")
s.shot("p4-quitado")
s.tap("cambio-lista", 0.8)
check(s.popup("comparePanel"), "la lista vuelve")
s.back()
check(s.state("comparing") and not s.popup("comparePanel"), "Atrás la cierra, y sigue comparando")
s.window.goBack()
wait(0.4)
check(not s.state("comparing") and not work.changes, "y otra vez, termina")

# ---- With a password; the same; what is not a PDF. ----
ask()
work.start(closed, True, "")
check(wait(10, lambda: s.whole("comparar-seguir")), "si pide contraseña, la pregunta")
s.item("comparar-clave").setProperty("text", "clave")
s.shot("p5-clave")
s.tap("comparar-seguir", 0.2)
check(wait(10, lambda: len(work.changes) == 3), "y con ella, compara")
s.back()
ask()
work.start(QUrl.fromLocalFile(str(DATA / "ahora.pdf")).toString(), True, "")
check(wait(10, lambda: s.window.findChild(QObject, "comparePanel").property("found") is not None) and not work.changes, "dos iguales dicen lo mismo")
wait(0.3)
s.shot("p6-iguales")
s.back()
(DATA / "nada.pdf").write_text("esto no es un PDF")
ask()
work.start(QUrl.fromLocalFile(str(DATA / "nada.pdf")).toString(), True, "")
check(wait(10, lambda: s.window.findChild(QObject, "comparePanel").property("trouble") != ""), "lo que no es un PDF, lo dice")
s.back()

# ---- Archivos adjuntos. ----
files = s.reader.attached
s.tap("documento", 0.8)
s.tap("menu-adjuntos", 0.8)
check(s.popup("filesPanel") and not files.files and s.whole("adjunto-poner"), "«Archivos adjuntos», sin ninguno")
s.shot("p7-sin-adjuntos")
(DATA / "cuentas de enero.csv").write_text("a;b\n1;2\n", encoding="utf-8")
files.add(QUrl.fromLocalFile(str(DATA / "cuentas de enero.csv")).toString())
check(wait(5, lambda: len(files.files) == 1) and files.files[0]["name"] == "cuentas de enero.csv", "se adjunta un archivo")
(DATA / "juego.apk").write_bytes(b"PK")
files.add(QUrl.fromLocalFile(str(DATA / "juego.apk")).toString())
check(wait(5, lambda: len(files.files) == 2) and files.files[1]["program"], "y se avisa de los que son un programa")
wait(0.4)
s.tap("adjunto-1", 0.5)
s.shot("p8-adjuntos")
check(s.whole("adjunto-compartir") and s.whole("adjunto-guardar"), "se puede abrir, compartir o guardar")
s.tap("adjunto-quitar", 0.6)
check(len(files.files) == 1, "«Quitar» lo quita")
s.reader.marks.undo()
wait(0.3)
check(len(files.files) == 2, "y «Deshacer» lo devuelve")
target = Path(s.folder) / "fuera.csv"
check(files.save(0, QUrl.fromLocalFile(str(target)).toString()) and target.read_text(encoding="utf-8") == "a;b\n1;2\n", "sale igual que entró")
check(files.share(0), "se comparte")
s.back()
s.reader.save()
wait(5, lambda: not s.reader.saving and not s.reader.marks.changed)
with pymupdf.open(DATA / "ahora.pdf") as doc:
    check(doc.embfile_count() == 2, "y queda en el PDF al guardar")
finish()
