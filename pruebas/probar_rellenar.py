"""Filling in a form with the finger, and signing.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_rellenar.py [CARPETA]
"""

import shutil
import sys

import pymupdf
from pantalla import DATA, LOG, ROOT, Screen, check, finish, main, wait
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage

from app.core.forms import page_fields

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "formulario.pdf"
shutil.copy(ROOT / "papiro" / "tests" / "ejemplos" / "formulario.pdf", work)
s.open(work)
forms = s.reader.forms
check(s.state("hasForm"), "se sabe que tiene formulario")
fields = [dict(f) for f in forms.fields(0)]
print([(f["kind"], f["title"], f["value"], f["multiline"]) for f in fields])
wait(0.5)
s.shot("r1-formulario")


def field(kind, multiline=False):
    return next(f for f in forms.fields(0) if f["kind"] == kind and f["multiline"] == multiline)


def touch_field(f, pause=1.2):
    r = f["rect"]
    s.tap_at(s.bring(0, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2), pause)


def value(name):
    return next(f["value"] for f in forms.fields(0) if f["name"] == name)


# ---- The form. ----
text = field("text")
touch_field(text)
check(s.popup("fieldEditor"), "tocar un hueco abre dónde escribir")
check(s.whole("campo-listo"), "con sus botones enteros en la pantalla")
s.write("Ane Ibarra")
s.shot("r2-escribir")
s.tap("campo-siguiente", 0.8)
check(value(text["name"]) == "Ane Ibarra", "«Siguiente» guarda lo escrito")
check(s.popup("fieldEditor") and any(line.startswith("Campo: ") and line != f"Campo: {text['title']}" for line in LOG),
      "y pasa al siguiente hueco")
s.back()
check(not s.popup("fieldEditor"), "atrás lo cierra")
touch_field(text)
s.write(" Ruiz")
s.back()
wait(0.3)
check(value(text["name"]) == "Ane Ibarra Ruiz", "atrás no pierde lo escrito")
touch_field(text)
s.write(" NO")
s.tap("campo-cancelar", 0.8)
check(value(text["name"]) == "Ane Ibarra Ruiz", "«Cancelar» lo deja como estaba")
s.reader.marks.undo()
check(value(text["name"]) == "Ane Ibarra", "se puede deshacer")
s.reader.marks.redo()
if any(f["kind"] == "check" for f in fields):
    box = field("check")
    touch_field(box, 0.9)
    check(field("check")["checked"] != box["checked"], "un toque marca la casilla")
    check(s.state("barsShown") and not s.popup("fieldEditor"), "sin abrir nada")
for kind in ("combo", "list"):
    if any(f["kind"] == kind for f in fields):
        chosen = field(kind)
        touch_field(chosen)
        check(s.seen("opcion-0"), f"una lista ({kind}) enseña lo que se puede elegir")
        s.shot(f"r3-{kind}")
        s.tap("opcion-1", 0.9)
        check(value(chosen["name"]) == chosen["choices"][1], "y un toque lo elige")
        check(not s.popup("fieldEditor"), "y se cierra")
radios = [f for f in fields if f["kind"] == "radio"]
if radios:
    touch_field(radios[-1], 0.9)
    check(forms.fields(0)[radios[-1]["index"]]["checked"], "y una opción")
s.shot("r4-relleno")
s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "se guarda")
with pymupdf.open(work) as doc:
    check(any(f.value == "Ane Ibarra Ruiz" for f in page_fields(doc, 0)), "y está en el PDF, como en el ordenador")

# ---- Mis datos. ----
shutil.copy(ROOT / "papiro" / "tests" / "ejemplos" / "formulario.pdf", work)
s.open(work)
forms = s.reader.forms
s.tap("documento", 0.8)
s.tap("menu-rellenar", 0.9)
check(s.popup("myData"), "sin datos todavía, los pide")
s.shot("r8-mis-datos")
s.tap("dato-name", 0.4)
s.write("Ane")
s.enter()
s.write("Ibarra Ruiz")
s.enter()
s.write("12345678A")
s.enter()
wait(0.4)
s.shot("r8-mis-datos-escritos")
check(s.seen("dato-birth") and s.middle(s.item("dato-birth")).y() < s.window.height() * 0.6,
      "lo que se escribe queda por encima del teclado")
