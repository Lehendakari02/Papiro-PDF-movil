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
# The Python bundle is a .tar.gz disguised as lib/<arch>/libpybundle.so.
tmp=$(mktemp -d)
unzip -q -o "$apk" 'lib/*/libpybundle.so' -d "$tmp" 2>/dev/null
bundle=$(ls "$tmp"/lib/*/libpybundle.so 2>/dev/null | head -1)
if [ -n "$bundle" ]; then
  echo "--- Paquete de Python, por carpeta (sin comprimir) ---"
  tar tzvf "$bundle" | awk '{n=split($6,a,"/"); d=a[1]; for (i=2;i<n && i<=4;i++) d=d"/"a[i]; s[d]+=$3} END {for (d in s) print s[d], d}' \
    | sort -nr | head -40
  echo "--- Paquete de Python, lo que más pesa ---"
  tar tzvf "$bundle" | awk '{print $3, $6}' | sort -nr | head -25
fi
rm -rf "$tmp"
