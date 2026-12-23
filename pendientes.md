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
- Los PDF recibidos o abiertos se copian en `documentos/` de la app y no se borran nunca: hace falta verlos y borrarlos
  (con la carpeta de documentos de M.5).
- M.3, lo que falta: cambiar el color de algo ya marcado y la ronda de pulido con el dedo en un móvil de verdad.
- M.4, lo que falta: guardar también en el archivo de la otra app (pedir permiso de escritura), si hace falta: hoy
  se guarda en la copia de Papiro y se saca con «Guardar una copia» o «Compartir».
- Rapidez en móviles modestos (requisito de Papiro-PDF, 18-dic): fijar cifras (abrir la app, abrir un PDF de cientos
  de páginas y uno escaneado, pasar páginas) y medirlas en un Android modesto y un iPhone. El primer arranque tarda
  23-26 s en el emulador (desempaquetar): bajarlo.
- Probar en móviles de verdad de varios tamaños (el ordenador ya prueba 360x640, 915x412 y 800x1280 en cada PR).
- Papel de noche: los iconos de la barra de estado de Android siguen oscuros sobre la barra oscura; ponerlos claros.
- Buscar: opciones de palabra completa y coincidencia exacta (el buscador ya las tiene; falta dónde ponerlas en el móvil).
