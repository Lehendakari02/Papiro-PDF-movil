"""«Imágenes y líneas»: what the page itself draws, taken with the finger.

    QT_QPA_PLATFORM=offscreen python pruebas/probar_objetos.py [CARPETA]
"""

import sys

import pymupdf
from pantalla import DATA, ROOT, Screen, check, finish, wait
from PySide6.QtCore import QPoint

from app.core.page_images import page_images
from app.core.page_shapes import page_shapes

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")


def picture(color, size=(120, 80)):
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, *size))
    pix.set_rect(pix.irect, color)
    pix.set_rect(pymupdf.IRect(0, 0, size[0] // 2, size[1] // 2), (250, 220, 60))
    return pix.tobytes("png")


work = DATA / "objetos.pdf"
with pymupdf.open() as made:
    page = made.new_page()
    page.insert_text((60, 60), "Una imagen y una tabla", fontsize=16)
    page.insert_image(pymupdf.Rect(100, 100, 280, 220), stream=picture((40, 90, 180)))
    for y in (400, 440, 480):
        page.draw_line((100, y), (460, y), color=(0, 0, 0), width=1)
    for x in (100, 280, 460):
        page.draw_line((x, 400), (x, 480), color=(0, 0, 0), width=1)
    page.draw_line((80, 560), (500, 560), color=(0.8, 0, 0), width=2)
    page.draw_rect((120, 600, 300, 660), color=(0, 0.4, 0), width=1.5)
    made.save(work)
other = DATA / "otra.png"
other.write_bytes(picture((200, 40, 40), (80, 80)))
s.open(work)


def images():
    with s.reader.lock:
        return page_images(s.reader.marks.document, 0)


def shapes():
    with s.reader.lock:
        return page_shapes(s.reader.marks.document, 0)


def at(x, y):
    return s.bring(0, x / 595, y / 842)


def held():
    return s.state("picked")


def pull(name, dx, dy):
    a = s.middle(s.item(name))
    s.drag([QPoint(round(a.x() + dx * i / 10), round(a.y() + dy * i / 10)) for i in range(11)])
    wait(0.5)


def undo():
    s.tap("editar-deshacer", 0.6)


s.tap("documento", 0.8)
s.tap("menu-imagenes", 0.8)
check(wait(5, lambda: s.reader.things.known(0)) and s.state("arranging"), "se entra desde el menú y se lee la página")
check(s.seen("dibujo-0-0") and s.whole("editar-listo"), "la imagen sale con su marco, y abajo está Listo")
s.shot("o1-entrar")

# ---- A picture. ----
at(220, 96)  # the whole picture in sight, also on a phone on its side
s.tap_at(s.scene(0, 190 / 595, 160 / 842), 1.0)
check(held() is not None and held()["thing"] == "image", "un toque la coge")
for name in ("asa-0", "asa-2", "girar-pieza", "recortar-pieza", "borrar", "pieza-otra", "pieza-espejo", "pieza-delante", "pieza-detras"):
    check(s.whole(name), f"«{name}» entero en la pantalla")
s.shot("o2-imagen")
before = images()[0].box
pull("asa-2", -40, -30)
now = images()[0].box
check(now[2] < before[2] - 10 and abs((now[2] - now[0]) / (now[3] - now[1]) - 1.5) < 0.02, f"una esquina la hace menor sin deformarla ({now})")
check(held() is not None, "y sigue en la mano")
pull("marco", 0, 0) if False else None
a = s.scene(0, (now[0] + now[2]) / 2 / 595, (now[1] + now[3]) / 2 / 842)
s.drag([QPoint(a.x() + 3 * i, a.y() + 2 * i) for i in range(11)])
wait(0.5)
moved = images()[0].box
check(moved[0] > now[0] + 10 and abs((moved[2] - moved[0]) - (now[2] - now[0])) < 0.1, "con el dedo dentro, se mueve")
s.tap("girar-pieza", 0.8)
turned = images()[0].box
check(abs((turned[2] - turned[0]) - (moved[3] - moved[1])) < 0.5, "se gira")
s.tap("girar-pieza", 0.8)
s.tap("pieza-espejo", 0.8)
check(held() is not None, "girada y del revés, sigue en la mano")
s.tap("recortar-pieza", 0.6)
check(held()["cropping"] and not s.seen("pieza-otra"), "«Recortar»: las asas cortan")
was = images()[0].box
pull("asa-0", 30, 20)
cut = images()[0]
check(cut.box[0] > was[0] + 8 and cut.whole and abs(cut.whole[0] - was[0]) < 1, f"y cortan ({cut.box}, entera {cut.whole})")
s.shot("o3-recortar")
s.tap("recortar-pieza", 0.6)
check(not held()["cropping"], "«Listo» deja de cortar")
s.tap("pieza-detras", 0.8)
check(held() is not None, "detrás de todo, sigue en la mano")
s.tap("pieza-delante", 0.8)
check(held() is not None, "y delante")
s.reader.swapImage(other.as_uri())
wait(3, lambda: images()[0].pixels == (80, 80))
wait(0.5)
check(images()[0].pixels == (80, 80) and held() is not None, "se cambia por otra, que queda en la mano")
s.shot("o4-otra")
s.tap("borrar", 0.8)
check(not images() and held() is None, "se quita")
for _ in range(10):
    undo()
check(images() and images()[0].box == before and images()[0].pixels == (120, 80), f"y deshaciendo vuelve a como estaba ({images()})")
check(not s.reader.marks.canUndo, "no queda nada por deshacer")

# ---- Lines and boxes. ----
s.tap_at(at(300, 563), 1.0)
check(held() is not None and held()["thing"] == "shape" and len(held()["handles"]) == 2, "una línea se coge, con sus dos puntas")
check(s.seen("aspecto-pieza") and not s.seen("pieza-otra") and not s.seen("pieza-entera"), "con su aspecto, y nada de imágenes")
s.shot("o5-linea")
pull("asa-1", -60, 25)
line = next(one for one in shapes() if one.line and one.line[0] > 0.7)
check(line.box[2] < 480 and abs(line.box[1] - line.box[3]) < 0.1, f"su punta la acorta, y sigue recta ({line.box})")
s.tap("cambiar-1", 0.8)
check(not any(one.line and one.line[0] > 0.79 and one.line[1] < 0.01 and one.line[2] < 0.01 for one in shapes()), "cambia de color")
s.tap("aspecto-pieza", 0.8)
s.tap("grosor-2", 0.8)
check(any(abs(one.width - 4) < 0.1 for one in shapes()), "y de grosor")
s.shot("o6-grosor")
s.back()
check(held() is not None, "atrás cierra el panel")
s.back()
check(held() is None and s.state("editing"), "atrás la suelta")
s.tap_at(at(200, 440), 1.0)
check(held() is not None and s.whole("pieza-entera"), "de una tabla se coge una línea")
s.tap("pieza-entera", 0.8)
check(len(held()["handles"]) == 4, "o toda la tabla")
s.shot("o7-tabla")
count = len(shapes())
s.tap("borrar", 0.8)
check(len(shapes()) == count - 6, f"que se quita de una vez ({count} → {len(shapes())})")
undo()
check(len(shapes()) == count, "y vuelve")
s.tap_at(at(122, 630), 1.0)
check(held() is not None and "fill" in held()["look"], "un recuadro")
s.tap("aspecto-pieza", 0.8)
s.tap("fill", 0.8)
check(any(one.kind == "box" and one.filled for one in shapes()), "se rellena")
s.shot("o8-relleno")
s.back()
s.back()
s.tap_at(at(450, 750), 1.0)
check(held() is None, "donde no hay nada, no se coge nada")
s.back()
check(not s.state("editing") and not s.state("arranging"), "atrás termina")

# ---- It is in the file, and after closing by force it comes back. ----
s.open(work)
check(s.reader.recovered > 0 and any(one.kind == "box" and one.filled for one in shapes()), "cerrada de golpe, no se pierde")
s.reader.save()
wait(5, lambda: not s.reader.saving)
with pymupdf.open(work) as saved:
    check(any(one.kind == "box" and one.filled for one in page_shapes(saved, 0)) and len(page_images(saved, 0)) == 1, "y se guarda en el PDF")
finish()
