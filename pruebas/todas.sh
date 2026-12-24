#!/bin/bash
# Every screen test in every size, as many at once as processors there are:
#
#     bash pruebas/todas.sh [CARPETA]
#
# Each one has its own settings, so they do not get in each other's way. The
# screenshots and what each one says are left in CARPETA.
cd "$(dirname "$0")/.." || exit 1
folder=$(mkdir -p "${1:-pruebas/capturas}" && cd "${1:-pruebas/capturas}" && pwd)
export folder QT_QPA_PLATFORM=offscreen
python herramientas/idiomas.py --check || exit 1
one() {
  local out="$folder/$2/$1" settings
  mkdir -p "$out"; settings=$(mktemp -d)
  if XDG_CONFIG_HOME=$settings PAPIRO_PRUEBA_TAMANO=$2 timeout 600 \
      python "pruebas/probar_$1.py" "$out" > "$out/registro.txt" 2>&1; then
    echo "OK    $1 $2 ($(grep -c "^OK" "$out/registro.txt") comprobaciones)"
  else
    # In one go, so what two of them say is not mixed.
    echo "FALLA $1 $2
$(tail -60 "$out/registro.txt")"
    return 1
  fi
}
export -f one
for test in pruebas/probar_*.py; do
  name=$(basename "$test" .py)
  for size in 412x915 360x640 915x412 800x1280; do echo "${name#probar_} $size"; done
done | xargs -P "$(nproc)" -L 1 bash -c 'one "$0" "$1"'
