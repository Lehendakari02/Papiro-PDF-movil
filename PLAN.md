# Plan de Papiro PDF para móvil

| Tarea | Qué | Estado |
|---|---|---|
| M.0 | Prueba de concepto: PyMuPDF compilado para Android abre el BOE en el emulador; app mínima con PySide6; medir peso y arranque | ✅ Hecho (09/12/2026, PR 1) |
| M.1 | Repositorio y `.apk` firmado en cada PR | 🔶 `.apk` para móviles reales (arm64) y adelgazado (PR 3); usa `app/core` del programa sin copiarlo (submódulo `papiro/`, PR 4); falta la firma propia |
| M.2 | Leer (gestos: un dedo mueve, dos dedos amplían, doble toque, inercia) | ✅ Hecho (14/12/2026). Ampliar por trozos, barras del sistema y gestos probados en el emulador (PR 3). Barra de abajo: buscar sin tildes, índice, ir a página, papel claro/sepia/noche (PR 4). Abrir desde «Compartir», desde el gestor de archivos y con «Abrir»; cada PDF vuelve a su página (PR 5) |
| M.3 | Anotar con el dedo y el lápiz | 🔶 Seleccionar con pulsación larga y asas; resaltar (5 colores), subrayar, tachar, copiar; tocar para borrar; dibujar con el dedo (modo Anotar) o con el lápiz, color, grosor, goma, deshacer y rehacer (PR 7); notas, presión del lápiz y seleccionar entre páginas (PR 8). Falta la ronda de pulido en un móvil de verdad |
| M.4 | No perder nada (diario, guardar seguro, versiones) | 🔶 Diario, recuperar al abrir, Guardar, copia de cómo estaba, pregunta al salir, nota a medio escribir (PR 9); menú del documento con Guardar una copia, Versiones anteriores y Cambios que no guardaste (PR 10); Compartir y Guardar solo mientras trabajo (PR 11). Falta guardar en el archivo de la otra app |
| M.5 | Estudiar (repaso, marcadores, ir a artículo) | 🔶 Tus documentos, marcadores, lista de lo anotado por colores, ir a «art. 14», modo repaso y compartir el resumen (24/12/2026). Falta probarlo en un móvil de verdad |
| M.6 | Rellenar y firmar | 🔶 Rellenar formularios, «Mis datos» con perfiles (otras personas y empresas), firmar con el dedo, iniciales y sellos (25/12/2026). Firma con certificado (PR 26) |
| M.7 | Cámara a PDF y OCR | ⏳ |
| M.8 | Publicar en Android | ⏳ |
| M.10 | Todo lo de Papiro 1.4.0, para el dedo (ver «Comparado con la 1.4.0») | 🔶 Empezado el 29/12/2026 por «Editar texto» |
| M.9 | iPhone | ⛔ De momento no (Julen, 29/12/2026) |

## Cómo se reparte (decidido por Julen el 29/12/2026)

- **Android, un `.apk` gratis en las Releases de este repositorio.** Sin Google Play ni cuotas. No van en las de
  Papiro-PDF: el programa de ordenador mira allí la última versión y se encontraría la del móvil.
- **Completa y rápida**, no una versión recortada.
- **iPhone, de momento no**, ni web instalable: no se le dedica tiempo. Si el código sirve algún día sin complicar Android, mejor.
- **Todos los `.apk`, firmados con la misma clave**: sin ella no se puede instalar encima de la versión anterior. Vive en
  Bitwarden y en los secretos de GitHub, NUNCA en el repositorio. El nombre interno (`org.papiropdf.papiropdf`) tampoco cambia ya.
- **Aviso de versión nueva** en GitHub, como en el ordenador (`app/core/updates.py`), y que se pueda apagar. Hecho (`app/novedad.py`).
- Google pedirá desde 2027 identificarse a quien publique apps, también fuera de su tienda (Papiro-PDF, `PLAN.md`, notas de
  R.5): tenerlo en cuenta; todavía no hay que hacer nada.

### Cuando esté completa (Julen, 30/12/2026; sustituye al encargo del 29)

