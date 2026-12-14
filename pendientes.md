# Pendientes

- Decisiones de Julen 1 a 5 del plan (iPhone, registro en Google, Play, cuándo, repositorio público).
- El primer arranque sigue lento (unos 23 s la primera vez en el emulador, al desempaquetar el paquete de Python). Mirar
  si se puede desempaquetar menos o en segundo plano con una pantalla de bienvenida.
- Seguir adelgazando: las fuentes de reserva de MuPDF (chino, japonés, coreano…) son buena parte de `libmupdf.so` (32 MB). Quitarlas
  cambia lo que se ve en PDF sin fuentes incluidas en esas escrituras: decisión de Julen (igual en el ordenador).
- Quitar los complementos de imágenes de Qt (`imageformats`, `iconengines`): arrastran QtPdf y QtSvg, unos 3 MB. Una
  prueba sin ellos falló, pero seguramente fue el cierre por el orden de carga (ver «Fallos conocidos»): repetirla.
- Firmar el `.apk` con una llave propia (M.1) en lugar de la de depuración: hace falta guardar la llave como secreto.
- Probar en un móvil de verdad.
- Textos de la app en los cinco idiomas, como en el programa de ordenador (ya van con `qsTr`, falta el catálogo).
- M.2: abrir un PDF desde «Compartir» y desde el gestor de archivos (y elegir otro desde la app).
- Papel de noche: los iconos de la barra de estado de Android siguen oscuros sobre la barra oscura; ponerlos claros.
- Buscar: opciones de palabra completa y coincidencia exacta (el buscador ya las tiene; falta dónde ponerlas en el móvil).
