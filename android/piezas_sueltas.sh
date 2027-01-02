#!/bin/bash
# That every compiled piece of the .apk finds the helper of the threads'
# variables of the old Androids (__emutls_get_address), if it asks for it: in
# itself or in the libraries it names. With Android 10 as the least, Python's
# library stopped having it and cffi did not load. The phone's .apk is not
# tried in the emulator, so this has to be seen here.
#
#     bash android/piezas_sueltas.sh FOLDER
set -euo pipefail
apk=$(ls "$1"/*.apk | head -1)
tmp=$(mktemp -d); trap 'chmod -R u+w "$tmp"; rm -rf "$tmp"' EXIT
unzip -q "$apk" 'lib/*' -d "$tmp/apk"
mkdir "$tmp/python"
tar xzf "$(ls "$tmp"/apk/lib/*/libpybundle.so)" -C "$tmp/python"
python3 - "$tmp" <<'P'
import re, subprocess, sys
from pathlib import Path
NAME = "__emutls_get_address"
pieces = {}
for path in sorted(Path(sys.argv[1]).rglob("*.so*")):
    if not path.is_file() or path.read_bytes()[:4] != b"\x7fELF":
        continue
    said = subprocess.run(["readelf", "-dW", "--dyn-syms", path], capture_output=True, text=True, check=True).stdout
    lines = [line.split() for line in said.splitlines() if NAME in line]
    pieces[path.name] = (re.findall(r"\(NEEDED\).*\[(.*)\]", said), any("UND" in line for line in lines),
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
print(len(pieces), "piezas miradas")
asking = [name for name, piece in pieces.items() if piece[1]]
for name in asking:
    print(f"{name}: lo encuentra en {found(name)}" if found(name) else f"No cargaría: {name}")
if len(pieces) < 20 or not all(map(found, asking)):
    sys.exit(1)
P
