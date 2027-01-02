"""«Cambiar el índice»: the document's own sections, changed with the finger.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_indice.py [CARPETA]
"""

import shutil
import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")
work = DATA / "indice.pdf"
with pymupdf.open() as made:
    for number in range(6):
        made.new_page().insert_text((70, 90), f"Tema {number + 1}", fontsize=20)
    made.set_toc([[1, "Tema 1", 1], [2, "Apartado primero", 1], [2, "Apartado segundo", 2], [1, "Tema 3", 3]])
    made.save(work)
plain = DATA / "sin-indice.pdf"
shutil.copy(ROOT / "pruebas" / "contrato.pdf", plain)
s.open(work)


def toc():
    with s.reader.lock:
        return [(level, title, page) for level, title, page in s.reader.marks.document.get_toc()]


def panel():
    s.tap("indice", 0.9)


s.go(4)
panel()
check(s.whole("cambiar-indice") and not s.seen("poner-apartado"), "el índice se puede cambiar")
s.tap("cambiar-indice", 0.6)
s.tap("apartado-1", 0.6)
for name in ("nombre", "aqui", "up", "down", "out", "in", "quitar"):
    check(s.whole(f"apartado-{name}"), f"«{name}» entero en la pantalla")
check(s.whole("indice-deshacer") and s.whole("poner-apartado"), "y abajo, deshacer y añadir")
s.shot("i1-cambiar")
s.tap("apartado-down", 0.6)
check([t for _l, t, _p in toc()] == ["Tema 1", "Apartado segundo", "Apartado primero", "Tema 3"], f"baja ({toc()})")
check(s.seen("apartado-quitar"), "y sigue elegido")
s.tap("apartado-out", 0.6)
check((1, "Apartado primero", 1) in toc(), f"sale un nivel ({toc()})")
s.tap("apartado-in", 0.6)
check((2, "Apartado primero", 1) in toc(), "y vuelve a entrar")
s.tap("apartado-aqui", 0.6)
check((2, "Apartado primero", 5) in toc(), f"lleva a donde se estaba ({toc()})")
s.tap("apartado-nombre", 0.8)
s.write("Otro nombre")
s.shot("i2-nombre")
s.tap("guardar-nombre", 0.8)
check((2, "Otro nombre", 5) in toc(), f"cambia de nombre ({toc()})")
s.tap("apartado-quitar", 0.6)
check(len(toc()) == 3, "se quita")
s.tap("indice-deshacer", 0.6)
check((2, "Otro nombre", 5) in toc(), "y se deshace")
s.tap("poner-apartado", 0.8)
s.write("Tema 5")
s.tap("guardar-nombre", 0.8)
check(("Tema 5", 5) in [(t, p) for _l, t, p in toc()], f"se añade uno en la página que se lee ({toc()})")
s.shot("i3-nuevo")
s.tap("cambiar-indice", 0.6)
check(not s.seen("indice-deshacer"), "«Listo»: otra vez para ir")
s.tap("apartado-0", 0.8)
check(s.page == 0, "y lleva a su página")
s.reader.save()
wait(5, lambda: not s.reader.saving)
with pymupdf.open(work) as saved:
    check("Tema 5" in [title for _l, title, _p in saved.get_toc()], "queda en el PDF")

# ---- One without any. ----
s.open(plain)
panel()
check(s.whole("poner-apartado"), "sin índice, se ofrece hacer uno")
s.shot("i4-sin-indice")
s.tap("poner-apartado", 0.9)
s.write("Principio")
s.tap("guardar-nombre", 0.8)
check(toc() == [(1, "Principio", 1)], f"y se hace ({toc()})")
s.back()
check(not s.popup("outlinePanel"), "atrás lo cierra")
finish()
