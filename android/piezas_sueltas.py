"""That every compiled piece of the .apk finds the helper of the threads'
variables of the old Androids (__emutls_get_address), if it asks for it: in
itself or in the libraries it names. With Android 10 as the least, Python's
library stopped having it and cffi did not load. The phone's .apk is not tried
in the emulator, so this has to be seen here.

And that each one begins with «lib»: of the others, Android puts none in the
phone unless it is a test .apk.

    python3 android/piezas_sueltas.py FOLDER
"""

import io
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

NAME = "__emutls_get_address"


def libraries(apk):
    """(name, bytes) of each piece: the .apk's and the ones in its Python bundle."""
    with zipfile.ZipFile(apk) as package:
        for name in package.namelist():
            if not name.startswith("lib/") or not name.endswith(".so"):
                continue
            data = package.read(name)
            if not name.endswith("/libpybundle.so"):
                yield Path(name).name, data
                continue
            with tarfile.open(fileobj=io.BytesIO(data)) as bundle:
                for member in bundle:
                    if member.isfile() and ".so" in Path(member.name).name:
                        yield Path(member.name).name, bundle.extractfile(member).read()


pieces = {}  # name: what it needs, whether it asks for the helper, whether it has it
with tempfile.TemporaryDirectory() as folder:
    file = Path(folder, "pieza.so")
    for name, data in libraries(next(Path(sys.argv[1]).glob("*.apk"))):
        if data[:4] != b"\x7fELF":
            continue
        file.write_bytes(data)
        said = subprocess.run(["readelf", "-dW", "--dyn-syms", file], capture_output=True, text=True, check=True).stdout
        lines = [line.split() for line in said.splitlines() if NAME in line]
        pieces[name] = (re.findall(r"\(NEEDED\).*\[(.*)\]", said), any("UND" in line for line in lines),
                        any("UND" not in line for line in lines))


def found(name):
    seen, queue = set(), [name]
    while queue:
        name = queue.pop()
        if name in seen or name not in pieces:
            continue
        seen.add(name)
        if pieces[name][2]:
            return name
        queue += pieces[name][0]
    return None


print(len(pieces), "piezas miradas")
with zipfile.ZipFile(next(Path(sys.argv[1]).glob("*.apk"))) as package:
    left = [name for name in package.namelist() if name.startswith("lib/") and not Path(name).name.startswith("lib")]
if left:
    sys.exit("Android no pondría en el móvil (no empiezan por «lib»): " + ", ".join(left))
asking = [name for name, piece in pieces.items() if piece[1]]
for name in asking:
    print(f"{name}: lo encuentra en {found(name)}" if found(name) else f"No cargaría: {name}")
if not any(name.startswith("_cffi_backend") for name in pieces):
    sys.exit("No están las piezas de Python")
if not all(found(name) for name in asking):
    sys.exit(1)