check(forms.looksWrong("id", "12345678A") and not forms.looksWrong("id", "12345678Z"), "avisa de un DNI que no cuadra")
s.back()
wait(0.5)
done = {f["title"]: f["value"] for f in forms.fields(0)}
check(done["Nombre y apellidos"] == "Ane Ibarra Ruiz" and done["DNI"] == "12345678A", f"y al volver rellena ({done})")
s.shot("r8-relleno-con-mis-datos")
s.reader.marks.undo()
check(not any(f["value"] for f in forms.fields(0) if f["kind"] == "text"), "se deshace de una vez")
touch_field(field("text"))
s.tap("campo-mio", 0.4)
s.shot("r8-campo-mio")
s.tap("campo-listo", 0.8)
check(field("text")["value"] == "Ane Ibarra Ruiz", "y al tocar un hueco se ofrece el suyo")
check(b"12345678A" in main.MY_DATA.read_bytes(), "se guardan en la app")
s.open(work)
check(s.reader.forms.hasData, "y siguen ahí en otro PDF")

# ---- Whose: other people and companies. ----
work = DATA / "formulario-2.pdf"  # another one: the changes pending in that come back
shutil.copy(ROOT / "papiro" / "tests" / "ejemplos" / "formulario.pdf", work)
s.open(work)
forms = s.reader.forms


def titles():
    return [p["title"] for p in s.reader.forms.profiles]


def my_data():
    s.tap("documento", 0.8)
    s.tap("menu-datos", 0.9)


my_data()
s.tap("perfil-nuevo", 0.7)
check(s.whole("perfil-persona") and s.whole("perfil-empresa"), "se puede añadir a otra persona o una empresa")
s.shot("r10-anadir")
s.back()
check(s.popup("myData"), "atrás cierra solo ese menú")
s.tap("perfil-nuevo", 0.7)
s.tap("perfil-persona", 0.9)
check(titles() == ["", "Otra persona"] and s.item("dato-name").property("text") == "", "la otra persona empieza vacía")
s.item("perfil-nombre").setProperty("text", "Aita")
s.tap("dato-name", 0.4)
s.write("Jon")
s.enter()
s.write("Ibarra")
s.back()
wait(0.3)
if s.popup("myData"):
    s.back()
wait(0.5)
check(titles() == ["", "Aita"], f"se guarda con su nombre ({titles()})")
my_data()
check(s.item("dato-name").property("text") == "Ane", "al abrirlo, los de uno")
s.tap("perfil-nuevo", 0.7)
s.tap("perfil-empresa", 0.9)
check(s.seen("dato-company_name") and s.item("dato-birth") is None, "una empresa tiene sus propios datos")
s.shot("r10-empresa")
s.back()
wait(0.5)
check(titles() == ["", "Aita"], "la que se deja vacía no se queda")
s.tap("documento", 0.8)
s.tap("menu-rellenar", 0.9)
check(s.popup("whoseData") and s.whole("datos-de-1"), "con más de uno, pregunta con los de quién")
s.shot("r10-de-quien")
s.tap("datos-de-1", 1)
done = {f["title"]: f["value"] for f in forms.fields(0)}
check(done["Nombre y apellidos"] == "Jon Ibarra", f"y rellena con los suyos ({done['Nombre y apellidos']})")
s.reader.marks.undo()
my_data()
s.tap("perfil-1", 0.9)
check(s.item("dato-name").property("text") == "Jon", "se cambia de uno a otro")
s.shot("r10-otra-persona")
s.item("dataList").setProperty("contentY", s.item("dataList").property("contentHeight") - s.item("dataList").height())
wait(0.4)
s.tap("perfil-quitar", 0.8)
check(s.popup("removeProfile"), "quitar uno pregunta antes")
s.shot("r10-quitar")
s.tap("perfil-quitar-si", 0.9)
check(titles() == [""] and s.item("dato-name").property("text") == "Ane", "y se queda uno con los suyos")
s.back()
wait(0.5)
main.MY_DATA.write_text('{"name": "Ane", "id": "12345678Z"}', encoding="utf-8")
s.open(work)
forms = s.reader.forms
check(forms.datum(0, "id") == "12345678Z" and titles() == [""], "lo guardado antes de haber perfiles se lee igual")

