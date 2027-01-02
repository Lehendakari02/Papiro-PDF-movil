#!/bin/bash
# That no compiled piece of the .apk asks for the helper of the threads'
# variables of the old Androids (__emutls_get_address): with Android 10 as the
# least, nobody has it, and the piece would not load. The phone's .apk is not
# tried in the emulator, so this has to be seen here.
#
#     bash android/piezas_sueltas.sh FOLDER
set -euo pipefail
apk=$(ls "$1"/*.apk | head -1)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
unzip -q "$apk" 'lib/*' -d "$tmp/apk"
mkdir "$tmp/python"
tar xzf "$(ls "$tmp"/apk/lib/*/libpybundle.so)" -C "$tmp/python"
bad=0; seen=0
while read -r piece; do
  symbols=$(readelf --dyn-syms -W "$piece" 2>/dev/null) || continue
  seen=$((seen + 1))
  if grep -q "UND __emutls_get_address" <<< "$symbols"; then echo "No cargaría: ${piece#"$tmp"/}"; bad=1; fi
done < <(find "$tmp" -name "*.so*" -type f ! -name libpybundle.so)
echo "$seen piezas miradas"
[ "$seen" -gt 20 ] && [ "$bad" = 0 ]