Este repositorio termina solo la versión de Android:
1. La app completa y optimizada, y su `.apk` publicado en las Releases de aquí.
2. Un resumen para llevar al proyecto de Papiro PDF de ordenador: enlace de descarga, versión, Android mínimo, qué hace y qué no
   frente a la de ordenador, capturas y cómo se instala.
3. El cierre de sesión.

Lo demás (el repositorio de ordenador, Uptodown, AlternativeTo, Ko-fi, Sponsors y el anuncio) se hace allí, no desde aquí.

**Apoyar el proyecto.** En la app, un botón discreto «♡ Apoyar» que abre https://ko-fi.com/papiropdf, como en el ordenador: está al
final de «Tus documentos». Ningún aviso que salte solo ni funciones de pago.

## Comparado con la 1.4.0 (29-dic-2026)

La lógica es la misma (`papiro/`, etiqueta v1.4.0): lo que falta es casi siempre la interfaz para el dedo.

**Al día:** leer, buscar, índice, enlaces dentro del documento, papel claro, sepia y noche; resaltar, subrayar, tachar, notas,
dibujar, marcadores, lista de lo anotado, modo repaso, ir a un artículo, resumen; formularios, «Mis datos» con
perfiles, firma con el dedo, iniciales y sellos; diario, versiones, guardar una copia y compartir.

**Falta, por este orden:**
1. **Editar texto**: ✅ párrafos, y buscar y reemplazar (PR 20). Tipo de letra (las del móvil) y separación entre letras
   ✅ (PR 27). También el texto de una
   página escaneada: se reconoce al tocarla y se cambia en la propia imagen ✅ (PR 27).
2. **Anotar**: ✅ formas, textos, globos, resaltar una zona, y coger lo puesto para moverlo, estirarlo, duplicarlo y cambiar
   su aspecto; subrayado ondulado, comentarios y respuestas, imágenes y enlaces (PR 21).
3. **Páginas**: ✅ girar, mover (con el dedo o por número), borrar, duplicar, insertar hojas, imágenes u otro PDF, extraer,
   dividir, recortar los bordes, márgenes, números y marca de agua, partir en dos (PR 22); PDF en blanco para apuntes,
   recortar a mano, cambiar el tamaño, encabezados y pies, e insertar un PDF con contraseña ✅ (PR 27).
4. **Leer**: ✅ en voz alta (voces de Android, que no sacan el texto del móvil), solo el texto, desplazamiento automático,
   contar palabras, capas, volver tras un enlace (PR 23). Falta: seguir leyendo con la pantalla apagada (hace falta un
   servicio de Android con su aviso). Marcar desde «Solo el texto» ✅ (PR 27). Girar la vista no se hace: el móvil ya se tumba,
   y «Páginas» → «Girar» endereza las torcidas.
5. **Cámara a PDF**: ✅ con la cámara del móvil o con sus fotos, bordes que se encuentran solos y se corrigen con el dedo, y aspecto (PR 23).
   **Reconocer texto** ✅ en los cinco idiomas, dentro del móvil y sin parar la pantalla (PR 23).
6. **Tapar datos** ✅ con el dedo, y buscar y tapar por tipo de dato (PR 24). **Preparar para enviar** ✅ en una sola ventana:
   comprimir, tamaño máximo, contraseña, proteger y PDF/A (PR 24).
7. **Formularios**: ✅ vaciar, sacar y traer sus datos, y rellenar en serie (PR 24), y crear formularios (PR 24).
8. **Convertir**: ✅ imagen, texto, Word, PowerPoint, Excel, sacar imágenes (PR 25), comparar y adjuntos (PR 25), medir (PR 25) e imprimir (PR 25). Una página en varias hojas (póster) ✅ (PR 27).
9. **Firma con certificado** ✅ con un archivo .p12 o con uno instalado en el móvil, vista o sin ver, en los huecos que traiga el PDF, con
   sello de tiempo si se quiere, y **comprobar firmas** (PR 26). Falta: el DNIe por NFC.