# ---- Signing. ----
s.open(main.sample())
check(not s.state("hasForm"), "un PDF sin formulario no lo tiene")
s.go(2)
s.tap("documento", 0.8)
s.tap("menu-firmar", 0.9)
check(s.popup("signaturePad"), "la primera vez, «Firmar» pide dibujar la firma")
check(s.whole("papel-firma") and s.whole("guardar-firma"), "todo cabe en la pantalla")
paper = s.item("papel-firma")
left = paper.mapToScene(paper.boundingRect().topLeft()).toPoint()
w, h = int(paper.width()), int(paper.height())
s.drag([left + QPoint(int(w * (0.2 + 0.03 * i)), int(h * (0.6 - 0.35 * abs((i % 6) - 3) / 3))) for i in range(20)])
s.drag([left + QPoint(int(w * (0.25 + 0.025 * i)), int(h * 0.7)) for i in range(20)])
s.shot("r5-dibujar-firma")
s.tap("guardar-firma", 1)
check(s.state("signing") and s.seen("stamp"), "al guardarla, sale para colocarla")
png = main.SIGNATURE / "firma.png"
kept = next(iter(main.SIGNATURE.glob("*.png")), png)
image = QImage(str(kept))
check(not image.isNull() and image.hasAlphaChannel() and image.width() > 300, f"solo la tinta ({image.width()}x{image.height()})")
s.shot("r6-colocar")
stamp = s.item("stamp")
before = stamp.x(), stamp.y(), stamp.width()
at = s.middle(stamp)
s.drag([at + QPoint(-4 * i, 5 * i) for i in range(12)])
check(stamp.x() < before[0] - 25 and stamp.y() > before[1] + 20, "se arrastra con un dedo")
corner = s.middle(s.item("firma-esquina"))
s.drag([corner + QPoint(5 * i, 2 * i) for i in range(10)])
check(stamp.width() > before[2] + 25, f"y se agranda por la esquina ({before[2]:.0f} → {stamp.width():.0f})")
page = s.page
centre = s.middle(stamp)
s.tap("firma-poner", 1.2)
check(not s.state("signing"), "«Poner aquí» la pone")
signed = [n for n in range(s.reader.pageCount) if s.reader.marks.count(n)]
check(len(signed) == 1, f"en la página ({signed})")
s.shot("r7-firmado")
s.tap_at(centre, 1.2)
check(s.seen("borrar") and s.seen("markMenu"), "tocarla ofrece borrarla")
s.tap("borrar", 0.8)
check(not s.reader.marks.count(signed[0]), "y se borra")
s.reader.marks.undo()
s.tap("documento", 0.8)
s.tap("menu-firmar", 0.9)
check(s.state("signing") and not s.popup("signaturePad"), "la segunda vez ya no hay que dibujarla")
check(s.back() and not s.state("signing"), "atrás lo deja")
s.tap("documento", 0.8)
s.tap("menu-firmar", 0.9)
s.tap("firma-otra", 0.9)
check(s.popup("signaturePad"), "«Otra firma» la cambia")
s.back()
check(kept.exists(), "y si se deja a medias, sigue la de antes")

# ---- Stamps and initials. ----
marks = s.reader.marks


def stamps_menu(which):
    s.tap("documento", 0.8)
    s.tap("menu-sellos", 0.9)
    s.tap(f"sello-{which}", 0.9)


