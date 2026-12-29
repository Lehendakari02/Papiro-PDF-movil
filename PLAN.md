# Plan de Papiro PDF para móvil

| Tarea | Qué | Estado |
|---|---|---|
| M.0 | Prueba de concepto: PyMuPDF compilado para Android abre el BOE en el emulador; app mínima con PySide6; medir peso y arranque | ✅ Hecho (09/12/2026, PR 1) |
| M.1 | Repositorio y `.apk` firmado en cada PR | 🔶 `.apk` para móviles reales (arm64) y adelgazado (PR 3); usa `app/core` del programa sin copiarlo (submódulo `papiro/`, PR 4); falta la firma propia |
| M.2 | Leer (gestos: un dedo mueve, dos dedos amplían, doble toque, inercia) | ✅ Hecho (14/12/2026). Ampliar por trozos, barras del sistema y gestos probados en el emulador (PR 3). Barra de abajo: buscar sin tildes, índice, ir a página, papel claro/sepia/noche (PR 4). Abrir desde «Compartir», desde el gestor de archivos y con «Abrir»; cada PDF vuelve a su página (PR 5) |
| M.3 | Anotar con el dedo y el lápiz | 🔶 Seleccionar con pulsación larga y asas; resaltar (5 colores), subrayar, tachar, copiar; tocar para borrar; dibujar con el dedo (modo Anotar) o con el lápiz, color, grosor, goma, deshacer y rehacer (PR 7); notas, presión del lápiz y seleccionar entre páginas (PR 8). Falta la ronda de pulido en un móvil de verdad |
| M.4 | No perder nada (diario, guardar seguro, versiones) | 🔶 Diario, recuperar al abrir, Guardar, copia de cómo estaba, pregunta al salir, nota a medio escribir (PR 9); menú del documento con Guardar una copia, Versiones anteriores y Cambios que no guardaste (PR 10); Compartir y Guardar solo mientras trabajo (PR 11). Falta guardar en el archivo de la otra app |
| M.5 | Estudiar (repaso, marcadores, ir a artículo) | 🔶 Tus documentos, marcadores, lista de lo anotado por colores, ir a «art. 14», modo repaso y compartir el resumen (24/12/2026). Falta probarlo en un móvil de verdad |
| M.6 | Rellenar y firmar | 🔶 Rellenar formularios, «Mis datos» con perfiles (otras personas y empresas), firmar con el dedo, iniciales y sellos (25/12/2026). Falta la firma con certificado, más adelante |
| M.7 | Cámara a PDF y OCR | ⏳ |
| M.8 | Publicar en Android | ⏳ |
| M.9 | iPhone (si se paga la cuenta de Apple) | ⏳ |

## Resultados de M.0 (9-dic-2026, emulador x86_64 de GitHub, Android 15)

- PyMuPDF 2.1 compila para Android (rueda de 24 MB) y funciona dentro de la app: abre, dibuja y desplaza el BOE.
- `.apk` de prueba: 187 MB, porque lleva PySide6 entero y las cabeceras de MuPDF. Hay que adelgazarlo en M.1.
- Primera vez que se abre: 26 s hasta que sale la ventana (desempaqueta todo); la primera página, 3,3 s después.
  Es un emulador sin tarjeta gráfica: en un móvil real será más rápido, pero hay que medirlo.

## Resultados de M.1 y M.2 (primera parte, 9-dic-2026, PR 3)

- `.apk`: de 187 MB a unos 60 MB (receta `adelgazar`). Lo que más pesa ahora es el motor de PDF: `libmupdf.so` (32 MB
  sin comprimir; en buena parte, las fuentes de reserva de MuPDF para chino, japonés, coreano y otras escrituras).
- Ya se compila para `arm64-v8a` (móviles de verdad) en cada PR; el motor tarda 6 minutos la primera vez.
- Ampliar: el trozo nítido de lo que se ve tarda 0,2 s en el emulador (antes, la página entera, casi un minuto).

## Resultados de M.2, segunda parte (14-dic-2026, PR 4)

- La barra de abajo, al alcance del pulgar, tiene lo que más se usa al leer: Buscar, Índice, Página y Aspecto. Botones
  de 64 dp de alto, con icono y palabra. Arriba queda el nombre y «12 / 39» (tocarlo también lleva a una página).
