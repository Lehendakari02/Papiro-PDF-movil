"""Varios archivos a la vez: joining, numbering, turning into others…

    python pruebas/probar_varios.py [folder for the screenshots]
"""

import shutil
import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, plain, wait
from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QColor, QImage

DATA.mkdir(exist_ok=True)


def paper(place, name, pages, **how):
    doc = pymupdf.open()
    for number in range(pages):
        page = doc.new_page(width=595, height=842)
        page.insert_text((60, 100), f"{name}, hoja {number + 1}: el plazo es de treinta días.", fontsize=14)
    doc.save(place / f"{name}.pdf", **how)
    return place / f"{name}.pdf"


import main  # noqa: E402

shutil.rmtree(main.DOCUMENTS, ignore_errors=True)
main.DOCUMENTS.mkdir(parents=True)
opened = paper(main.DOCUMENTS, "Contrato", 2)
paper(main.DOCUMENTS, "Anexo", 3)
closed = paper(DATA, "Cerrado", 1, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="x")
picture = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 300, 400), False)
picture.clear_with(200)
picture.save(DATA / "Foto.png")
(DATA / "nada.bin").write_bytes(b"\0\1\2nada")
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", opened)
work = s.reader.many
panel = lambda: s.window.findChild(QObject, "manyPanel")  # noqa: E731


def rows():
    return [d["name"] for d in work.added] + [d["name"] for d in s.reader.documents()]


def choose(*names):
    for name in names:
        s.tap(f"varios-archivo-{rows().index(name)}", 0.3)


def tick(*names):
    """Down the list if it is there."""
    for name in names:
        area, item = s.item("varios-tareas"), s.item(f"varios-{name}")
        top = item.mapToItem(area.property("contentItem"), 0, 0).y()
        area.setProperty("contentY", max(0, min(top - 60, area.property("contentHeight") - area.height())))
        wait(0.2)
        s.tap(f"varios-{name}", 0.3)


def begin():
    s.tap("menu-abrir", 0.8) if s.seen("menu-abrir") else s.tap("abrir", 0.8)
    s.tap("varios", 0.8)


def go():
    s.tap("varios-seguir", 0.3)
    return wait(30, lambda: panel().property("step") == 2)


begin()
check(s.popup("manyPanel") and not s.popup("documents"), "«Varios a la vez» se abre")
check(not s.item("varios-seguir").property("enabled"), "sin elegir ninguno, no se sigue")
s.shot("r1-cuales")
work.add([QUrl.fromLocalFile(str(p)).toString() for p in (DATA / "Foto.png", DATA / "nada.bin")])
check(wait(10, lambda: len(work.added) == 1), "una foto del móvil; lo que no se entiende, no")
wait(0.4)
check("no se puede leer" in panel().property("trouble"), "y lo dice")
s.shot("r2-traidos")
choose("Anexo", "Contrato")
check([p.rsplit("/", 1)[1] for p in plain(panel().property("chosen"))] == ["Foto.png", "Anexo.pdf", "Contrato.pdf"], "en el orden en que se tocan")
s.shot("r3-elegidos")
s.tap("varios-seguir", 0.6)
check(panel().property("step") == 1, "qué hacer con ellos")
s.shot("r4-que")
tick("unir", "numerar")
s.shot("r5-marcadas")
check(go(), "unir y numerar")
wait(0.4)
s.shot("r6-hecho")
check(work.madeCount == 1 and work.outcomes[0]["result"] == "hecho", f"uno solo ({work.outcomes})")
with pymupdf.open(work._made[0]) as doc:
    texts = [page.get_text() for page in doc]
    check(doc.page_count == 6 and "Anexo, hoja 1" in texts[1] and "Contrato, hoja 2" in texts[5], "la foto, el anexo y el contrato")
    check([t.strip().splitlines()[-1] for t in texts] == list("123456"), "numerados del 1 al 6")
check(work.resultName == "Foto y 2 más.pdf", f"con su nombre ({work.resultName})")
s.tap("varios-dejar", 0.8)
check((main.DOCUMENTS / "Foto y 2 más.pdf").exists(), "queda en «Tus documentos»")
check(not s.popup("manyPanel") and not work.added, "y se cierra")

# ---- Each one its copy: numbers that go on, Word, a password. ----
begin()
check(plain(panel().property("works")) == ["unir", "numerar"], "recuerda lo de la última vez")
work.add([QUrl.fromLocalFile(str(closed)).toString()])
wait(5, lambda: len(work.added) == 1)
wait(0.4)
choose("Contrato", "Anexo")
s.tap("varios-seguir", 0.6)
tick("unir", "a-word", "contrasena")
check(not s.item("varios-seguir").property("enabled"), "sin contraseña escrita, no se empieza")
s.item("varios-clave").setProperty("text", "clave1")
wait(0.3)
s.shot("r7-clave")
check(go(), "numerar, Word y contraseña")
wait(0.4)
s.shot("r8-resultado")
results = {one["name"]: one["result"] for one in work.outcomes}
check(results == {"Cerrado": "contraseña", "Contrato": "hecho", "Anexo": "hecho"}, f"lo que no se puede, lo dice; los demás siguen ({results})")
check(sorted(p.name for p in work._made) == ["Anexo.docx", "Anexo.pdf", "Contrato.docx", "Contrato.pdf"], f"un PDF y un Word de cada uno ({[p.name for p in work._made]})")
with pymupdf.open(next(p for p in work._made if p.name == "Anexo.pdf")) as doc:
    check(doc.needs_pass and doc.authenticate("clave1"), "con contraseña")
    check(doc[0].get_text().strip().splitlines()[-1] == "3", "y los números siguen de uno a otro")
