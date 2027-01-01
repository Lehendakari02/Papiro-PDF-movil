"""«Versión de Papiro»: looking for a new one, downloading it and handing it to Android.

GitHub is a made-up one: its answer and its file, right, broken or cut.
"""

import hashlib
import io
import json
import sys
import urllib.error

from pantalla import DATA, LOG, ROOT, Screen, check, finish, wait

import novedad
from version import VERSION, code

s = Screen(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pruebas" / "capturas")

APK = b"PK" + bytes(range(256)) * 12000  # 3 MB
REPO = "https://github.com/Lehendakari02/Papiro-PDF-movil/releases"


class Answer(io.BytesIO):
    headers = {}


class GitHub:
    def __init__(self, version="1.2.0", names=("arm64", "x86_64"), data=APK, error=None):
        self.version, self.names, self.data, self.error = version, names, data, error
        self.asked, self.downloads = 0, 0

    def __call__(self, url, timeout):
        self.asked += 1
        if self.error:
            raise self.error
        if url.endswith(".apk"):
            self.downloads += 1
            return Answer(self.data)
        return Answer(json.dumps({
            "tag_name": "v" + self.version, "html_url": f"{REPO}/tag/v{self.version}",
            "assets": [{"name": f"Papiro-PDF-{self.version}-{name}.apk", "size": len(APK),
                        "browser_download_url": f"{REPO}/download/v{self.version}/Papiro-PDF-{self.version}-{name}.apk",
                        "digest": "sha256:" + hashlib.sha256(APK).hexdigest()} for name in self.names]}).encode())


MADE = []  # the panel keeps the one it was made with


def with_github(github, **how):
    import main

    news = novedad.News(main.settings(), DATA, github, machine="aarch64", **how)
    type(s.reader)._news = news
    MADE.append(news)
    return news


def still(news, seconds=8):
    return wait(seconds, lambda: not news.busy)


ORDER = DATA / "papiro-instalar.txt"
FOLDER = DATA / "actualizacion"
SETTINGS = s.reader.settings

# By itself: only where it is meant to, once a day, and not if it is turned off.
quiet = GitHub()
news = with_github(quiet)
news.look(False)
still(news)
check(quiet.asked == 0, "en el ordenador no pregunta sola")
news = with_github(quiet, by_itself=True)
s.reader.lookForNews()
check(wait(8, lambda: news.state == "hay"), "sola, encuentra la nueva")
wait(0.5)
check(s.seen("deshacer-aviso"), "y lo dice en un aviso")
s.shot("v0-aviso")
s.tap("deshacer-aviso")
check(s.popup("newsPanel"), "«Ver» abre el panel")
wait(0.5)
s.shot("v1-hay")
check(all(s.whole(name) for name in ("version-poner", "version-luego", "version-avisar")), "todo cabe en la pantalla")
asked = quiet.asked
news.look(False)
still(news)
check(quiet.asked == asked, "el mismo día no vuelve a preguntar")

# Downloading it: whole, checked, and the order to the Java side.
s.tap("version-poner")
check(wait(10, lambda: news.state == "instalando"), "se descarga")
wait(0.5)
s.shot("v2-instalando")
check(ORDER.read_text() == "Papiro-PDF-1.2.0-arm64.apk\n", "la orden a Android dice cuál")
check((FOLDER / "Papiro-PDF-1.2.0-arm64.apk").read_bytes() == APK, "el .apk está entero")
s.tap("version-poner")
check(still(news) and quiet.downloads == 1, "otra vez: ya está, no se baja dos veces")

# A file that is not the published one is never handed over.
ORDER.unlink()
(FOLDER / "Papiro-PDF-1.2.0-arm64.apk").write_bytes(b"otra cosa")
for data, why in ((APK[:-5] + b"cinco", "cambiado"), (APK[:1000], "a medias")):
    news = with_github(GitHub(data=data))
    news.look(True)
    still(news)
    news.fetch()
    check(wait(8, lambda: news.state == "fallo") and not ORDER.exists(), f"un archivo {why} no se instala")
    check(not list(FOLDER.glob("*")), "y no queda nada a medias")

# "Ahora no": not mentioned again, still in the panel.
said = []
news = with_github(GitHub(), by_itself=True)
news.found.connect(said.append)
news.look(True)
still(news)
news.skip()
SETTINGS.setValue(novedad.LOOKED, 0)
news.look(False)
still(news)
wait(0.3)
check(said == [] and news.state == "hay", "«Ahora no» no vuelve a avisar de esa")

# Nothing new, none for this phone, no network, turned off.
for github, state in ((GitHub(VERSION), "al-dia"), (GitHub(names=("x86_64",)), "al-dia"), (GitHub(names=()), "al-dia"),
                      (GitHub(error=urllib.error.HTTPError(REPO, 404, "", {}, None)), "al-dia"),
                      (GitHub(error=OSError("sin red")), "sin-red")):
    news = with_github(github)
    news.look(True)
    still(news)
    check(news.state == state, f"{github.error or github.names or 'sin archivos'}: {state}")


# On mobile data GitHub often says «too many questions»: then, from its page.
class Shared(novedad.Connection):
    tag, sums = "v3.0.0", True

    def _open(self, url, timeout, method="GET"):
        if url == novedad.updates.LATEST_URL:
            raise urllib.error.HTTPError(url, 403, "rate limit exceeded", {}, None)
        name = f"Papiro-PDF-{self.tag[1:]}-arm64.apk"
        answer = Answer({"SHA256SUMS.txt": f"{hashlib.sha256(APK).hexdigest()}  {name}\n".encode(), name: APK}.get(url.rsplit("/", 1)[1], b""))
        if url.endswith("SHA256SUMS.txt") and not self.sums:
            raise urllib.error.HTTPError(url, 404, "", {}, None)
        answer.url = f"{REPO}/tag/{self.tag}" if self.tag else REPO
        answer.headers = {"Content-Length": str(len(APK))}
        return answer


for tag, sums, state in (("v3.0.0", True, "hay"), ("v3.0.0", False, "al-dia"), ("", True, "al-dia"), ("v" + VERSION, True, "al-dia")):
    shared = Shared()
    shared.tag, shared.sums = tag, sums
    news = with_github(shared)
    news.look(True)
    still(news)
    check(news.state == state, f"GitHub no contesta a su manera, y se mira en su página ({tag or 'sin versiones'}, {sums}): {state}")
    if state == "hay":
        ORDER.unlink(missing_ok=True)
        news.fetch()
        still(news)
        check(news.state == "instalando" and ORDER.exists(), "y se descarga y comprueba igual")
        ORDER.unlink(missing_ok=True)
        (FOLDER / "Papiro-PDF-3.0.0-arm64.apk").unlink()
off = GitHub()
news = with_github(off, by_itself=True)
SETTINGS.setValue(novedad.LOOKED, 0)
news.wanted = False
news.look(False)
still(news)
check(off.asked == 0, "apagado, no pregunta")
news.wanted = True

# From «Aspecto»: which version this is.
s.window.goBack()
wait(0.6)
news = type(s.reader)._news = MADE[1]
news._opener = GitHub(VERSION)
news._tell("")
s.tap("aspecto")
s.shot("v3-aspecto")
s.tap("version")
check(wait(5, lambda: news.state == "al-dia"), "al abrir el panel, mira")
wait(0.5)
s.shot("v4-al-dia")

# What was installed is not kept.
FOLDER.mkdir(exist_ok=True)
for version in ("0.1.0", VERSION, "7.0.0"):
    (FOLDER / f"Papiro-PDF-{version}-arm64.apk").write_bytes(b"x")
news.clean()
check([f.name for f in FOLDER.iterdir()] == ["Papiro-PDF-7.0.0-arm64.apk"], "lo ya instalado se borra")
check(code("1.2.3") == 10203 and code() > 0, "el número de Android crece con la versión")
check(not any("Traceback" in line or "Error:" in line and "HTTP" not in line for line in LOG), "sin errores")
finish()
