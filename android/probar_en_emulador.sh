#!/bin/bash
# Installs the .apk in the running emulator, opens it and prints screenshots
# (base64 between "=== screenshot NAME ===" and "=== end NAME ===") and the
# app's log, so they can be read from the job's log.
set -u
apk=$(ls "$1"/*.apk | head -1)
aapt=$(ls "$ANDROID_HOME"/build-tools/*/aapt | tail -1)
package=$("$aapt" dump badging "$apk" | sed -n "s/^package: name='\([^']*\)'.*/\1/p")
echo "Paquete: $package; tamaño: $(du -h "$apk" | cut -f1)"
adb install -r "$apk"
adb logcat -c
start=$(date +%s.%N)
adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1
shot() {
  adb exec-out screencap -p > "/tmp/$1.png"
  echo "=== screenshot $1 ==="; base64 -w0 "/tmp/$1.png"; echo; echo "=== end $1 ==="
}
for i in $(seq 1 60); do
  if grep -q "Primera página" /tmp/registro.txt; then break; fi
  sleep 1
done
echo "Abierta en unos $(echo "$(date +%s.%N) - $start" | bc) s (desde que se pulsa el icono)"
sleep 2
shot inicio
# Two fingers can't be done with adb input; a double tap zooms in.
adb shell input tap 540 1200; adb shell input tap 540 1200
sleep 2
shot doble-toque
adb shell input swipe 540 1800 540 600 300
sleep 2
shot deslizar
echo "=== registro ==="
adb logcat -d > /tmp/registro.txt
grep -v "extracting" /tmp/registro.txt \
  | grep -iE "python|qt|papiro|mupdf|fatal|crash|AndroidRuntime|DEBUG|linker|dlopen|libc" | tail -300
grep -q "Primera página" /tmp/registro.txt