s.go(2)
s.tap("documento", 0.8)
s.tap("menu-sellos", 0.9)
check(s.popup("stampMenu") and s.whole("sello-check") and s.whole("sello-iniciales"), "los sellos caben en la pantalla")
s.shot("r9-sellos")
s.tap("sello-check", 0.9)
check(s.state("signing") and s.seen("stamp"), "✓ sale para colocarlo")
stamp = s.item("stamp")
target = QPoint(int(s.window.width() * 0.3), int(s.window.height() * 0.4))
s.tap_at(target, 0.9)
check((s.middle(stamp) - target).manhattanLength() < 6, "tocar la página lo lleva ahí")
s.shot("r9-colocar-visto")
before = marks.count(s.page)
s.tap("firma-poner", 0.9)
check(marks.count(s.page) == before + 1, "«Poner aquí» lo pone")
check(s.state("signing") and not s.seen("stamp"), "y espera al siguiente, sin tapar el puesto")
s.shot("r9-puesto")
s.tap_at(target + QPoint(60, 40), 0.9)
at = s.middle(stamp)
s.drag([at + QPoint(3 * i, 2 * i) for i in range(12)])
check((s.middle(stamp) - at).manhattanLength() > 25, "uno pequeño también se arrastra")
wide = stamp.width()
corner = s.middle(s.item("firma-esquina"))
s.drag([corner + QPoint(4 * i, 4 * i) for i in range(10)])
check(stamp.width() > wide + 15, f"y se agranda ({wide:.0f} → {stamp.width():.0f})")
s.tap("firma-poner", 0.9)
check(marks.count(s.page) == before + 2, "y se ponen varios seguidos")
s.tap("firma-cancelar", 0.6)
check(not s.state("signing"), "«Listo» termina")
s.tap_at(target, 1.2)
check(s.seen("borrar"), "tocar un sello puesto ofrece borrarlo")
s.back()
stamps_menu("today")
s.shot("r9-colocar-fecha")
s.tap("firma-poner", 0.9)
check(marks.count(s.page) == before + 3 and not s.state("signing"), "la fecha se pone")
with s.reader.lock:
    texts = [a.info["content"] for a in s.reader.document[s.page].annots()]
check(any(forms.today in t for t in texts), f"y es la de hoy ({texts})")
s.shot("r9-fecha")
stamps_menu("iniciales")
check(s.popup("signaturePad"), "la primera vez, las iniciales se dibujan")
paper = s.item("papel-firma")
left = paper.mapToScene(paper.boundingRect().topLeft()).toPoint()
s.drag([left + QPoint(int(w * (0.3 + 0.02 * i)), int(h * (0.7 - 0.4 * abs((i % 8) - 4) / 4))) for i in range(18)])
s.shot("r9-dibujar-iniciales")
s.tap("guardar-firma", 1)
check(s.state("signing") and (main.SIGNATURE / "iniciales.png").exists() and kept.exists(), "se guardan aparte de la firma")
s.shot("r9-colocar-iniciales")
page = s.page
counts = [marks.count(n) for n in range(s.reader.pageCount)]
s.tap("firma-otra", 1.5)
check([marks.count(n) for n in range(s.reader.pageCount)] == [n + 1 for n in counts], "«En todas» las pone en cada página")
s.shot("r9-iniciales-en-todas")
marks.undo()
check([marks.count(n) for n in range(s.reader.pageCount)] == counts, "y se deshace de una vez")

# ---- A PDF signed with a certificate: saving it again and again, sharing it
# or a save that fails lose nothing (each came out without what was before). ----
signed = DATA / "firmado.pdf"
shutil.copy(ROOT / "papiro" / "tests" / "ejemplos" / "firmado.pdf", signed)
s.open(signed)
reader = s.reader
check(reader.signed, "un PDF firmado se reconoce")


def saved():
    done = []
    reader.savedDone.connect(lambda ok, why: done.append(ok))
    reader.save()
    wait(8, lambda: done)
    return bool(done and done[0])


def in_file():
    with pymupdf.open(signed) as doc:
        return [a.info["content"] for a in doc[0].annots() if a.info["content"].startswith("nota")]


reader.marks.addNote(0, 0.5, 0.5, "nota uno")
check(saved(), "se guarda")
reader.marks.addNote(0, 0.5, 0.6, "nota dos")
check(saved() and in_file() == ["nota uno", "nota dos"], f"dos veces, y están las dos notas ({in_file()})")
reader.marks.addNote(0, 0.5, 0.7, "nota tres")
check(reader.share(), "se comparte")
real = main.save_in_place


def fails(document, path, versions, password):
    main.write_copy(document, path, password).unlink()
    raise main.SaveError("failed")


main.save_in_place = fails
check(not saved(), "un guardado falla")
main.save_in_place = real
check(saved() and in_file() == ["nota uno", "nota dos", "nota tres"], f"y el siguiente lo lleva todo ({in_file()})")
reader.marks.undo()
check(saved() and in_file() == ["nota uno", "nota dos"], "y se puede deshacer después")
s.shot("r11-firmado-guardado")
original = (ROOT / "papiro" / "tests" / "ejemplos" / "firmado.pdf").read_bytes()
check(signed.read_bytes().startswith(original), "lo firmado sigue igual, byte a byte: la firma vale")

finish()
