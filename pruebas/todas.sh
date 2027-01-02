#!/bin/bash
# Every screen test in every size, as many at once as processors there are:
#
#     bash pruebas/todas.sh [CARPETA]
#
# PAPIRO_MEDIDAS="412x915 360x640": only in those.
# Each one has its own settings, so they do not get in each other's way. The
# screenshots and what each one says are left in CARPETA.
cd "$(dirname "$0")/.." || exit 1
folder=$(mkdir -p "${1:-pruebas/capturas}" && cd "${1:-pruebas/capturas}" && pwd)
export folder QT_QPA_PLATFORM=offscreen
python herramientas/idiomas.py --check || exit 1
one() {
  local out="$folder/$2/$1$3" settings
  mkdir -p "$out"; settings=$(mktemp -d)
  if XDG_CONFIG_HOME=$settings PAPIRO_PRUEBA_TAMANO=$2 PAPIRO_PRUEBA_IDIOMAS=${3//-/ } timeout 900 \
      python "pruebas/probar_$1.py" "$out" > "$out/registro.txt" 2>&1; then
    echo "OK    $1 $2$3 ($(grep -c "^OK" "$out/registro.txt") comprobaciones)"
  else
    # In one go, so what two of them say is not mixed. First, what went wrong:
    # closing, the screen says a hundred times that there is no document.
    echo "FALLA $1 $2$3 (salida $?)
$(grep -a "^FALLA" "$out/registro.txt")
$(grep -av "of null$" "$out/registro.txt" | tail -40)"
    return 1
  fi
}
export -f one
for test in pruebas/probar_*.py; do
  name=$(basename "$test" .py)
  for size in ${PAPIRO_MEDIDAS:-412x915 360x640 915x412 800x1280}; do
    if [ "$name" = probar_idiomas ]; then  # the longest one by far: in three parts
      printf '%s\n' "idiomas $size -en-ca" "idiomas $size -eu-gl" "idiomas $size -es-en"
    else
      echo "${name#probar_} $size"
    fi
  done
done | xargs -P "$(nproc)" -L 1 bash -c 'one "$0" "$1" "$2"'
