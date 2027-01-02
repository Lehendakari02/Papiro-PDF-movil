#!/bin/bash
# Installs the .apk in the running emulator, opens it, tries the gestures
# (two-finger pinch, moving, double tap) and the bottom bar (search,
# outline, go to page, paper) and prints screenshots (base64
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
# The raw touches (see toques.py) look like a stylus to the keyboard, which
# then opens its "Try out your stylus" lesson over the app: off.
adb shell settings put secure stylus_handwriting_enabled 0
# Android's own notices over the app: "Pixel Launcher isn't responding" (the
# emulator is slow to start) and "Viewing full screen" took the touches.
adb shell settings put global hide_error_dialogs 1
adb shell settings put secure immersive_mode_confirmations confirmed
adb logcat -G 16M > /dev/null 2>&1 || true
adb logcat -c
# Everything the phone logs, from now on, in a file (the log buffer is small
# and the system writes a lot).
# Again if it stops: the emulator goes offline for a moment now and then, and
# every check after that failed for not seeing what the app wrote.
follow_log() {
  local last
  : > /tmp/todo.txt
  while :; do
    last=$(grep -aoE '^[0-9]{2}-[0-9]{2} [0-9:]{8}\.[0-9]{3}' /tmp/todo.txt | tail -1)
    if [ -n "$last" ]; then adb logcat -v time -T "$last"; else adb logcat -v time; fi >> /tmp/todo.txt 2>&1
    sleep 1; adb wait-for-device
  done
}
follow_log &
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
said() {  # what the app and Android say, at the end or wherever this stops
  echo "=== registro ==="
  kill $logger 2>/dev/null; pkill -f "logcat -v time" 2>/dev/null
  log
  grep -E "Trozo|Pasado a PDF|No se puede pasar|Varios:|Traduc|Idioma descargado|Imprimir|imprim|impreso|Medida|Medir|Escala|Plano|Convert|Comparad|Cambio [0-9]|Campo puesto|Formulario, toque|Huecos:|Pellizco|Doble toque|Primera página|Buscar|Búsqueda|Resultado|Índice|Ir a la|Aspecto|Barras|Abierto|Abrir|Recibido|Papiro:|No se puede|Anotar|Dibujo|Seleccionado|Resaltado|Subrayado|Borrado|Elegido|Deshacer|Rehacer|Aviso|Recuperados|Guardado|No guardar|No se pudo|Vuelta a la|Copia guardada|Cambios apartados|Compartir|compartir|Guardar solo|Miniatura|Asa|Atrás|Color|Vuelta|Enlace|contraseña|Marcador|Repaso|repaso|Tus documentos|Quitado|Campo|Firma|Firmar|Firmado|Sello|Puesto|Iniciales|Arranque|Idioma|Mis datos|Rellenado|Reempla|Editar|Párrafos|Texto|Cambio de texto|Forma en|Herramienta|Comentario|Movido|Imagen|Páginas|Voz|Voces|Solo el texto|Cámara|Páginas escaneadas|No se pudo reconocer|Hoja vista|Escaneado|Tapar|Datos|Copia lista|Certificado|Firmas comprobadas|Versión:|instalar" /tmp/registro.txt
  echo "--- La app (proceso $(adb shell pidof "$package" | tr -d '\r'), sus mensajes y fallos ---"
  grep -v "extracting" /tmp/registro.txt \
    | grep -iE "python|qt|papiro|mupdf|fatal|crash|AndroidRuntime|DEBUG|linker|dlopen|ActivityManager.*(died|crash|Start proc)" \
    | grep -vE "AppsFilter|WindowManager" | tail -250
  echo "--- Fallos guardados por Android ---"
  adb logcat -d -b crash | tail -80
}
trap 'echo "La prueba se ha quedado a medias"; said' EXIT
fails=0
check() { if "$@"; then echo "OK   $desc"; else echo "FALLA $desc"; fails=$((fails + 1)); fi; }

no_backup() { ! adb shell dumpsys package "$package" | grep -E "^ *(pkgF|f)lags=" | grep -q ALLOW_BACKUP; }
adb shell dumpsys package "$package" | grep -E "^ *(pkgF|f)lags="
desc="Android no copia lo de la app a la nube"; check no_backup
desc="se abre y enseña la primera página"; check wait_for "Primera página" 90
if ! grep -q "Primera página" /tmp/registro.txt; then  # nothing to try: only why
  shot sin-abrir
  grep -E "$package|ActivityTaskManager|am_|lowmemory|DEBUG  |FATAL" /tmp/registro.txt | cut -c1-300 | tail -150
  exit 1
fi
echo "Abierta en unos $(echo "$(date +%s.%N) - $start" | bc) s (desde que se pulsa el icono)"
# Let the first pages finish drawing before touching (a slow emulator).
sleep 8
# "Pixel Launcher isn't responding", when it came before hiding those notices:
# it goes away with the launcher, which starts again by itself.
if adb shell dumpsys window | grep -q "Application Not Responding"; then
  echo "Aviso de Android por encima: fuera"
  adb shell am force-stop com.google.android.apps.nexuslauncher; sleep 3
fi
shot bienvenida

