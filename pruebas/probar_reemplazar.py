"""Buscar y reemplazar: in one place, in all of them, and going back.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_reemplazar.py [CARPETA]
"""

import pymupdf
from pantalla import LOG, ROOT, check, finish, wait
from parrafos import s, use


def whole():
    with s.reader.lock:
        return "\n".join(page.get_text() for page in s.reader.marks.document)


def found(count):
    return wait(20, lambda: s.state("searchDone") and len(s.state("hits")) == count)


def changed(times):
    return wait(30, lambda: not s.state("changingText")
                and sum("Reemplazado en" in line for line in LOG) == times)


work = use("contrato.pdf", ROOT / "pruebas")
s.tap("buscar", 0.8)
check(s.whole("reemplazar"), "junto a las flechas, «Reemplazar»")
s.write("contrato")
s.enter()
check(found(3), f"encuentra las tres ({len(s.state('hits'))})")
s.tap("reemplazar", 0.8)
for name in ("texto-nuevo", "cambiar-este", "cambiar-todos", "tildes-mayusculas"):
    check(s.whole(name), f"«{name}» entero en la pantalla")
s.write("acuerdo")
s.shot("b1-reemplazar")
s.tap("cambiar-este", 0.2)
check(changed(1) and found(2), "«Este» cambia uno y quedan dos, buscando en lo que aún no se ha guardado")
check(whole().count("Acuerdo de prueba") == 1, "con la mayúscula de lo que había")
check(s.state("hitIndex") == 0 and any(line.startswith("Resultado 1 de") and line.endswith("página 2") for line in LOG), "y pasa al siguiente")
s.shot("b2-uno")
s.tap("cambiar-todos", 0.2)
check(changed(2) and found(0), "«Todos» cambia los demás")
check(whole().count("Acuerdo de prueba") == 3 and "2 sitios cambiados" in "\n".join(LOG), "y dice cuántos")
s.shot("b3-todos")
s.reader.marks.undo()
check(whole().count("Contrato de prueba") == 2, "se deshace de una vez")
s.reader.marks.redo()
s.back()
check(not s.state("searching") and not s.state("replacing"), "atrás lo cierra")
s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "se guarda")
with pymupdf.open(work) as doc:
    check("Acuerdo de prueba" in doc[2].get_text(), "y está en el PDF")

# ---- From the menu, in a big one, and signed. ----
use("firmado.pdf")
s.tap("documento", 0.8)
s.tap("menu-reemplazar", 0.9)
check(s.state("replacing") and "la firma dejará de valer" in "\n".join(LOG), "desde el menú, y avisa si está firmado")
s.write("Administración")
s.enter()
wait(5, lambda: s.state("searchDone"))
count = len(s.state("hits"))
s.tap("texto-nuevo", 0.4)
s.write("Oficina")
s.tap("cambiar-todos", 0.2)
check(changed(3) and found(0), f"cambia {count}")
s.reader.save()
check(wait(8, lambda: not s.state("unsaved")), "se guarda")
with pymupdf.open(s.reader.path) as doc:
    check("Oficina" in "".join(page.get_text() for page in doc), "con el cambio, tras haber buscado antes de guardar")
finish()
