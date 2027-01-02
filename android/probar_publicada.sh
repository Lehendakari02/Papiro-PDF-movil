#!/bin/bash
# The signed .apk, exactly the one people will download, on the emulator:
# that it goes in, opens, shows the sample PDF and lets itself be put on again
# (an update). All the rest is tried on the test .apk (probar_en_emulador.sh),
# but that one is built another way: this is the only look at the real one.
#
#     android/probar_publicada.sh Papiro-PDF-1.0.0-x86_64.apk
set -u
apk=$1
package=org.papiropdf.papiropdf
fails=0
check() { if "$@"; then echo "OK   $desc"; else echo "FALLA $desc"; fails=$((fails + 1)); fi; }
seen() {  # seen TEXT SECONDS: the app writes TEXT in its log
  for _ in $(seq 1 "$2"); do
    adb logcat -d -v time > /tmp/publicada.txt 2>/dev/null
    grep -q "$1" /tmp/publicada.txt && return 0
    sleep 1
  done
  return 1
}
shot() { adb exec-out screencap -p > "/tmp/$1.png"; echo "=== screenshot $1 ==="; base64 -w0 "/tmp/$1.png"; echo; echo "=== end $1 ==="; }
alive() { [ -n "$(adb shell pidof $package | tr -d '\r')" ]; }
closed() { ! adb shell dumpsys package $package | grep -E "^ *(pkgF|f)lags=" | grep -q DEBUGGABLE; }
open() { adb shell monkey -p $package -c android.intent.category.LAUNCHER 1 > /dev/null 2>&1; }

adb wait-for-device
adb shell settings put global hide_error_dialogs 1
adb logcat -G 16M > /dev/null 2>&1; adb logcat -c
desc="se instala"; check adb install "$apk"
desc="no es la versión de pruebas"; check closed
open
desc="se abre, con la bienvenida"; check seen "Sitio ver-ejemplo" 90
sleep 4; shot firmada-bienvenida
read -r x y < <(grep -o "Sitio ver-ejemplo [0-9]* [0-9]*" /tmp/publicada.txt | tail -1 | cut -d' ' -f3-)
[ -n "${x:-}" ] && adb shell input tap "$x" "$y"
sleep 5; shot firmada-ejemplo
desc="sigue abierta al ver el ejemplo"; check alive
desc="enseña la primera página"; check seen "Primera página en" 20

adb logcat -c
desc="se pone encima de la que había"; check adb install -r "$apk"
open
desc="se abre después de ponerla encima"; check seen "Primera página en" 90
sleep 3; shot firmada-otra-vez
desc="sigue abierta"; check alive

echo "=== registro ==="
grep -iE "python|papiro|AndroidRuntime|FATAL|dlopen" /tmp/publicada.txt | cut -c1-300 | tail -80
adb logcat -d -b crash | tail -40
echo "$fails comprobaciones fallan"
exit $((fails > 0))
