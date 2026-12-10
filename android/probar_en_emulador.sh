#!/bin/bash
# Installs the .apk in the running emulator, opens it, tries the gestures
# (two-finger pinch, moving, double tap) and prints screenshots (base64
# between "=== screenshot NAME ===" and "=== end NAME ===") and the app's
# log, so they can be read from the job's log.
set -u
apk=$(ls "$1"/*.apk | head -1)
aapt=$(ls "$ANDROID_HOME"/build-tools/*/aapt | tail -1)
package=$("$aapt" dump badging "$apk" | sed -n "s/^package: name='\([^']*\)'.*/\1/p")
echo "Paquete: $package; tamaño: $(du -h "$apk" | cut -f1)"
# Root, to write touches straight to the touchscreen (see pinch below).
adb root > /dev/null; sleep 2; adb wait-for-device
adb install -r "$apk"
sleep 10  # let Android finish with the new package before opening it
adb logcat -G 16M > /dev/null 2>&1 || true
adb logcat -c
# Everything the phone logs, from now on, in a file (the log buffer is small
# and the system writes a lot).
adb logcat -v time > /tmp/todo.txt 2>&1 &
logger=$!
start=$(date +%s.%N)
adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1
shot() {
  adb exec-out screencap -p > "/tmp/$1.png"
  echo "=== screenshot $1 ==="; base64 -w0 "/tmp/$1.png"; echo; echo "=== end $1 ==="
}
log() { cp /tmp/todo.txt /tmp/registro.txt; }
wait_for() {  # wait_for TEXT SECONDS: until the app writes TEXT in its log
  for i in $(seq 1 "$2"); do
    log; grep -q "$1" /tmp/registro.txt && return 0
    sleep 1
  done
  return 1
}
fails=0
check() { if "$@"; then echo "OK   $desc"; else echo "FALLA $desc"; fails=$((fails + 1)); fi; }

# Right after installing, Android may still be finishing with the package and
# close the app it just started; then it is opened once more.
if ! wait_for "Primera página" 60 && [ -z "$(adb shell pidof "$package" | tr -d '\r')" ]; then
  echo "Android cerró la app al abrirla (seguía instalándola); se abre otra vez"
  adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1 > /dev/null
fi
desc="se abre y enseña la primera página"; check wait_for "Primera página" 90
echo "Abierta en unos $(echo "$(date +%s.%N) - $start" | bc) s (desde que se pulsa el icono)"
# Let the first pages finish drawing before touching (a slow emulator).
sleep 8
shot inicio

# Two fingers: adb input only sends one, so the touches are written straight
# to the emulator's touchscreen (Linux multi-touch protocol B).
size=$(adb shell wm size | sed -n 's/.*: \([0-9]*\)x\([0-9]*\).*/\1 \2/p' | tail -1)
read -r width height <<< "$size"
device=$(adb shell getevent -pl 2>/dev/null | awk '/^add device/ {d=$4} /ABS_MT_POSITION_X/ {print d; exit}')
max_x=$(adb shell getevent -pl "$device" | awk '/ABS_MT_POSITION_X/ {for (i=1;i<=NF;i++) if ($i=="max") print $(i+1)}' | tr -d ',\r')
max_y=$(adb shell getevent -pl "$device" | awk '/ABS_MT_POSITION_Y/ {for (i=1;i<=NF;i++) if ($i=="max") print $(i+1)}' | tr -d ',\r')
echo "Pantalla ${width}x${height}; tacto en $device (0-$max_x, 0-$max_y)"
adb shell getevent -pl "$device"
# Android takes a touch with no pressure as a finger hovering, not touching.
has() { adb shell getevent -pl "$device" | grep -q "$1"; }
pressure=""; has ABS_MT_PRESSURE && pressure=yes
major=""; has ABS_MT_TOUCH_MAJOR && major=yes
ev() { script+="sendevent $device $1 $2 $3;"; }
finger() {  # finger SLOT X Y [new]: puts a finger (screen pixels) on the touch slot
  ev 3 47 "$1"
  [ "${4:-}" = new ] && ev 3 57 $(( $1 + 1 ))
  ev 3 53 $(( $2 * max_x / width )); ev 3 54 $(( $3 * max_y / height ))
  [ -n "$pressure" ] && ev 3 58 60
  [ -n "$major" ] && ev 3 48 6
}
lift() { ev 3 47 "$1"; ev 3 57 -1; }
pinch() {  # pinch CX CY FROM TO: two fingers, horizontally, from FROM to TO px apart
  local cx=$1 cy=$2 from=$3 to=$4 steps=12 i d new
  script=""
  for i in $(seq 0 $steps); do
    d=$(( (from + (to - from) * i / steps) / 2 ))
    new=""; [ "$i" = 0 ] && new=new
    finger 0 $((cx - d)) "$cy" $new; finger 1 $((cx + d)) "$cy" $new
    [ "$i" = 0 ] && ev 1 330 1
    ev 0 0 0; script+="sleep 0.03;"
  done
  lift 0; lift 1; ev 1 330 0; ev 0 0 0
  adb shell "$script"
}
taps() {  # taps X Y N: one tap (N=1) or a double tap (N=2)
  python3 "$(dirname "$0")/toques.py" /tmp/toques "$1" "$2" "$max_x" "$max_y" "$width" "$height"
  adb push /tmp/toques/abajo /tmp/toques/arriba /tmp/toques/doble /data/local/tmp/ > /dev/null
  if [ "$3" = 2 ]; then
    adb shell "cat /data/local/tmp/doble > $device"
  else
    adb shell "cat /data/local/tmp/abajo > $device; sleep 0.05; cat /data/local/tmp/arriba > $device"
  fi
}
cx=$((width / 2)); cy=$((height / 2))
pinch $cx $cy 200 900
desc="el pellizco con dos dedos amplía"; check wait_for "Pellizco: zoom [2-6]" 20
desc="al ampliar se dibuja solo el trozo que se ve"; check wait_for "Trozo de la página" 60
sleep 2
shot pellizco
adb shell input swipe $cx $((height * 3 / 4)) $((cx - 300)) $((height / 4)) 400
sleep 1
wait_for "Trozo" 30 > /dev/null
sleep 3
shot mover-ampliado
pinch $cx $cy 900 150
desc="pellizcar al revés vuelve a la página entera"; check wait_for "Pellizco: zoom 1.00" 20
sleep 2
shot pellizco-al-reves
taps $cx $cy 2
desc="el doble toque amplía"; check wait_for "Doble toque: zoom 2.50" 20
sleep 4
shot doble-toque
taps $cx $cy 1
desc="un toque oculta las barras (pantalla completa)"; check wait_for "Barras: ocultas" 15
sleep 2
shot barras-ocultas
taps $cx $cy 1
desc="otro toque las vuelve a enseñar"; check wait_for "Barras: se ven" 15
sleep 2
shot barras-otra-vez

echo "=== registro ==="
kill $logger 2>/dev/null
log
grep -E "Trozo|Pellizco|Doble toque|Primera página" /tmp/registro.txt
echo "--- La app (proceso $(adb shell pidof "$package" | tr -d '\r'), sus mensajes y fallos ---"
grep -v "extracting" /tmp/registro.txt \
  | grep -iE "python|qt|papiro|mupdf|fatal|crash|AndroidRuntime|DEBUG|linker|dlopen|ActivityManager.*(died|crash|Start proc)" \
  | grep -vE "AppsFilter|WindowManager" | tail -250
echo "--- Fallos guardados por Android ---"
adb logcat -d -b crash | tail -80
echo "$fails comprobaciones fallan"
[ "$fails" = 0 ]
