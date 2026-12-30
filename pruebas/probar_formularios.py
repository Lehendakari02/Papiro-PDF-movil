"""Datos del formulario and Rellenar en serie.

    python pruebas/probar_formularios.py [folder for the screenshots]
"""

import sys
import zipfile

import openpyxl
import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, plain, wait
from PySide6.QtCore import QObject, QUrl

EXAMPLES = ROOT / "papiro" / "tests" / "ejemplos"
DATA.mkdir(exist_ok=True)
s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas", EXAMPLES / "formulario.pdf")
work = s.reader.tables
heard = []
work.failed.connect(lambda why: heard.append(why))


def url(path):
    return QUrl.fromLocalFile(str(path)).toString()


def values():
    with s.reader.lock:
        return {w.field_name: w.field_value for page in s.reader.document for w in page.widgets()}


def popup(name):
    return s.window.findChild(QObject, name)


def book(name, rows):
    made = openpyxl.Workbook()
    for row in rows:
        made.active.append(row)
    made.save(DATA / name)
    return DATA / name


empty = values()
names = [name for name, value in empty.items() if isinstance(value, str) and "ombre" in name or name == "dni"]
print(empty, flush=True)

# ---- Data: in, out, and emptying. ----
s.tap("documento", 0.8)
s.tap("menu-formulario", 0.8)
check(s.popup("formPanel") and s.whole("datos-vaciar"), "«Datos del formulario» cabe entero")
s.shot("w1-datos")
work.bring(url(book("uno.xlsx", [["nombre", "dni", "Otra cosa"], ["Lucía Martín", "12345678Z", "algo"]])))
check(wait(6, lambda: plain(popup("formPanel").property("left")) is not None), "trae los de una tabla")
wait(0.4)
check(values()["nombre"] == "Lucía Martín" and values()["dni"] == "12345678Z", "a los campos con ese nombre")
check("Otra cosa" in plain(popup("formPanel").property("left"))["unknown"], "y dice lo que no tiene sitio")
s.shot("w2-traidos")
s.tap("datos-vale", 0.6)
s.tap("documento", 0.8)
s.tap("menu-formulario", 0.8)
wait(1)
check(popup("formPanel").property("full") == 2, "cuenta los rellenos")
for kind in ("xlsx", "csv", "fdf"):
    out = DATA / f"salida.{kind}"
    out.unlink(missing_ok=True)
    check(work.saveData(kind, url(out)) and out.stat().st_size > 100, f"los saca a {kind}")
rows = list(openpyxl.load_workbook(DATA / "salida.xlsx").active.values)
check("Lucía Martín" in rows[1], "con lo escrito")
s.tap("datos-vaciar", 0.4)
check(wait(6, lambda: not values()["nombre"]), "«Vaciar» lo deja como al principio")
wait(0.5)
check(not s.popup("formPanel"), "y se cierra")
work.bring(url(DATA / "salida.fdf"))
check(wait(6, lambda: values()["nombre"] == "Lucía Martín"), "y el FDF los devuelve")
s.reader.marks.undo()
check(not values()["nombre"], "se deshace de una vez")
s.tap("documento", 0.8)
s.tap("menu-formulario", 0.8)
table = book("clientes.xlsx", [["Nombre", "DNI"], ["Ana García", "11111111H"], ["Jon Etxea", "22222222J"], ["Uxue Ruiz", "33333333P"]])
work.bring(url(table))
check(wait(6, lambda: s.seen("fila-1")), "con varias filas, pregunta cuál")
s.shot("w3-filas")
s.tap("fila-1", 0.6)
check(values()["nombre"] == "Jon Etxea", "y pone esa")
s.reader.marks.undo()
(DATA / "nada.xlsx").write_bytes(b"PK esto no es un libro")
s.tap("documento", 0.8)
s.tap("menu-formulario", 0.8)
work.bring(url(DATA / "nada.xlsx"))
check(wait(6, lambda: heard) and popup("formPanel").property("trouble") != "", "un archivo que no vale, lo dice")
s.back()
wait(0.4)

# ---- In series, a form. ----
s.tap("documento", 0.8)
s.tap("menu-serie", 0.8)
check(s.popup("seriesPanel") and s.whole("serie-tabla"), "«Rellenar en serie» empieza por la tabla")
s.shot("w4-serie")
work.openTable(url(table))
check(wait(8, lambda: work.hasTable), "lee la tabla")
wait(0.5)
places = {one["name"]: one["column"] for one in work.places}
check(sum(c >= 0 for c in places.values()) == 2, f"y cada columna va sola a su campo ({places})")
s.shot("w5-columnas")
s.tap("sitio-0", 0.6)
check(s.popup("seriesColumn"), "un toque cambia la columna")
s.shot("w6-columna")
s.back()
wait(0.4)
s.tap("serie-hacer", 0.2)
check(wait(20, lambda: s.seen("serie-compartir")), "hace las copias")
s.shot("w7-hechas")
check(work.saveResult(url(DATA / "copias.zip")), "se guardan")
with zipfile.ZipFile(DATA / "copias.zip") as pack:
    listed = pack.namelist()
    check(len(listed) == 3 and any("Ana García" in one for one in listed), f"una por fila, con su nombre ({listed})")
    one = pymupdf.open("pdf", pack.read(next(n for n in listed if "Jon" in n)))
    check("Jon Etxea" in one[0].get_text() and not list(one[0].widgets()), "rellena y fija")
s.tap("serie-compartir", 0.6)
wait(0.5)
check(not s.popup("seriesPanel") and (DATA / "compartir" / "formulario.zip").exists() and not (DATA / "tablas").exists(),
      "«Compartir» presta el .zip y no queda nada de nadie en el móvil")

# ---- A letter with {Nombre}, all in one. ----
letter = pymupdf.open()
page = letter.new_page()
page.insert_text((72, 100), "Hola, {Nombre}:", fontsize=14)
page.insert_text((72, 130), "Tu DNI es {DNI}.", fontsize=14)
letter.save(DATA / "carta.pdf")
s.open(DATA / "carta.pdf")
work = s.reader.tables
s.tap("documento", 0.8)
check(not s.seen("menu-formulario"), "sin formulario, no se ofrecen sus datos")
s.tap("menu-serie", 0.8)
work.openTable(url(table))
check(wait(8, lambda: work.hasTable) and len(work.places) == 2, "una carta con {Nombre} también vale")
wait(0.4)
s.tap("serie-juntos", 0.3)
s.shot("w8-carta")
s.tap("serie-hacer", 0.2)
check(wait(20, lambda: s.seen("serie-guardar")), "todas en un PDF")
work.saveResult(url(DATA / "todas.pdf"))
done = pymupdf.open(DATA / "todas.pdf")
check(done.page_count == 3 and "Hola, Uxue Ruiz:" in done[2].get_text() and "33333333P" in done[2].get_text(), "cada una con lo suyo")
s.back()
finish()
