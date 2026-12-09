#!/bin/bash
# Prints what takes room in the .apk: its biggest files and, inside the
# Python bundle, the biggest folders. To keep an eye on the size in each PR.
set -u
apk=$(ls "$1"/*.apk 2>/dev/null | head -1)
[ -n "$apk" ] || { echo "No hay .apk"; exit 0; }
echo "Tamaño del .apk: $(du -h "$apk" | cut -f1) ($(stat -c %s "$apk") bytes)"
echo "--- Lo que más pesa (comprimido, sin comprimir, nombre) ---"
unzip -lv "$apk" | awk 'NR>3 && $1 ~ /^[0-9]+$/ {print $3, $1, $8}' | sort -nr | head -60
echo "--- Por carpeta (comprimido) ---"
unzip -lv "$apk" | awk 'NR>3 && $1 ~ /^[0-9]+$/ {n=split($8,a,"/"); d=(n>1)?a[1]"/"a[2]:a[1]; s[d]+=$3} END {for (d in s) print s[d], d}' | sort -nr | head -30
# The Python bundle is packed inside the .apk; list it too if we find it.
dist=$(ls -d "$2"/.buildozer/android/platform/build-*/dists/* 2>/dev/null | head -1)
if [ -n "$dist" ]; then
  echo "--- Carpetas del paquete de Python ($dist) ---"
  find "$dist" -maxdepth 1 | head -40
  for d in "$dist"/_python_bundle* "$dist"/private "$dist"/libs "$dist"/src/main/jniLibs "$dist"/src/main/assets; do
    [ -e "$d" ] && du -h --max-depth=4 "$d" 2>/dev/null | sort -hr | head -40
  done
fi