# Two fingers: adb input only sends one, so the touches are written straight
# to the emulator's touchscreen (Linux multi-touch protocol B).
size=$(adb shell wm size | sed -n 's/.*: \([0-9]*\)x\([0-9]*\).*/\1 \2/p' | tail -1)
read -r width height <<< "$size"
device=$(adb shell getevent -pl 2>/dev/null | awk '/^add device/ {d=$4} /ABS_MT_POSITION_X/ {print d; exit}')
max_x=$(adb shell getevent -pl "$device" | awk '/ABS_MT_POSITION_X/ {for (i=1;i<=NF;i++) if ($i=="max") print $(i+1)}' | tr -d ',\r')
max_y=$(adb shell getevent -pl "$device" | awk '/ABS_MT_POSITION_Y/ {for (i=1;i<=NF;i++) if ($i=="max") print $(i+1)}' | tr -d ',\r')
echo "Pantalla ${width}x${height}; tacto en $device (0-$max_x, 0-$max_y)"
adb shell getevent -pl "$device"
here=$(dirname "$0")
stacks() {  # what each thread of the app is doing, when it does not answer (once)
  [ -e /tmp/pilas.txt ] && return
  local id; id=$(adb shell pidof "$package" | tr -d '\r'); [ -z "$id" ] && { echo "La app no está"; return; }
  echo "=== pilas ==="
  adb shell "su 0 debuggerd -b $id" > /tmp/pilas.txt 2>&1
  awk '/^"/ {name=$0; n=0; print ""; print name; next} /#[0-9]+ pc/ && n++ < 28 {sub(/pc [0-9a-f]+ +/, ""); print substr($0, 1, 190)}' /tmp/pilas.txt | head -700
  adb shell "su 0 kill -3 $id; sleep 4; su 0 sh -c 'ls -t /data/anr/* | head -1 | xargs cat'" 2>&1 | grep -A30 '^"main"\|^"qtMainLoop\|^"Qt' | head -120
  echo "=== fin de las pilas ==="
}
renew_net() {  # the emulator's network is at times not there: what each side says, and it is put on again
  echo "Sin respuesta de GitHub. Desde la máquina: $(curl -sIo /dev/null -w '%{http_code}' --max-time 10 https://github.com)"
  echo "Desde el teléfono:"; adb shell "ping -c 1 -W 5 github.com; nc -w 5 -z github.com 443 && echo llega; ip route; getprop | grep -i dns" 2>&1 | head -12
  adb shell "svc wifi disable; svc data disable; sleep 2; svc wifi enable; svc data enable"; sleep 15
}
times() { log; grep -c "$1" /tmp/registro.txt; }
pinch() {  # pinch CX CY FROM TO: two fingers, horizontally, from FROM to TO px apart
  local cmd="" f
  rm -rf /tmp/pellizco
  python3 "$here/toques.py" pellizco /tmp/pellizco "$@" "$max_x" "$max_y" "$width" "$height"
  adb shell "rm -rf /data/local/tmp/pellizco"; adb push /tmp/pellizco /data/local/tmp/ > /dev/null
  for f in /tmp/pellizco/pellizco-*; do
    cmd+="cat /data/local/tmp/pellizco/$(basename "$f") > $device; sleep 0.03;"
  done
  adb shell "$cmd"
}
taps() {  # taps X Y N: one tap (N=1) or a double tap (N=2)
  python3 "$here/toques.py" toque /tmp/toques "$1" "$2" "$max_x" "$max_y" "$width" "$height"
  adb push /tmp/toques/abajo /tmp/toques/arriba /tmp/toques/doble /data/local/tmp/ > /dev/null
  if [ "$3" = 2 ]; then
    adb shell "cat /data/local/tmp/doble > $device"
  else
    adb shell "cat /data/local/tmp/abajo > $device; sleep 0.05; cat /data/local/tmp/arriba > $device"
  fi
}
cx=$((width / 2)); cy=$((height / 2))
# The first time the app says hello; the sample is behind.
desc="la primera vez da la bienvenida"; check wait_for "Sitio ver-ejemplo" 10
# shellcheck disable=SC2046
taps $(grep -o "Sitio ver-ejemplo [0-9]* [0-9]*" /tmp/registro.txt | tail -1 | awk '{print $3, $4}') 1
sleep 3
shot inicio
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
sleep 2
no_bars() { log; ! grep -q "Barras:" /tmp/registro.txt; }
desc="el doble toque no oculta las barras"; check no_bars
sleep 4
shot doble-toque
# The bottom bar. The app writes where each button is ("Sitio NAME X Y", in
# screen pixels), so the touches land on them wherever the bars end up.
place() { log; grep -o "Sitio $1 [0-9]* [0-9]*" /tmp/registro.txt | tail -1 | awk '{print $3, $4}'; }
press() {  # press NAME [SECONDS]: touch a button once its place is known
  local xy=""
  for i in $(seq 1 10); do xy=$(place "$1"); [ -n "$xy" ] && break; sleep 1; done
  if [ -z "$xy" ]; then echo "No sé dónde está «$1»"; stacks; return 1; fi
  # shellcheck disable=SC2086
  taps $xy 1
  sleep "${2:-2}"
}
menu_end() {  # the document's menu, moved to its end
  adb shell input swipe $cx $((height * 3 / 4)) $cx $((height / 4)) 200; sleep 2
}
taps $cx $cy 2
desc="doble toque: vuelve al ancho de la página"; check wait_for "Doble toque: zoom 1.00" 20
sleep 3
# One tap, in the margin: the lines of the first page are links.
taps $((width * 5 / 100)) $cy 1
desc="un toque oculta las barras (pantalla completa)"; check wait_for "Barras: ocultas" 15
sleep 2
shot barras-ocultas
taps $((width * 5 / 100)) $cy 1
desc="otro toque las vuelve a enseñar"; check wait_for "Barras: se ven" 15
sleep 2
shot barras-otra-vez

shot barra-de-abajo

# The emulator is in English and the app follows it; Spanish from here on.
desc="la app sale en el idioma del móvil"; check wait_for "Idioma: en" 5
press aspecto 3
press idioma 3
shot idiomas
press idioma-es 3
desc="y se cambia en Aspecto"; check wait_for "Idioma: es" 10
shot en-espanol

# A link of the PDF (the lines of the first page): to its page, and back.
# (Twice and not too fast: with the emulator busy, a quick one stays halfway.)
for _ in 1 2; do adb shell input swipe $cx $((height * 3 / 10)) $cx $((height * 8 / 10)) 500; sleep 2; done
sleep 1
taps $cx $((height * 60 / 100)) 1
# (Between two lines, the touch hides the bars: shown again, and a little lower.)
if ! wait_for "Aviso: Página" 8; then
  taps $((width * 5 / 100)) $cy 1; sleep 3
  taps $cx $((height * 61 / 100)) 1
fi
desc="tocar un enlace lleva a su página"; check wait_for "Aviso: Página" 15
sleep 2
shot enlace
press deshacer-aviso 3
desc="y «Volver» devuelve a donde se estaba"; check wait_for "Vuelta a la página 1" 10
press aspecto 3
adb shell input keyevent 4
desc="atrás cierra el panel de aspecto"; check wait_for "Atrás cierra: tones" 10
sleep 1