- Buscar usa el buscador del programa de ordenador (`app/core/search.py`): «articulo» encuentra los 234 «Artículo»
  del BOE, igual que allí: 0,3 s en el ordenador y 2,1 s en el emulador de GitHub (lento, sin tarjeta gráfica). Los resultados llegan página a página (se ve el primero al momento),
  resaltados en amarillo; el actual, en naranja. Flechas para el anterior y el siguiente, y una lista con la frase de
  cada uno. El botón de volver de Android cierra la búsqueda.
- El índice sale de `app/core/outline.py` y se abre en un panel desde la izquierda, en el apartado donde se está.
- Papel claro, sepia o de noche con los mismos tonos que el ordenador; las barras cambian con él.
- En el emulador pasan las 23 comprobaciones (gestos, buscar, lista, botón de volver, índice, ir a página, papeles).
  `.apk`: 65 MB (lleva `app/core` entero, unos 2 MB más).
- Arreglado de paso: la actividad de python-for-android se quedaba con las teclas (se perdía la primera letra tras una
  pausa y el botón de volver salía con un aviso en inglés). Receta `teclas` (desde la PR 5, `actividad`).

## Resultados de M.2, final (14-dic-2026, PR 5)

- Un PDF se abre desde otras apps: «Abrir con» en el gestor de archivos y «Compartir». Se abre en la misma app, aunque
  ya estuviera abierta. La app guarda una copia en su carpeta: la otra app solo deja leerlo un rato.
- «Abrir», arriba a la izquierda, usa el selector de archivos de Android (llega también a Drive y a otras apps).
- Cada documento vuelve a la página donde se dejó, y al abrir la app sale el último que se leyó.

## Resultados de M.3, primera parte (14-dic-2026, PR 7)

- Las marcas se hacen con las órdenes del programa de ordenador, así que son las mismas anotaciones PDF: la prueba
  guarda una copia y el código del ordenador lee lo mismo (resaltado, subrayado, dibujo) y la página se ve igual.
- Seleccionar es como en Android: pulsación larga sobre la palabra, dos asas y un menú encima (o debajo si no cabe).
  Cinco colores a un toque para resaltar, que es lo que más se hace al estudiar.
- Dibujar va en un modo aparte («Anotar»), para que un dedo no pinte sin querer al pasar página. Dentro, dos dedos
  mueven y amplían. Con lápiz se dibuja siempre, sin entrar en el modo.
- Arreglado de paso: otro PDF enseñaba las páginas del anterior, y ampliar lejos del principio saltaba de página.

## Resultados de M.3, segunda parte (15-dic-2026, PR 8)

- Notas: «Nota» en el menú de la selección, o pulsación larga donde no hay texto. Tocar el icono la abre para leerla,
  cambiarla o borrarla. Son las notas del programa de ordenador (mismo icono, mismo nombre interno).
- La presión del lápiz se guarda igual que en el ordenador (grosor variable dibujado, línea normal para los demás).
- La selección sigue en la página siguiente: las asas pueden pasar de una página a otra, y resaltar o subrayar marca
  cada trozo en su página.

## Resultados de M.4, primera parte (15-dic-2026, PR 9)

- Cada cambio se apunta al momento en el diario del programa de ordenador, así que cerrar la app a la fuerza no pierde
  nada: la prueba del emulador dibuja, cierra la app con `am force-stop`, la vuelve a abrir y lo dibujado está.
- El PDF solo cambia con «Guardar», como en el ordenador. En el móvil, «Guardar» sale arriba solo cuando hay algo sin
  guardar, y atrás pregunta antes de salir. Cambiar de PDF no pregunta: lo de cada uno vuelve al abrirlo.
- Un PDF recibido otra vez ya no pisa la copia con lo guardado.

## Resultados de M.4, segunda parte (23-dic-2026, PR 10)

- Tocar el nombre del documento abre su menú desde abajo, con botones anchos para el dedo: Guardar (si hay algo sin
  guardar), Guardar una copia…, Versiones anteriores y Cambios que no guardaste (solo si hay alguno).
- Volver a una versión anterior pide confirmarlo y explica que no se pierde nada: cómo está ahora queda como otra
  versión y lo no guardado se aparta. Lo apartado se pone otra vez con un toque y queda sin guardar.
- «Guardar una copia» usa el selector de Android (vale para el móvil, la tarjeta o Drive) y lleva lo no guardado; el
  PDF abierto no cambia.
