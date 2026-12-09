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
adb install -r "$apk"
adb logcat -c
start=$(date +%s.%N)
adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1
shot() {
  adb exec-out screencap -p > "/tmp/$1.png"
  echo "=== screenshot $1 ==="; base64 -w0 "/tmp/$1.png"; echo; echo "=== end $1 ==="
}
log() { adb logcat -d > /tmp/registro.txt; }
wait_for() {  # wait_for TEXT SECONDS: until the app writes TEXT in its log
  for i in $(seq 1 "$2"); do
    log; grep -q "$1" /tmp/registro.txt && return 0
    sleep 1
  done
  return 1
}
fails=0
check() { if "$@"; then echo "OK   $desc"; else echo "FALLA $desc"; fails=$((fails + 1)); fi; }

desc="se abre y enseña la primera página"; check wait_for "Primera página" 90
echo "Abierta en unos $(echo "$(date +%s.%N) - $start" | bc) s (desde que se pulsa el icono)"
sleep 2
shot inicio

# Two fingers: adb input only sends one, so the touches are written straight
# to the emulator's touchscreen (Linux multi-touch protocol B).
size=$(adb shell wm size | sed -n 's/.*: \([0-9]*\)x\([0-9]*\).*/\1 \2/p' | tail -1)
read -r width height <<< "$size"
device=$(adb shell getevent -pl 2>/dev/null | awk '/^add device/ {d=$4} /ABS_MT_POSITION_X/ {print d; exit}')
max_x=$(adb shell getevent -pl "$device" | awk '/ABS_MT_POSITION_X/ {for (i=1;i<=NF;i++) if ($i=="max") print $(i+1)}' | tr -d ',\r')
max_y=$(adb shell getevent -pl "$device" | awk '/ABS_MT_POSITION_Y/ {for (i=1;i<=NF;i++) if ($i=="max") print $(i+1)}' | tr -d ',\r')
echo "Pantalla ${width}x${height}; tacto en $device (0-$max_x, 0-$max_y)"
pinch() {  # pinch CX CY FROM TO: two fingers, horizontally, from FROM to TO px apart
  local cx=$1 cy=$2 from=$3 to=$4 steps=12 script="" i d x0 x1 sy
  sy=$((cy * max_y / height))
  for i in $(seq 0 $steps); do
    d=$(( (from + (to - from) * i / steps) / 2 ))
    x0=$(( (cx - d) * max_x / width )); x1=$(( (cx + d) * max_x / width ))
    script+="sendevent $device 3 47 0;"
    [ "$i" = 0 ] && script+="sendevent $device 3 57 1;"
    script+="sendevent $device 3 53 $x0;sendevent $device 3 54 $sy;"
    script+="sendevent $device 3 47 1;"
    [ "$i" = 0 ] && script+="sendevent $device 3 57 2;"
    script+="sendevent $device 3 53 $x1;sendevent $device 3 54 $sy;"
    [ "$i" = 0 ] && script+="sendevent $device 1 330 1;"
    script+="sendevent $device 0 0 0;sleep 0.03;"
  done
  script+="sendevent $device 3 47 0;sendevent $device 3 57 -1;sendevent $device 3 47 1;sendevent $device 3 57 -1;"
  script+="sendevent $device 1 330 0;sendevent $device 0 0 0"
  adb shell "$script"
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
pinch $cx $cy 900 250
desc="pellizcar al revés vuelve a la página entera"; check wait_for "Pellizco: zoom 1.00" 20
sleep 2
shot pellizco-al-reves
adb shell input tap $cx $cy; adb shell input tap $cx $cy
desc="el doble toque amplía"; check wait_for "Doble toque: zoom 2.50" 20
sleep 4
shot doble-toque
adb shell input tap $cx $cy; sleep 2
shot barras-ocultas

echo "=== registro ==="
log
grep -E "Trozo|Pellizco|Doble toque|Primera página" /tmp/registro.txt
grep -v "extracting" /tmp/registro.txt \
  | grep -iE "python|qt|papiro|mupdf|fatal|crash|AndroidRuntime|DEBUG|linker|dlopen|libc" | tail -200
echo "$fails comprobaciones fallan"
[ "$fails" = 0 ]
