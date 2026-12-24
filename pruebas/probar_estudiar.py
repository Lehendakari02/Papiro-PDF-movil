"""Tus documentos and studying: the PDF kept in the app, bookmarks, what is
marked, going to an article and "Modo repaso".

    QT_QPA_PLATFORM=offscreen python pruebas/probar_estudiar.py [CARPETA]
"""

import sys

import pymupdf
from pantalla import LOG, ROOT, Screen, check, finish, main, wait
from PySide6.QtCore import QMetaObject, QObject

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
boe = main.sample()

# ---- Tus documentos. ----
s.tap("abrir", 1)
check(s.popup("documents") and "Tus documentos: 0" in LOG, "la carpeta abre «Tus documentos», vacía al principio")
check(s.whole("abrir-otro"), "con «Abrir un PDF» a mano")
s.shot("e1-sin-documentos")
check(s.back() and not s.popup("documents"), "atrás la cierra")
for number, name in enumerate(("Contrato de alquiler", "Tema 5. La Corona",
                               "Un nombre larguísimo de los que ponen las administraciones públicas 2026-12-24")):
    arriving = main.DOCUMENTS / ".llegando" / f"{name}.pdf"
    arriving.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for page in range(number + 2):
        doc.new_page().insert_text((72, 120), f"{name} {page + 1}", fontsize=14)
    doc.save(arriving)
    main.INBOX.write_text(f"{arriving}\n", encoding="utf-8")
    check(wait(5, lambda: s.reader.name == name), f"llega «{name[:20]}»")
    s.fit()
s.tap("abrir", 1)
found = s.reader.documents()
check([d["name"][:5] for d in found] == ["Un no", "Tema ", "Contr"], "salen los tres, el último leído primero")
s.shot("e2-documentos")
check(not s.item("quitar-0").isVisible(), "el abierto no se puede quitar")
s.tap("documento-1", 1)
check(wait(5, lambda: s.reader.name.startswith("Tema 5")), "tocar uno lo abre")
s.fit()
s.reader.marks.addNote(0, 0.5, 0.5, "x")
s.reader.save()
wait(5, lambda: not s.state("unsaved"))
kept = s.reader.path
s.open(boe)
s.tap("abrir", 1)
row = next(i for i, d in enumerate(s.reader.documents()) if d["path"] == kept)
s.tap(f"quitar-{row}", 0.8)
check(s.popup("forgetQuestion"), "la papelera pregunta antes")
s.shot("e3-quitar")
check(s.back() and not s.popup("forgetQuestion") and s.popup("documents"), "atrás cierra solo la pregunta")
s.tap(f"quitar-{row}", 0.8)
s.tap("quitar-si", 0.8)
check(not main.Path(kept).exists() and len(s.reader.documents()) == 2, "«Quitar» lo borra de la app")
check(not main.Versions(main.VERSIONS).of(kept), "con sus versiones guardadas")
outside = main.DATA / "fuera.pdf"
outside.write_bytes(b"%PDF")
check(not s.reader.forget(str(outside)) and outside.exists(), "nunca borra un archivo de fuera de la app")
s.back()

# ---- To a page or to an article. ----
s.go(0)
def go_to(text):
    s.tap("pageButton", 0.8)
    s.write(text)
    s.tap("ir", 0.3)

go_to("art. 14")
check(wait(10, lambda: not s.popup("goTo")), "«art. 14» se encuentra")
wait(0.6)
top = s.reader.document[s.page].search_for("Artículo 14.")
check(bool(top), f"y lleva a su página ({s.page + 1})")
at = s.scene(s.page, 0.2, top[0].y0 / s.reader.document[s.page].rect.height)
check(56 < at.y() < s.window.height() * 0.5, f"con el artículo arriba (a {at.y()} de {s.window.height()})")
s.shot("e4-articulo")
s.tap("deshacer-aviso", 0.8)
check(s.page == 0, "«Volver» devuelve a donde se estaba")
go_to("art. 999")
check(wait(10, lambda: any("no está" in line for line in LOG)) and s.popup("goTo"), "uno que no está lo dice y deja corregir")
wait(0.3)
s.shot("e5-no-esta")
s.back()
go_to("77")
check(s.popup("goTo") and "39" in s.item("goToHelp").property("text"), "una página que no hay, también")
s.back()
go_to("12")
wait(0.8)
check(s.page == 11 and not s.popup("goTo"), "un número va a la página")