press buscar 4  # until the keyboard is up
write() {  # one letter at a time: all at once, the app's text box loses some
  local i
  for ((i = 0; i < ${#1}; i++)); do adb shell input text "${1:i:1}"; sleep 0.3; done
}
write articulo
adb shell input keyevent 66
desc="Buscar encuentra «Artículo» escribiendo «articulo»"; check wait_for "Buscar «articulo»: [1-9][0-9]* resultados" 60
desc="y va al primer resultado"; check wait_for "Resultado 1 de" 20
sleep 4
shot buscar
press siguiente
desc="la flecha va al siguiente resultado"; check wait_for "Resultado 2 de" 15
press listaResultados 3
shot lista-de-resultados
press resultado
desc="tocar un resultado de la lista lleva a él"; check wait_for "Resultado 3 de" 15
sleep 3
shot resultado-elegido
searches=$(times "Buscar «")
more_searches() { for i in $(seq 1 30); do [ "$(times "Buscar «")" -gt "$searches" ] && return 0; sleep 1; done; return 1; }
press palabra-completa 1
desc="«Palabra completa» busca otra vez"; check more_searches
sleep 3
shot palabra-completa
press palabra-completa 2
press volver
desc="la flecha de volver cierra la búsqueda"; check wait_for "Búsqueda cerrada" 15
# Android's Back: the first one puts the keyboard away, the next closes the
# search, and the app stays open.
press buscar 4
adb shell input keyevent 4; sleep 2
adb shell input keyevent 4; sleep 2
closed_twice() { log; [ "$(grep -c "Búsqueda cerrada" /tmp/registro.txt)" -ge 2 ]; }
desc="el botón de volver de Android cierra la búsqueda"; check closed_twice
# Open and in front: Qt sends the app to the background (moveTaskToBack) when
# nobody takes the Back key, and then it is still running but not seen.
still_open() {
  sleep 2
  adb shell dumpsys activity activities | grep -E "topResumedActivity|mResumedActivity" | grep -q "$package"
}
desc="y la app sigue abierta"; check still_open
closed_twice || press volver  # so a failure here does not spoil the rest

press indice 3
shot indice
desc="el índice se abre con sus apartados"; check wait_for "Índice: [1-9]" 10
log; wanted=$(grep -o "Apartado en la página [0-9]*" /tmp/registro.txt | tail -1 | awk '{print $5}')
press apartado
desc="tocar un apartado lleva a su página ($wanted)"; check wait_for "Ir a la página $wanted\b" 15
sleep 3
shot apartado-elegido

# Página: every page small; touching one goes to it.
press pagina 5
desc="«Página» enseña las páginas en pequeño"; check wait_for "Miniaturas: página" 10
sleep 4
shot miniaturas
log; centre=$(grep -o "Miniatura en el centro: [0-9]*" /tmp/registro.txt | tail -1 | awk '{print $5}')
press miniatura 4
desc="tocar una lleva a ella ($centre)"; check wait_for "Ir a la página $centre\b" 15
sleep 2
press pagina 4
press ir-numero 4
write 20
sleep 1
shot ir-a-pagina
adb shell input keyevent 66
desc="Página: escribir 20 lleva a la página 20"; check wait_for "Ir a la página 20" 15
sleep 3

# Going to an article, a bookmark there, and back to page 20.
press pagina 4
press ir-numero 4
write "art.14"
adb shell input keyevent 66
desc="«art.14» lleva al artículo 14"; check wait_for "Ir a «article 14»: página" 20
sleep 3
shot articulo-14

# On the oldest Android (PAPIRO_CORTA) it is enough to see that the app opens,
# reads, searches and comes back from the background: the rest is the same code.
if [ -n "${PAPIRO_CORTA:-}" ]; then
  # And with the keyboard of the screen there, which the emulator keeps away.
  adb shell settings put secure show_ime_with_hard_keyboard 1
  closed=$(times "Búsqueda cerrada")
  press buscar 5; shot teclado
  adb shell input keyevent 4; sleep 3
  shot sin-teclado
  adb shell input keyevent 4
  closed_again() { for _ in $(seq 1 10); do [ "$(times "Búsqueda cerrada")" -gt "$closed" ] && return 0; sleep 1; done; return 1; }
  desc="un Atrás quita el teclado y el siguiente cierra la búsqueda"; check closed_again
  adb shell settings put secure show_ime_with_hard_keyboard 0
  press anotar 3; shot anotar
  adb shell input keyevent 4; sleep 2
  for _ in 1 2 3; do
    adb shell input keyevent KEYCODE_HOME; sleep 2
    adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1 > /dev/null 2>&1; sleep 4
  done
  panels=$(times "Sitio tab-indice")
  press indice 3
  # (The list itself is only written down the first time.)
  opened_again() { for _ in $(seq 1 10); do [ "$(times "Sitio tab-indice")" -gt "$panels" ] && return 0; sleep 1; done; return 1; }
  desc="al volver a la app, contesta"; check opened_again
  shot vuelta
  desc="y sigue abierta"; check still_open
  trap - EXIT; said
  echo "$fails comprobaciones fallan"
  exit $((fails > 0))
fi

press indice 3
press tab-marcadores 2
press poner-marcador 3
desc="se pone un marcador"; check wait_for "Marcador en la página" 10
shot marcadores
adb shell input keyevent 4
desc="atrás cierra el índice"; check wait_for "Atrás cierra: outlinePanel" 10
press pagina 4
press ir-numero 4
write 20
adb shell input keyevent 66
sleep 3

press aspecto 3
press papel-sepia
desc="Aspecto: papel sepia"; check wait_for "Aspecto: sepia" 10
sleep 5
shot sepia
press papel-noche
desc="Aspecto: papel de noche"; check wait_for "Aspecto: noche" 10
sleep 5
shot noche
hidden() { log; grep -c "Barras: ocultas" /tmp/registro.txt; }
hidden_before=$(hidden)
same_bars() { [ "$(hidden)" = "$hidden_before" ]; }
taps $cx $((height / 4)) 1
sleep 4
shot noche-leyendo
desc="tocar fuera del panel lo cierra sin ocultar las barras"; check same_bars
press aspecto 3
press papel-claro 3
taps $cx $((height / 4)) 1
sleep 2

# ---- Anotar (M.3): draw with a finger, select a word, mark it, remove it. ----
hold() {  # hold X Y: a long press
  python3 "$here/toques.py" toque /tmp/toques "$1" "$2" "$max_x" "$max_y" "$width" "$height"
  adb push /tmp/toques/abajo /tmp/toques/arriba /data/local/tmp/ > /dev/null
  adb shell "cat /data/local/tmp/abajo > $device; sleep 1.6; cat /data/local/tmp/arriba > $device"
}
line() {  # line X0 Y0 X1 Y1: one finger draws from one place to the other
  local cmd="" f
  rm -rf /tmp/trazo
  python3 "$here/toques.py" trazo /tmp/trazo "$@" "$max_x" "$max_y" "$width" "$height"
  adb shell "rm -rf /data/local/tmp/trazo"; adb push /tmp/trazo /data/local/tmp/ > /dev/null
  for f in /tmp/trazo/trazo-*; do
    cmd+="cat /data/local/tmp/trazo/$(basename "$f") > $device; sleep 0.03;"
  done
  adb shell "$cmd"
}
# The handle on the right edge: it shows while the pages move, and dragging
# it jumps through the document.
adb shell input swipe $cx $((height * 6 / 10)) $cx $((height / 2)) 300
sleep 3
asa=$(place asa)
echo "Asa del borde: ${asa:-no está}"
if [ -n "$asa" ]; then
  # One command: a short scroll (the handle shows) and at once the finger on
  # the handle, dragged down. Apart, adb is slower than the handle stays.
  read -r ax ay <<< "$asa"
  rm -rf /tmp/mover /tmp/trazo
  python3 "$here/toques.py" trazo /tmp/mover $cx $((height * 6 / 10)) $cx $((height / 2)) \
    "$max_x" "$max_y" "$width" "$height"
  python3 "$here/toques.py" trazo /tmp/trazo $((width - 20)) "$ay" $((width - 20)) $((height * 85 / 100)) \
    "$max_x" "$max_y" "$width" "$height"
  adb shell "rm -rf /data/local/tmp/mover /data/local/tmp/trazo"
  adb push /tmp/mover /tmp/trazo /data/local/tmp/ > /dev/null
  cmd=""
  for f in /tmp/mover/trazo-*; do cmd+="cat /data/local/tmp/mover/$(basename "$f") > $device; sleep 0.02;"; done
  cmd+="sleep 0.3;"
  for f in /tmp/trazo/trazo-*; do cmd+="cat /data/local/tmp/trazo/$(basename "$f") > $device; sleep 0.03;"; done
  adb shell "$cmd"
fi
desc="arrastrar el asa del borde salta por el documento"; check wait_for "Asa del borde: suelta en la página" 15
log; grep -o "Asa del borde: suelta en la página [0-9]*" /tmp/registro.txt | tail -1
sleep 3
shot asa-del-borde

press anotar 4
desc="«Anotar» pone el dedo a dibujar"; check wait_for "Anotar: dibujar" 10
shot anotar
line $((width / 6)) $((height * 45 / 100)) $((width * 5 / 6)) $((height * 50 / 100))
desc="un dedo dibuja en la página"; check wait_for "Dibujo en la página" 20
sleep 4
shot dibujo
undone=$(times "python.*: Deshacer")
press deshacer 3
more_undone() { [ "$(times "python.*: Deshacer")" -gt "$undone" ]; }
desc="«Deshacer» quita el dibujo"; check more_undone
press rehacer 3
desc="«Rehacer» lo vuelve a poner"; check wait_for "python.*: Rehacer" 10
sleep 3
shot rehacer
press listo 5  # back to reading; the app says again where a word is
desc="«Listo» vuelve a leer"; check wait_for "Anotar: listo" 10
word=$(place palabra)
echo "Palabra en $word"
# shellcheck disable=SC2086
hold $word
desc="una pulsación larga selecciona la palabra"; check wait_for "Seleccionado:" 15
sleep 4
shot seleccionar
undone=$(times "python.*: Deshacer")
press color-0 1
desc="un color la resalta"; check wait_for "Resaltado en la página" 15
shot resaltado  # with the notice and its Deshacer, which lasts a few seconds
press deshacer-aviso 3
desc="«Deshacer» del aviso lo quita"; check more_undone
# shellcheck disable=SC2086
hold $word
sleep 3
press subrayar 3
desc="«Subrayar» subraya"; check wait_for "Subrayado en la página" 15
sleep 3
# shellcheck disable=SC2086
taps $word 1
desc="tocar lo subrayado ofrece borrarlo"; check wait_for "Elegido: " 15
sleep 3
shot tocar-subrayado
press cambiar-1 3
desc="otro color para lo marcado"; check wait_for "Color cambiado en la página" 15
shot color-cambiado
press borrar 3  # it is still in the hand after changing its colour
desc="«Borrar» lo quita"; check wait_for "Borrado en la página" 15
sleep 3
shot borrado
# Modo repaso: what is highlighted, covered; a touch uncovers it.
# shellcheck disable=SC2086
hold $word
sleep 3
press color-1 3
press indice 3
press tab-anotaciones 2
shot anotado
press repasar 3
desc="«Repasar» tapa lo resaltado"; check wait_for "Modo repaso: sí" 10
shot repaso
# shellcheck disable=SC2086
taps $word 1
desc="un toque lo destapa"; check wait_for "Repaso: destapado" 15
shot repaso-destapado
press fin-repaso 3
desc="«Listo» sale del repaso"; check wait_for "Modo repaso: no" 10
# shellcheck disable=SC2086
taps $word 1
sleep 3
press borrar 3
# Notes: one from the menu of a word, written with the keyboard, then opened,
# changed and removed.
# shellcheck disable=SC2086
hold $word
sleep 3
press nota 3
desc="«Nota» abre la nota para escribirla"; check wait_for "Nota nueva en la página" 10
adb shell input text "Repasar%sesto"
sleep 2
shot nota-escribir
press guardarNota 3
desc="«Guardar» pone la nota"; check wait_for "Nota en la página" 10
sleep 3
shot nota-puesta
note=$(place nota)
echo "Nota en $note"
# shellcheck disable=SC2086
taps $note 1
desc="tocar la nota la abre"; check wait_for "Nota abierta:" 15
sleep 2
adb shell input text "%sya"
press guardarNota 3
desc="y se puede cambiar"; check wait_for "Nota cambiada en la página" 10
sleep 2
# shellcheck disable=SC2086
taps $note 1
sleep 3
shot nota-abierta
press borrarNota 3
desc="«Borrar» quita la nota"; check wait_for "Borrado en la página .*: nota" 10
sleep 3
shot nota-borrada

# Opening a PDF from other apps: "Abrir con" (VIEW) and "Compartir" (SEND),
# with an address of Android's media store, as a file manager sends it.
adb push "$here/../pruebas/contrato.pdf" /sdcard/Download/contrato.pdf > /dev/null
adb shell content call --uri content://media --method scan_volume --arg external_primary > /dev/null 2>&1
sleep 3
id=$(adb shell content query --uri content://media/external/file --projection _id \
       --where "_display_name=\'contrato.pdf\'" | sed -n 's/.*_id=\([0-9]*\).*/\1/p' | head -1)
# The shell cannot lend a content:// address to the app ("has no access",
# "Permission Denial"; a file manager can), and a file the shell puts in the
# app's folder on the card is not the app's (EACCES). So the PDF goes, as the
# app itself (run-as), into its own folder and is sent as a file:// address:
# the receiving code is the same.
adb push "$here/../pruebas/contrato.pdf" /data/local/tmp/contrato.pdf > /dev/null
adb shell chmod 644 /data/local/tmp/contrato.pdf
own=/data/user/0/$package/files/entrada
adb shell run-as "$package" mkdir -p files/entrada
adb shell run-as "$package" cp /data/local/tmp/contrato.pdf files/entrada/contrato.pdf
adb shell run-as "$package" ls -l files/entrada
uri="file://$own/contrato.pdf"
echo "El PDF de prueba es $uri (en el almacén de medios, $id)"
opened() { log; [ "$(grep -c "Abierto: contrato.pdf" /tmp/registro.txt)" -ge "$1" ]; }
adb shell am start -a android.intent.action.VIEW -d "$uri" -t application/pdf \
  --grant-read-uri-permission -p "$package" > /dev/null
desc="«Abrir con» desde otra app abre el PDF"; check wait_for "Abierto: contrato.pdf" 20
sleep 4
shot abierto-con
opened_twice_soon() { for i in $(seq 1 20); do opened 2 && return 0; sleep 1; done; return 1; }
one_app() { [ "$(adb shell pidof "$package" | wc -w)" = 1 ]; }
desc="en la misma app, sin abrir otra"; check one_app
adb shell am start -a android.intent.action.SEND -t application/pdf --eu android.intent.extra.STREAM "$uri" \
  --grant-read-uri-permission -p "$package" > /dev/null
desc="«Compartir» con Papiro también lo abre"; check opened_twice_soon
sleep 3

# "Abrir": Android's own file chooser; the PDF is found by its name on the
# screen (uiautomator) and touched.
press abrir 4
desc="la carpeta enseña «Tus documentos»"; check wait_for "Tus documentos: [1-9]" 10
shot tus-documentos
press abrir-otro 5
shot elegir-archivo
find_text() {  # find_text TEXT: centre of what shows TEXT on the screen, or nothing
  adb shell uiautomator dump /sdcard/pantalla.xml > /dev/null 2>&1
  adb shell cat /sdcard/pantalla.xml | tr '>' '\n' | grep -F "text=\"$1\"" | head -1 \
    | sed -n 's/.*bounds="\[\([0-9]*\),\([0-9]*\)\]\[\([0-9]*\),\([0-9]*\)\]".*/\1 \2 \3 \4/p' \
    | awk '{print int(($1 + $3) / 2), int(($2 + $4) / 2)}'
}
described() {  # described TEXT: the same, by what it is called for those who do not see it
  adb shell cat /sdcard/pantalla.xml | tr '>' '\n' | grep -F "content-desc=\"$1\"" | head -1 \
    | sed -n 's/.*bounds="\[\([0-9]*\),\([0-9]*\)\]\[\([0-9]*\),\([0-9]*\)\]".*/\1 \2 \3 \4/p' \
    | awk '{print int(($1 + $3) / 2), int(($2 + $4) / 2)}'
}
choose_file() {  # choose_file NAME: in Android's chooser; not among the recent ones, from its menu to Downloads
  local where menu
  where=$(find_text "$1")
  if [ -z "$where" ]; then
    menu=$(described "Show roots"); [ -n "$menu" ] && adb shell input tap $menu && sleep 3
    menu=$(find_text Downloads); [ -n "$menu" ] && adb shell input tap $menu && sleep 3
    where=$(find_text "$1")
  fi
  echo "$1 en el selector: ${where:-no está}"
  [ -n "$where" ] && adb shell input tap $where
}
choose_file contrato.pdf
desc="«Abrir» con el selector de Android abre el PDF elegido"; check wait_for "Abrir: contrato.pdf" 20
sleep 4
shot abierto-desde-la-app

# Firmar con certificado: the test one, in a file closed the old way (it needs
# the «legacy» part of OpenSSL), and its signature checked.
adb push "$here/../pruebas/certificado-antiguo.p12" /sdcard/Download/certificado.p12 > /dev/null
adb shell content call --uri content://media --method scan_volume --arg external_primary > /dev/null 2>&1
press documento 3
press menu-certificado 4
shot certificado
press certificado-archivo 5
choose_file certificado.p12
desc="se elige el certificado"; check wait_for "Certificado: archivo elegido" 20
sleep 3
press certificado-contrasena 3
write prueba
shot certificado-contrasena
adb shell input keyevent 66
desc="se abre con su contraseña"; check wait_for "Certificado: abierto" 60
desc="y se coloca en la página"; check wait_for "Certificado: colocar" 15
sleep 3; shot certificado-colocar
press firma-poner 2
desc="se firma dentro de Android"; check wait_for "Firmado con certificado en" 60
desc="y la copia firmada se abre"; check wait_for "Abierto: contrato-firmado" 30
sleep 4; shot certificado-firmado
press documento 3
press menu-firmas 4
desc="la firma se comprueba"; check wait_for "Firmas comprobadas: 1" 60
sleep 2; shot certificado-comprobar
adb shell input keyevent KEYCODE_BACK; sleep 2

# A PDF with a password: it is asked for.
adb push "$here/../pruebas/secreto.pdf" /data/local/tmp/secreto.pdf > /dev/null
adb shell chmod 644 /data/local/tmp/secreto.pdf
adb shell run-as "$package" cp /data/local/tmp/secreto.pdf files/entrada/secreto.pdf
adb shell am start -a android.intent.action.VIEW -d "file://$own/secreto.pdf" -t application/pdf \
  --grant-read-uri-permission -p "$package" > /dev/null
desc="un PDF con contraseña la pide"; check wait_for "Pide contraseña: secreto" 20
sleep 4
write papiro
shot contrasena
press abrir-contrasena 4
desc="y con ella se abre"; check wait_for "Abierto: secreto.pdf" 20
sleep 3
shot con-contrasena
# A Word from another app, made a PDF by itself.
adb push "$here/../papiro/tests/ejemplos/office/apuntes.doc" /data/local/tmp/apuntes.doc > /dev/null
adb shell chmod 644 /data/local/tmp/apuntes.doc
adb shell run-as "$package" cp /data/local/tmp/apuntes.doc files/entrada/apuntes.doc
adb shell am start -a android.intent.action.VIEW -d "file://$own/apuntes.doc" -t application/msword \
  --grant-read-uri-permission -p "$package" > /dev/null
desc="un Word se pasa a PDF"; check wait_for "Pasado a PDF: apuntes.doc" 60
desc="y se abre"; check wait_for "Abierto: apuntes.pdf" 20
sleep 3; shot word

# A form: a text, a box to tick, and the signature drawn and put on it.
adb push "$here/../papiro/tests/ejemplos/formulario.pdf" /data/local/tmp/formulario.pdf > /dev/null
adb shell chmod 644 /data/local/tmp/formulario.pdf
adb shell run-as "$package" cp /data/local/tmp/formulario.pdf files/entrada/formulario.pdf
adb shell am start -a android.intent.action.VIEW -d "file://$own/formulario.pdf" -t application/pdf \
  --grant-read-uri-permission -p "$package" > /dev/null
desc="un formulario se abre"; check wait_for "Abierto: formulario.pdf" 20
sleep 5
press campo-0-0 4
desc="tocar un hueco abre dónde escribir"; check wait_for "Campo: Nombre y apellidos" 15
write Ane
shot campo
press campo-listo 3
desc="lo escrito queda en el hueco"; check wait_for "Campo rellenado en la página 1: Nombre" 15
press campo-0-4 3
desc="un toque marca la casilla"; check wait_for "Campo rellenado en la página 1: Acepto" 15
shot formulario
press documento 3
press menu-rellenar 4
press dato-id 3
write 12345678Z
shot mis-datos
press cerrar-datos 4
desc="«Rellenar con mis datos» rellena lo que pide el formulario"; check wait_for "Rellenado con mis datos: 1 huecos" 15
shot relleno-con-mis-datos
press documento 3
press menu-formulario 4
desc="los datos del formulario salen a un Excel"; shot datos-formulario
press datos-compartir 5
check wait_for "Compartir: formulario.xlsx" 15
shot compartir-datos
adb shell input keyevent KEYCODE_BACK; sleep 2
press documento 3
press menu-adjuntos 5
desc="los archivos adjuntos"; check wait_for "Sitio adjunto-poner" 15
shot adjuntos
adb shell input keyevent KEYCODE_BACK; sleep 2
press documento 3
press menu-comparar 5
desc="«Comparar con otro»"; check wait_for "Sitio comparar-elegir" 15
shot comparar
adb shell input keyevent KEYCODE_BACK; sleep 2
# Varios a la vez: the first two of the app, in one, numbered.
press abrir 4
press varios 4
press varios-archivo-0 1
press varios-archivo-1 1
shot varios
press varios-seguir 3
press varios-unir 1
press varios-numerar 1
shot varios-que
press varios-seguir 3
desc="varios archivos, en uno"; check wait_for "Varios: hechos 1 archivos" 60
shot varios-hecho
press varios-dejar 3
desc="y queda en la app"; check wait_for "Varios: 1 en Tus documentos" 15
# Traducir, for real: the language comes from Papiro's page (80 MB, once).
press documento 3
press menu-traducir 5
desc="en español y de un texto en español, «Traducir» lo dice"; check wait_for "Traducir: igual" 20
press traducir-a 2
press idioma-en 3
desc="al inglés: dice qué hay que descargar"; check wait_for "Traducir: falta" 20
shot traducir
press traducir-descargar 5
downloaded() {
  wait_for "Idioma descargado" 90 && return 0
  renew_net; press traducir-descargar 3
  wait_for "Idioma descargado" 90
}
desc="el idioma se descarga"; check downloaded
desc="y se traduce en el móvil"; check wait_for "Traducido: " 90
sleep 2; shot traducido
adb shell input keyevent KEYCODE_BACK; sleep 2
press documento 3
press menu-imprimir 5
desc="«Imprimir» se abre"; check wait_for "Sitio imprimir-ya" 15
shot imprimir
press imprimir-folleto 2
press imprimir-ya 4
desc="el folleto llega a Android"; check wait_for "Papiro: imprimir" 40
desc="y su pantalla de impresión lo lee"; check wait_for "Papiro: impreso entregado" 40
sleep 4; shot impreso
adb shell input keyevent KEYCODE_BACK; sleep 3
press documento 3
press menu-medir 5
line $((width / 4)) $((height * 45 / 100)) $((width * 3 / 4)) $((height * 45 / 100))
desc="medir pregunta la escala"; check wait_for "Sitio escala-ya" 15
shot escala
press escala-ya 4
desc="y pone la medida"; check wait_for "Medida en la página" 15
sleep 1; shot medida
press medir-lista 4
desc="la lista de medidas"; check wait_for "Sitio medidas-copiar" 15
shot medidas
adb shell input keyevent KEYCODE_BACK; sleep 2
press medir-listo 3
press documento 3
press menu-convertir 5
desc="se convierte a Word dentro del móvil"; press convertir-ya 2; check wait_for "Convertido a word: 1 archivos" 60
sleep 2; shot convertido
press convertir-compartir 5
desc="y se comparte"; check wait_for "Compartir: .*docx" 15
adb shell input keyevent KEYCODE_BACK; sleep 2
press documento 3
press menu-crear 5
desc="«Crear formulario»: hay de dónde elegir"; press campo-tipo 3; check wait_for "Sitio tipo-check" 15
shot crear-tipos
press tipo-check 3
desc="un toque pone una casilla"; adb shell input tap $((width / 2)) $((height * 3 / 4)); check wait_for "Campo puesto en la página" 15
sleep 2; shot crear-casilla
desc="y tiene cómo cambiarla"; press campo-cambiar 4; check wait_for "Sitio campo-hecho" 15
shot crear-como-es
press campo-hecho 3
press campo-quitar 3
press campo-fin 3
press documento 3
press menu-firmar 4
desc="«Firmar» pide dibujar la firma la primera vez"; check wait_for "Sitio papel-firma" 15
read -r px py <<< "$(place papel-firma)"
line $((px - width / 5)) $((py + 60)) $((px + width / 5)) $((py - 80))
line $((px - width / 6)) $((py - 60)) $((px + width / 6)) $((py + 90))
shot dibujar-firma
press guardar-firma 4
desc="y se guarda en la app"; check wait_for "Firma guardada en la app" 15
line $cx $cy $((cx + 60)) $((cy + 200))
shot colocar-firma
press firma-poner 4
desc="«Poner aquí» firma la página"; check wait_for "Firmado en la página 1" 15
shot firmado
press documento 3
press menu-sellos 4
shot sellos
press sello-check 4
adb shell input tap $((width * 30 / 100)) $((height * 55 / 100))
sleep 3
shot colocar-visto
press firma-poner 4
desc="un ✓ se pone donde se toca"; check wait_for "Puesto check en la página 1" 15
press firma-cancelar 3
press documento 3
press menu-sellos 4
press sello-today 4
press firma-poner 4
desc="y la fecha de hoy"; check wait_for "Puesto today en la página 1" 15
shot sellos-puestos
adb shell am start -a android.intent.action.VIEW -d "$uri" -t application/pdf \
  --grant-read-uri-permission -p "$package" > /dev/null
sleep 6

# ---- Not losing anything (M.4): Android closes the app by force in the
# middle of the work; when it opens again, everything is there. ----
draw_line() {
  press anotar 4
  line $((width / 5)) $((height * 40 / 100)) $((width * 4 / 5)) $((height * 45 / 100))
  sleep 4
  press listo 3
}
drawn=$(times "Dibujo en la página")
draw_line
more_drawn() { [ "$(times "Dibujo en la página")" -gt "$drawn" ]; }
desc="se dibuja en el PDF abierto"; check more_drawn
adb shell am force-stop "$package"
sleep 2
adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1 > /dev/null
desc="cerrada a la fuerza, al volver recupera lo dibujado"; check wait_for "Recuperados 1 cambios" 40
sleep 5
shot recuperado
press guardar 4
desc="«Guardar» lo guarda en el PDF"; check wait_for "Guardado contrato" 20
sleep 2
shot guardado
draw_line
sleep 2
adb shell input keyevent 4
sleep 3
desc="atrás con cambios pregunta si guardar"; check wait_for "Sitio pregunta-guardar" 10
shot pregunta-guardar
saves=$(times "Guardado contrato")
press pregunta-guardar 4
more_saved() { [ "$(times "Guardado contrato")" -gt "$saves" ]; }
desc="«Guardar» de la pregunta guarda"; check more_saved
recovered=$(times "Recuperados")
gone() { ! still_open; }
desc="y sale de la app"; check gone
adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1 > /dev/null
sleep 8
once() { [ "$(times "Recuperados")" = "$recovered" ]; }
desc="y al volver no hay nada que recuperar: está en el PDF"; check once
shot vuelta

# The document's menu (touching its name): go back to an earlier version,
# bring back what that set aside, and save a copy where one chooses.
draw_line
press documento 3
shot menu-documento
press menu-versiones 3
shot versiones
press version-0 2
press volver-version 4
desc="«Versiones anteriores» vuelve a la de antes"; check wait_for "Vuelta a la versión 1 de contrato.pdf" 20
sleep 4
shot version-vuelta
press documento 3
menu_end; press menu-apartados 3
shot apartados
press apartado-0 3
desc="y lo que no estaba guardado se puede recuperar"; check wait_for "Recuperados 1 cambios apartados" 15
sleep 2
press documento 3
press menu-copia 5
shot guardar-copia
save=$(find_text SAVE); [ -z "$save" ] && save=$(find_text Save)
echo "Botón de guardar del selector: ${save:-no está}"
[ -n "$save" ] && adb shell input tap $save
desc="«Guardar una copia» la guarda donde se elige"; check wait_for "Copia guardada" 20
sleep 3
shot copia-guardada
# "Compartir": Android's list of apps; Papiro itself is one of them, so
# sharing with it shows that the other app can read the copy.
press documento 3
press menu-compartir 5
desc="«Compartir» abre la lista de apps de Android"; check wait_for "Papiro: compartir content://" 10
shot compartir
received=$(times "Recibido de otra app")
to=$(find_text "Papiro PDF")
echo "Papiro en la lista: ${to:-no está}"
[ -n "$to" ] && adb shell input tap $to
more_received() { for i in $(seq 1 20); do [ "$(times "Recibido de otra app")" -gt "$received" ] && return 0; sleep 1; done; return 1; }
desc="y la app elegida recibe el PDF con lo de ahora"; check more_received
sleep 4
shot compartido

# "Guardar solo mientras trabajo": turned on, a new change is saved by
# itself after 30 s with no changes. (The PDF open now is the one shared
# with Papiro, with nothing pending.) The menu closes touching outside it.
press documento 3
menu_end; press menu-guardar-solo 4
desc="«Guardar solo» se enciende en el menú del documento"; check wait_for "Guardar solo: sí" 10
shot guardar-solo
taps $cx $((height * 6 / 100)) 1; sleep 2  # (the menu reaches almost to the top bar)
saves=$(times "Guardado contrato")
draw_line
saved_soon() { for i in $(seq 1 45); do more_saved && return 0; sleep 1; done; return 1; }
desc="y un cambio nuevo se guarda solo al rato"; check saved_soon
shot guardado-solo
press documento 3
menu_end; press menu-guardar-solo 3
desc="y se apaga"; check wait_for "Guardar solo: no" 10
adb shell input keyevent 4; sleep 2
desc="atrás cierra el menú del documento"; check wait_for "Menú del documento cerrado" 5
desc="y la app sigue abierta"; check still_open

# How long it takes: a start with everything already unpacked (what one meets
# every day), three times, and a PDF of 520 pages opened from another app.
for n in 1 2 3; do
  adb shell am force-stop "$package"; sleep 2
  starts=$(times "Arranque:")
  adb shell am start -W -n "$(adb shell cmd package resolve-activity --brief "$package" | tail -1 | tr -d '\r')" | grep -E "TotalTime"
  for i in $(seq 1 40); do [ "$(times "Arranque:")" -gt "$starts" ] && break; sleep 0.5; done
done
sleep 3
adb push "$here/../papiro/tests/ejemplos/largo.pdf" /data/local/tmp/largo.pdf > /dev/null
adb shell chmod 644 /data/local/tmp/largo.pdf
adb shell run-as "$package" cp /data/local/tmp/largo.pdf files/entrada/largo.pdf
adb shell am start -a android.intent.action.VIEW -d "file://$own/largo.pdf" -t application/pdf \
  --grant-read-uri-permission -p "$package" > /dev/null
desc="un PDF de 520 páginas se abre"; check wait_for "Abierto: largo.pdf" 30
sleep 4
shot largo

# Editar texto: a touch on a paragraph, some letters, and it is on the page.
press documento 3
press menu-editar 4
desc="«Editar texto» encuentra los párrafos"; check wait_for "Sitio parrafo" 15
shot editar-marcos
press parrafo 3
desc="un toque abre el párrafo"; check wait_for "Editar párrafo de la página" 10
write abc
sleep 1
shot editar-escribir
press lineas 2
shot editar-lineas
press texto-listo 4
desc="y lo escrito queda en la página"; check wait_for "Texto cambiado en la página" 20
shot editar-cambiado
press editar-listo 3
desc="«Listo» termina de editar"; check wait_for "Editar texto: listo" 5
# Buscar y reemplazar: one place of the long PDF, with its unsaved changes.
press documento 3
press menu-reemplazar 4
write articulo
adb shell input keyevent 66
sleep 8
press texto-nuevo 2
write punto
sleep 1
shot reemplazar
press cambiar-este 6
desc="«Este» cambia un sitio"; check wait_for "Reemplazado en 1 sitios" 30
shot reemplazado
adb shell input keyevent 4; sleep 2
# Anotar: a box, drawn with the finger, and what can be done with it.
press anotar 3
press herramienta 3
shot herramientas
press herramienta-box 3
line $((width / 4)) $((height * 40 / 100)) $((width * 3 / 4)) $((height * 50 / 100))
desc="una forma se dibuja con el dedo"; check wait_for "Forma en la página" 15
press listo 3
taps $((width / 4)) $((height * 44 / 100)) 1; sleep 3  # its left side (what `line` draws goes up and down a little)
desc="un toque la coge"; check wait_for "Elegido: Recuadro" 10
shot forma-cogida
press comentar 4
write ojo
sleep 1
shot comentar
press comentario-guardar 3
desc="y se comenta"; check wait_for "Comentario en la página" 10
# Páginas: two of them turned, and back.
press pagina 4
press paginas-elegir 3
press miniatura 2
shot paginas
press pagina-girar 5
desc="las páginas elegidas se giran"; check wait_for "Páginas: giradas" 20
press deshacer-aviso 4
desc="y «Deshacer» las devuelve"; check wait_for "Páginas ahora: 520" 10
adb shell input keyevent KEYCODE_BACK; sleep 2  # nothing chosen
adb shell input keyevent KEYCODE_BACK; sleep 2  # and out of the panel
desc="atrás sale de Páginas y la app sigue abierta"; check still_open
if ! still_open; then  # what Android says of it, and the app in front for what follows
  adb logcat -d -v time -t 3000 | grep -vE "extracting|Sitio" | grep -iE "python|ActivityTaskManager|WindowManager|papiro|moveTask|KeyEvent|BackNav|ANR" | cut -c1-300 | tail -60
  adb shell monkey -p "$package" -c android.intent.category.LAUNCHER 1 > /dev/null 2>&1; sleep 4
fi
# Leer: aloud, with Android's own voices (the image of the emulator brings
# Google's), and only the text.
press aspecto 4
shot lectura
press leer-voz 12
desc="las voces de Android contestan"; check wait_for "Voces: [0-9]" 30
if log && grep -q "Aviso: Este móvil no tiene voces" /tmp/registro.txt; then
  echo "(Este emulador no trae voces: solo se comprueba que la app lo dice.)"
else
  desc="y leen en voz alta"; check wait_for "Voz: página" 20
  sleep 4; shot voz
  press voz-despues 4
  press voz-pausa 3
  desc="se para"; check wait_for "Voz: pausa" 5
  press voz-fin 3
fi
press aspecto 4
press solo-texto 5
desc="solo el texto"; check wait_for "Solo el texto: página" 15
shot solo-texto
press letra-mas 3
press texto-fin 3
desc="y se vuelve a las páginas"; check wait_for "Solo el texto: no" 5
# Reconocer texto: a scanned page, read inside the phone.
adb push "$here/../papiro/tests/ejemplos/escaneado.pdf" /data/local/tmp/escaneado.pdf > /dev/null
adb shell chmod 644 /data/local/tmp/escaneado.pdf
adb shell run-as "$package" cp /data/local/tmp/escaneado.pdf files/entrada/escaneado.pdf
adb shell am start -a android.intent.action.VIEW -d "file://$own/escaneado.pdf" -t application/pdf \
  --grant-read-uri-permission -p "$package" > /dev/null
desc="un PDF escaneado ofrece reconocer su texto"; check wait_for "Aviso: Estas páginas son imágenes" 40
press deshacer-aviso 5
shot reconocer
press reconocer-si 2
shot reconociendo
desc="se reconoce dentro del móvil"; check wait_for "Aviso: Texto reconocido" 240
shot reconocido
# Tapar datos: a box with the finger, and out of the page.
press documento 3
adb shell input swipe $((width / 2)) $((height * 3 / 4)) $((width / 2)) $((height / 4)) 400; sleep 2
press menu-tapar 4
adb shell input swipe $((width / 5)) $((height * 2 / 5)) $((width * 3 / 5)) $((height * 9 / 20)) 700; sleep 2
desc="el dedo marca lo que se quiere tapar"; check wait_for "Tapar: 1" 5
shot tapar
press tapar-ya 6
desc="y se tapa"; check wait_for "Aviso: Tapado" 20
shot tapado
press tapar-listo 3
# Preparar para enviar.
press documento 3
adb shell input swipe $((width / 2)) $((height * 3 / 4)) $((width / 2)) $((height / 4)) 400; sleep 2
press menu-enviar 5
shot enviar
press enviar-preparar 4
desc="la copia para enviar"; check wait_for "Copia lista" 60
shot enviar-lista
adb shell input keyevent KEYCODE_BACK; sleep 2
# Escanear: a photo with the phone's camera app (the emulator has a make-believe
# room in front of it), straight into a PDF.
on_screen() {  # on_screen WHAT...: touches the first of those of another app (by its id or description)
  local box what
  adb shell uiautomator dump /sdcard/vista.xml > /dev/null 2>&1; adb shell cat /sdcard/vista.xml > /tmp/vista.xml
  for what in "$@"; do
    box=$(grep -oE "<node [^>]*(resource-id|content-desc|text)=\"[^\"]*$what[^\"]*\"[^>]*>" /tmp/vista.xml | grep -oE 'bounds="[^"]*"' | head -1 | grep -oE '[0-9]+' | tr '\n' ' ')
    [ -z "$box" ] && continue
    # shellcheck disable=SC2086
    set -- $box
    adb shell input tap $((($1 + $3) / 2)) $((($2 + $4) / 2)); return 0
  done
  return 1
}
press abrir 4
press escanear 4
shot escanear
press escanear-camara 8
on_screen "NEXT" "confirm_button" "permission_allow_foreground" "Allow" && sleep 4  # what a camera asks the first time
shot camara
on_screen "shutter_button" "Shutter" "Take photo" || adb shell input keyevent KEYCODE_CAMERA
sleep 6
shot camara-hecha
on_screen "done_button" "Done" "OK"
desc="la foto de la cámara vuelve a Papiro"; check wait_for "Cámara: si, con foto" 20
desc="y sale como hoja"; check wait_for "Hoja vista en" 40
sleep 3; shot escaneada
seen_all() { log; ! grep "Error decoding" /tmp/registro.txt; }
desc="y las fotos se ven"; check seen_all
press escanear-crear 3
press escanear-nombre-si 5
desc="y se crea el PDF"; check wait_for "Abierto: Escaneado" 40
sleep 4; shot escaneado
# A new version: GitHub is asked for real (over a safe connection, with the
# authorities of this phone); until one is published, the answer is "none".
press aspecto 3
press version 2
answered() {
  wait_for "Versión: \(al-dia\|hay\)" 20 && return 0
  local n
  for n in 1 2; do
    renew_net
    press version-mirar 1
    wait_for "Versión: \(al-dia\|hay\)" 20 && return 0
  done
  return 1
}
desc="pregunta a GitHub por una versión nueva"; check answered
shot version
adb shell input keyevent KEYCODE_BACK; sleep 2
# Putting it on, with keys made here: the same one goes over it, another does not.
key() {  # key NAME: a made-up key of its own
  openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=Clave de prueba $1" -keyout "/tmp/$1.key" -out "/tmp/$1.crt" 2> /dev/null
  openssl pkcs12 -export -inkey "/tmp/$1.key" -in "/tmp/$1.crt" -name papiro -passout pass:de-prueba -out "/tmp/$1.p12"
  openssl x509 -in "/tmp/$1.crt" -noout -fingerprint -sha256 | cut -d= -f2 > "/tmp/$1.huella"
}
signed() { PAPIRO_CLAVE="/tmp/$1.p12" PAPIRO_PALABRA=de-prueba bash "$here/firmar_apk.sh" "$apk" "/tmp/$1.apk" "/tmp/${2:-$1}.huella"; }
refused() { ! "$@"; }
key una; key otra
desc="el .apk se firma con una clave"; check signed una
desc="con otra clave que no es la suya, no se firma"; check refused signed una otra
signed otra
signed una
# Handed over by the app itself: Android's installing screen opens.
adb push /tmp/una.apk /data/local/tmp/una.apk > /dev/null
adb shell "run-as $package sh -c 'mkdir -p files/actualizacion && cp /data/local/tmp/una.apk files/actualizacion/Papiro-PDF-9.9.9-x86_64.apk && echo Papiro-PDF-9.9.9-x86_64.apk > files/papiro-instalar.txt'"
desc="la app le pasa la versión nueva a Android"; check wait_for "Papiro: instalar Papiro-PDF-9.9.9" 10
sleep 5; shot instalar
adb shell dumpsys activity activities | grep -m3 -iE "ResumedActivity|packageinstaller"
installer() { adb shell dumpsys activity activities | grep -iE "ResumedActivity" | grep -qiE "packageinstaller|settings"; }
desc="y Android pregunta si se instala"; check installer
adb shell input keyevent KEYCODE_BACK; sleep 1
adb uninstall "$package" > /dev/null
desc="instalada con una clave"; check adb install /tmp/una.apk
desc="la misma clave se pone encima"; check adb install -r /tmp/una.apk
desc="otra clave, no"; check refused adb install -r /tmp/otra.apk

# Reading fast: how long the pages take, and how much memory.
# (Put on anew, the app has nothing of before.) Two documents, for «Buscar en todos».
reads=$(times "Abierto: largo.pdf")
adb push "$here/../papiro/tests/ejemplos/boe.pdf" /data/local/tmp/ley.pdf > /dev/null
adb shell chmod 644 /data/local/tmp/ley.pdf
adb shell run-as "$package" mkdir -p files/entrada
for pdf in ley largo; do
  adb shell run-as "$package" cp "/data/local/tmp/$pdf.pdf" "files/entrada/$pdf.pdf"
  adb shell am start -a android.intent.action.VIEW -d "file://$own/$pdf.pdf" -t application/pdf \
    --grant-read-uri-permission -p "$package" > /dev/null
  sleep 10
done
long_again() { [ "$(times "Abierto: largo.pdf")" -gt "$reads" ]; }
desc="la de 520 páginas, abierta para medir"; check long_again
for i in 1 2 3 4 5 6 7 8; do adb shell input swipe $((width / 2)) $((height * 3 / 4)) $((width / 2)) $((height / 4)) 120; sleep 0.4; done
sleep 2
memory="Memoria leyendo 520 páginas: $(adb shell dumpsys meminfo "$package" | grep -m1 -E "TOTAL( PSS)?:?" | grep -oE '[0-9]+' | head -1) KB"

# The rest of the desktop program: hide what was put, pictures and lines,
# the outline, a stamp with its number, a zone as a picture, and all the documents.
press documento 3
press menu-sellos 4
shot sellos-propios
press sello-recibido 4
press firma-poner 4
desc="«Recibido» se pone con su número"; check wait_for "Puesto recibido en la página" 15
shot recibido
press documento 3
press menu-ocultar 4
desc="«Ocultar anotaciones»"; check wait_for "Anotaciones: ocultas" 10
shot ocultas
press deshacer-aviso 3
desc="y vuelven"; check wait_for "Anotaciones: a la vista" 10
press documento 3
press menu-imagenes 5
shot imagenes-y-lineas
press editar-listo 3
press documento 3
press menu-limpia 5
shot copia-sin-anotaciones
adb shell input keyevent KEYCODE_BACK; sleep 2
press documento 3
press menu-capturar 5
shot capturar
press captura-compartir 6
desc="una zona sale como imagen"; check wait_for "Zona capturada: [1-9]" 20
shot captura-compartida
adb shell input keyevent KEYCODE_BACK; sleep 2
press indice 4
press cambiar-indice 3
shot cambiar-indice
adb shell input keyevent KEYCODE_BACK; sleep 2
press abrir 4
press buscar-todos 3
write articulo
desc="«Buscar en todos» mira todos los documentos"; check wait_for "Buscar en todos «articulo»: [0-9]* en [2-9]" 90
sleep 2
shot buscar-en-todos

echo "=== tiempos ==="
log; grep -A12 "Abierto: escaneado.pdf" /tmp/registro.txt | grep "Dibujada" | tail -n +2 | sed 's/.*Dibujada/Escaneada, dibujada/' | head -4
log; grep -E "Traducido:|Texto reconocido:|Páginas escaneadas|Hoja vista|Escaneado:|Párrafos de la|Cambio de texto|Pasos del arranque|Arranque:|Primera página en|Abierto: largo|Memoria" /tmp/registro.txt
echo "$memory"
for what in "Dibujada la página" "Trozo de la página"; do  # how long the reader waits
  grep "$what" /tmp/registro.txt | sed 's/.* en \([0-9.]*\) s.*/\1/' | sort -n | awk -v what="$what" \
    '{t[NR]=$1} END {if (NR) printf "%s: %d veces, la mitad en menos de %s s, 9 de cada 10 en menos de %s, la que más %s\n", what, NR, t[int((NR+1)/2)], t[int(NR*0.9+0.5)], t[NR]}'
done

trap - EXIT
said
echo "$fails comprobaciones fallan"
[ "$fails" = 0 ]