s.tap("varios-compartir", 0.4)
check(main.SHARE.read_text().split("\n")[:-1] == sorted(p.name for p in work._made) or len(main.SHARE.read_text().split()) == 4, "se comparten los cuatro")
zipped = DATA / "todo.zip"
check(work.save(QUrl.fromLocalFile(str(zipped)).toString()) and zipped.stat().st_size > 1000, "o se guardan en un .zip")
s.window.goBack()
wait(0.3)
check(panel().property("step") == 1, "Atrás vuelve a qué hacer")
s.window.goBack()
s.window.goBack()
wait(0.4)
check(not s.popup("manyPanel"), "y acaba por cerrarlo")

# ---- Signing them, with the test certificate. ----
P12 = ROOT / "papiro" / "tests" / "ejemplos" / "certificado-prueba.p12"
s.reader.certified.forget()
begin()
panel().setProperty("works", [])
choose("Contrato", "Anexo")
s.tap("varios-seguir", 0.6)
tick("firmar")
check(s.seen("varios-certificado") and not s.item("varios-seguir").property("enabled"), "firmar pide un certificado")
s.shot("r10-certificado")
s.reader.certified.takeFile(QUrl.fromLocalFile(str(P12)).toString())
wait(0.4)
s.item("varios-secreto").setProperty("text", "no es")
s.tap("varios-seguir", 0.3)
check(wait(10, lambda: "contraseña" in panel().property("trouble")), "con otra contraseña, lo dice")
s.item("varios-secreto").setProperty("text", "prueba")
wait(0.3)
s.shot("r11-firmar")
check(go(), "y con la suya, firma")
wait(0.4)
s.shot("r12-firmados")
check([one["notes"] for one in work.outcomes] == [["firmar"]] * 2, f"los dos ({work.outcomes})")
from app.core import signature_check  # noqa: E402
for path in work._made:
    found = signature_check.check_signatures(path, [], [], None)
    with pymupdf.open(path) as doc:
        check(len(found) == 1 and found[0].intact and found[0].page == doc.page_count - 1, f"{path.name}: una firma entera, en la última página")
check(not s.reader.certified.ready, "y la contraseña no se queda")
s.window.goBack()
s.window.goBack()
s.window.goBack()
wait(0.4)
s.reader.certified.forget()

# ---- Two photos sent from another app: one PDF. ----
paths = []
for i in range(2):
    file = main.DOCUMENTS / main.ARRIVING / "varios-1" / str(i) / "imagen.jpg"
    file.parent.mkdir(parents=True)
    picture = QImage(300, 200, QImage.Format.Format_RGB32)
    picture.fill(QColor("#8db4e2"))
    picture.save(str(file), "JPEG")
    paths.append(str(file))
main.SEVERAL.write_text("\n".join(paths) + "\n", encoding="utf-8")
check(wait(8, lambda: panel() is not None and panel().property("opened") and panel().property("step") == 1), "varias fotos compartidas: pregunta qué hacer")
check(plain(panel().property("works")) == ["unir"], "juntarlas, lo primero")
s.shot("r13-compartidas")
check(go() and work.outcomes[0]["files"] == 1, "y sale un PDF")
check(not (main.DOCUMENTS / main.ARRIVING / "varios-1").exists(), "sin dejar nada por el camino")
s.window.goBack()
s.window.goBack()
s.window.goBack()
wait(0.4)

# ---- A photo alone becomes a PDF; stopping. ----
begin()
work.add([QUrl.fromLocalFile(str(DATA / "Foto.png")).toString()])
wait(5, lambda: len(work.added) == 1)
panel().setProperty("works", [])
s.tap("varios-seguir", 0.6)
s.shot("r9-foto")
check(go() and work.resultName == "Foto.pdf", f"una foto, a PDF ({work.outcomes})")
s.window.goBack()
wait(0.3)
work.start([str(opened)] * 40, ["comprimir"], {}, "")
wait(0.05)
work.stop()
wait(1.0)
check(work.count == 0 and panel().property("step") == 1, "se puede parar")
s.window.goBack()
s.window.goBack()
wait(0.3)
work.forget()
check(wait(5, lambda: not work.folder.exists()), "al cerrar no queda nada en el móvil")
finish()
