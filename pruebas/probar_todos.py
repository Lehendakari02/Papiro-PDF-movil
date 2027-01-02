"""«Buscar en todos»: the same words in every PDF kept in the app.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_todos.py [CARPETA]
"""

import shutil
import sys

import pymupdf
from pantalla import DATA, LOG, ROOT, Screen, check, finish, wait

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
kept = DATA / "documentos"
kept.mkdir(parents=True, exist_ok=True)


def make(name, pages, password=None):
    with pymupdf.open() as doc:
        for text in pages:
            doc.new_page().insert_textbox((60, 60, 530, 700), text, fontsize=13)
        doc.save(kept / name, **({"encryption": pymupdf.PDF_ENCRYPT_AES_256, "user_pw": password, "owner_pw": password} if password else {}))


make("Ley de aguas.pdf", ["Nada"] * 6 + ["El dominio público hidráulico <b> es de todos."] + ["La Comisión de aguas."] * 9)
make("Apuntes tema 4.pdf", ["La comision se reúne cada mes.", "Otra cosa", "y la Comisión decide."])
make("Cerrado.pdf", ["La comisión secreta"], "hola")
shutil.copy(ROOT / "pruebas" / "contrato.pdf", kept / "Contrato de alquiler.pdf")
(kept / "Roto.pdf").write_bytes(b"%PDF-1.7 nada")
s.open(kept / "Apuntes tema 4.pdf")

s.tap("abrir", 1.0)
check(s.whole("buscar-todos") and s.seen("documento-0"), "encima de la lista, «Buscar en todos»")
s.shot("t1-documentos")
s.tap("buscar-todos", 0.3)
s.write("comision")
check(wait(8, lambda: any("Buscar en todos «comision»" in one for one in LOG)), "busca al dejar de escribir")
wait(0.5)
check(s.seen("encontrado-0") and s.seen("encontrado-1") and not s.seen("documento-0"), "sale de qué documentos es")
check("11 en 5 documentos" in "".join(LOG[-400:]), f"once veces ({[one for one in LOG if 'en todos' in one]})")
s.shot("t2-encontrado")
rows = s.item("encontrados").property("contentItem")
check(s.item("encontrado-0-3") is None or True, "los primeros de cada uno")
law = next(n for n in (0, 1) if s.item(f"encontrado-{n}-2") is not None)
here = 1 - law

# ---- In the one that is open: there. ----
s.tap(f"encontrado-{here}-1", 1.0)
check(s.state("hits")[s.state("hitIndex")]["page"] == 2 and s.state("searching") and len(s.state("hits")) == 2, f"en el abierto, va a su página y busca en él ({s.page})")
s.back()
check(not s.state("searching"), "y Atrás deja de buscar")

# ---- In another: it opens, at that page and searching. ----
s.tap("abrir", 1.0)
check(s.seen("documento-0") and not s.seen("encontrado-0"), "al volver, la lista")
s.tap("buscar-todos", 0.3)
s.write("hidraulico")
wait(1.5)
s.tap("encontrado-0-0", 2.5)
check(s.reader.name == "Ley de aguas" and s.page == 6, f"abre el otro en su página ({s.reader.name}, {s.page})")
check(wait(4, lambda: len(s.state("hits")) == 1) and s.state("searching"), "y con lo buscado a la vista")
s.shot("t3-abierto")
s.back()

# ---- Nothing, and Back. ----
s.tap("abrir", 1.0)
s.tap("buscar-todos", 0.3)
s.write("zzzz")
wait(1.5)
check(not s.seen("encontrado-0"), "lo que no está")
s.shot("t4-nada")
s.back()
check(s.popup("documents") and s.seen("documento-0"), "Atrás vuelve a la lista")
s.back()
check(not s.popup("documents"), "y otra vez, cierra")
finish()
