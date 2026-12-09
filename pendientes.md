# Pendientes

- Decisiones de Julen 1 a 5 del plan (iPhone, registro en Google, Play, cuándo, repositorio público).
- El primer arranque sigue lento (unos 23 s la primera vez en el emulador, al desempaquetar el paquete de Python). Mirar
  si se puede desempaquetar menos o en segundo plano con una pantalla de bienvenida.
- Seguir adelgazando: las fuentes de reserva de MuPDF (chino, japonés, coreano…) son buena parte de `libmupdf.so` (32 MB). Quitarlas
  cambia lo que se ve en PDF sin fuentes incluidas en esas escrituras: decisión de Julen (igual en el ordenador).
- Quitar los complementos de imágenes de Qt que no hagan falta (con todos fuera la app se cerraba al abrir; mirar
  cuál necesita y quitar el resto: arrastran QtPdf y QtSvg, unos 3 MB).
- Firmar el `.apk` con una llave propia (M.1) en lugar de la de depuración: hace falta guardar la llave como secreto.
- Probar en un móvil de verdad.
- Textos de la app en los cinco idiomas, como en el programa de ordenador.