10. **Traducir** ✅ una página o lo seleccionado, dentro del móvil, con el mismo motor y los mismos idiomas que el ordenador; cada idioma
    se descarga una vez, cuando se pide (PR 27). Falta: medirlo en un móvil modesto.
11. **Varios archivos a la vez** ✅ del móvil o de la app: unir, reconocer, numerar seguido, quitar hojas en blanco y datos ocultos, comprimir,
    PDF/A, contraseña, y pasar a PDF, Word, PowerPoint, Excel, texto o imágenes, todo seguido (PR 27). También firmarlos todos con el certificado.
12. **Abrir Word, Excel, PowerPoint, libros y fotos** ✅ desde la app o con «Abrir con» y «Compartir»: se hace un PDF aparte y el original no
    cambia (PR 27). No hace falta la app de Office. Varios compartidos de golpe van a «Varios a la vez».
13. **Repaso entero de optimización para móviles**, lo último antes de publicar (Julen, 29/12/2026): arranque, memoria, batería,
    tamaño del `.apk` y fluidez, con medidas de antes y después. El del ordenador se hizo para PC y no basta.
    ✅ (PR 27 y 28): las cifras, abajo. En reposo, con un PDF abierto, la app gasta un 0,25 % de un procesador (medido en el ordenador).

14. **Repaso función a función con la 1.4.0** (1-ene-2027: faltaban unas cuantas que no se habían apuntado) ✅ (PR 28): imágenes, líneas y recuadros
    del PDF (coger, mover, estirar, recortar, girar, cambiar, color y grosor); cambiar el índice; sustituir páginas e intercalar caras y
    dorsos; buscar en todos los documentos; ocultar anotaciones y copia sin ellas; propiedades; sellos propios (palabras o foto) y
    «Recibido» con número; capturar una zona.

**No está:** leer en voz alta con la pantalla apagada, DNIe por NFC, enlazar a otro documento, dos documentos o dos páginas a la vez (en
un móvil no caben) y corrector ortográfico (lo pone el teclado).

**Cambia o se propone otra cosa:**
- Dos documentos a la vez: en un móvil no caben; se propone pasar de uno a otro con un toque, y lado a lado en tabletas.
- Traducir: dentro de Papiro, como en el ordenador. Si en un móvil modesto va mal, enseñárselo a Julen con las cifras.
- Escáner: es la cámara.
- Tinta, lápiz y atajos de teclado: el lápiz, ya; los atajos, solo con teclado conectado.

## Cifras de rapidez que hay que cumplir

Con `papiro/tests/ejemplos/`, en un Android modesto (de varios años). Hasta tener uno, se mide en el emulador de GitHub en cada PR.

| Qué | Meta en un móvil modesto | Emulador (2-ene) |
|---|---|---|
| Abrir la app, con el último PDF en su página | 2 s | 3,3 a 5,5 s, según la máquina que toque en GitHub |
| Abrirla por primera vez tras instalarla | 6 s | 11 a 15 s |
| Abrir un PDF de 520 páginas con la app abierta | 1 s | 0,66 s |
| Pasar a una página aún no dibujada | 0,2 s | la mitad, menos de 0,01 s; 9 de cada 10, menos de 0,07; la peor, 0,19-0,48 |
| Pasar a una página escaneada | 0,4 s | abrir el PDF escaneado y ver su primera página, 1,2 s; pasar página, en el ordenador, 0,05 s |
| Desplazarse y ampliar | sin tirones | trozo ampliado: la mitad, 0,05 s; el peor, 0,36 |
| Memoria leyendo 520 páginas | menos de 300 MB | 252 MB (los 221 de antes eran con otro PDF más corto) |

Hecho en el repaso de velocidad (30-dic-2026, medido en el ordenador; el emulador lo repite en cada PR, «tiempos»):
- Abrir otro PDF con la app abierta: la pantalla tarda 0,034 s en vez de 0,106. Todos los PDF comparten el motor de la pantalla (`Shown`).
- Lo que se crea al abrir: 1.050 piezas en vez de 2.846. Menús y barras se crean la primera vez que hacen falta (`Later`, `LaterRow`), y los
  más usados, cuando la app ya está quieta.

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
