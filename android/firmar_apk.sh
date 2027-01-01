#!/bin/bash
# Signs a .apk with Papiro's key, and checks it: the same key always, or phones
# refuse to put the new version over the one they have.
#
#     PAPIRO_CLAVE=clave.p12 PAPIRO_PALABRA=… android/firmar_apk.sh ENTRADA.apk SALIDA.apk [HUELLA]
#
# HUELLA is a file with the fingerprint the key must have (SHA-256 of its
# certificate, public): with another key nothing is left in SALIDA. The key
# itself is never in the repository: Bitwarden and the secrets of GitHub.
set -euo pipefail
in=$1; out=$2; wanted=${3:-}
: "${PAPIRO_CLAVE:?falta el archivo de la clave}" "${PAPIRO_PALABRA:?falta la contraseña de la clave}"
export PAPIRO_PALABRA
tools=$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
"$tools/zipalign" -P 16 -f 4 "$in" "$work/alineado.apk"
# (The password by its name, not on the command line, where other programs see it.)
"$tools/apksigner" sign --ks "$PAPIRO_CLAVE" --ks-type PKCS12 --ks-pass env:PAPIRO_PALABRA \
  --v2-signing-enabled true --v3-signing-enabled true --out "$work/firmado.apk" "$work/alineado.apk"
"$tools/apksigner" verify --print-certs "$work/firmado.apk" > "$work/visto.txt"
print=$(grep -im1 'certificate SHA-256 digest' "$work/visto.txt" | grep -oE '[0-9a-f]{64}')
if [ -n "$wanted" ] && [ "$print" != "$(tr -d ': \n\r' < "$wanted" | tr 'A-F' 'a-f')" ]; then
  echo "Esta clave no es la de Papiro (su huella es $print): no se firma nada." >&2
  exit 1
fi
mv "$work/firmado.apk" "$out"
echo "Firmado: $out (huella $print)"