# ---- Bookmarks. ----
go_to("art. 14")
wait(10, lambda: not s.popup("goTo"))
wait(1)
page = s.page
s.tap("indice", 1)
s.tap("tab-marcadores", 0.6)
s.shot("e6-sin-marcadores")
s.tap("poner-marcador", 0.8)
marks = s.reader.marks
check([b["title"][:12] for b in marks.bookmarks()] == ["Artículo 14."], f"se llama como el artículo ({marks.bookmarks()})")
check(s.seen("marcador-0"), "y sale en la lista")
s.shot("e7-marcador")
s.tap("cambiar-marcador-0", 0.8)
check(s.popup("renameBookmark"), "el lápiz cambia el nombre")
s.write("Igualdad")
s.tap("guardar-nombre", 0.8)
check(marks.bookmarks()[0]["title"] == "Igualdad", "se guarda")
s.back()
s.go(0)
s.tap("indice", 0.8)
s.tap("marcador-0", 1)
check(s.page == page, "tocarlo lleva a su sitio")
s.tap("indice", 0.8)
s.tap("tab-indice", 0.6)
check(all("Igualdad" not in e["title"] and "Mis marcadores" not in e["title"] for e in s.reader.outline()),
      "el índice del documento no los mezcla")
s.tap("tab-marcadores", 0.6)
s.tap("quitar-marcador-0", 0.8)
check(not marks.bookmarks(), "la papelera lo quita")
marks.undo()
check(len(marks.bookmarks()) == 1, "y se puede deshacer")
wait(0.4)

# ---- What is marked. ----
def highlight(number, fy, colour, kind="highlight"):
    place = marks.wordCentre(number, 0.4, fy)
    word = marks.wordAt(number, *place)
    marks.markText(kind, number, word["start"], number, word["stop"] + 40, colour)
    return place

first = highlight(page, 0.3, "#ffeb3b")
second = highlight(page, 0.45, "#81c784")
highlight(page + 1, 0.4, "#d32f2f", "underline")
marks.addNote(page + 1, 0.5, 0.6, "Repasar esto el lunes")
s.tap("tab-anotaciones", 0.8)
panel = s.window.findChild(QObject, "outlinePanel")
writing = s.item("writtenList")


def reach(name):
    """Scrolls the list until something of it is on the screen, as a finger does."""
    if not s.seen(name):
        QMetaObject.invokeMethod(writing, "positionViewAtEnd")
        wait(0.3)


count = len(marks.entries()["items"])
check(s.seen("repasar") and s.seen("compartir-resumen"), "arriba, «Repasar» y «Compartir el resumen»")
s.shot("e8-anotado")
s.tap("filtro-1", 0.5)
check(s.item("anotacion-1") is None or not s.item("anotacion-1").isVisible(), "un color deja solo lo suyo")
s.tap("filtro-1", 0.5)
reach("anotacion-3")
check(count == 4 and s.seen("anotacion-3"), f"«Anotado» lo enseña todo ({count})")
s.tap("anotacion-3", 1)
check(s.page in (page, page + 1) and not s.popup("outlinePanel"), "tocar una lleva a ella")

# ---- Modo repaso. ----
s.go(page)
s.tap("indice", 0.8)
s.tap("compartir-resumen", 0.8)
summary = list(main.SHARED.glob("*.pdf"))
check(len(summary) == 1 and summary[0].name.startswith("Resumen de "), f"el resumen se comparte ({summary})")
with pymupdf.open(summary[0]) as doc:
    words = " ".join(sheet.get_text() for sheet in doc)
check("Resumen de" in words and "Página" in words and "Resaltado" in words, "con lo resaltado, página a página")
s.tap("indice", 0.8)
s.tap("tab-anotaciones", 0.6)
s.tap("repasar", 0.8)

def covers():
    return sum(1 for i in s.items() if i.objectName() == "tapado" and i.isVisible())

both = covers()
check(s.state("reviewing") and both >= 2, f"«Repasar» tapa lo resaltado ({both})")
s.shot("e9-repaso")
s.tap_at(s.bring(page, *first), 1)
check(covers() < both, "un toque lo destapa")
check(s.state("barsShown"), "sin ocultar las barras")
s.shot("e9-destapado")
s.tap("tapar-todo", 0.4)
check(covers() == both, "«Tapar todo» vuelve a taparlo")
check(s.back() and not s.state("reviewing") and covers() == 0, "atrás sale del repaso")

# What was put is standard: saved, the computer's program reads it.
copy = main.DATA / "repaso.pdf"
s.reader.document.save(str(copy))
from app.core.outline import read_outline  # noqa: E402

with pymupdf.open(copy) as doc:
    check(any(e.bookmark and e.title == "Igualdad" for e in read_outline(doc)), "el marcador está en el PDF, como en el ordenador")

finish()
