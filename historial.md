# Historial

Una línea por PR.

- PR 1 (9-dic-2026): M.0, prueba de concepto. PyMuPDF compilado para Android, `.apk` con PySide6 y lector mínimo
  para el dedo que abre el BOE en el emulador.
- PR 2 (9-dic-2026): fallos conocidos de M.0 en el README; las notas (`*.md`) ya no lanzan la prueba de Android.
- PR 3 (9-dic-2026): M.1 y M.2, primera parte. Se compila para móviles reales (arm64), el `.apk` adelgaza de 187 a unos
  60 MB, al ampliar solo se dibuja el trozo que se ve, la barra de arriba llega bajo la de estado y los gestos (pellizco
  con dos dedos incluido) se prueban en el ordenador y en el emulador con capturas.
- PR 4 (14-dic-2026): M.2, segunda parte. Barra de abajo para el pulgar con Buscar (el buscador del ordenador, sin
  tildes), Índice, Página y Aspecto (papel claro, sepia y de noche). El programa de ordenador entra como submódulo
  `papiro/` y su `app/core` se usa sin copiarlo.
- PR 5 (14-dic-2026): M.2 terminada. Abrir PDF desde otras apps («Abrir con», «Compartir») y con «Abrir»; cada PDF
  vuelve a su página y al abrir sale el último. La receta `teclas` pasa a llamarse `actividad`.
- PR 6 (14-dic-2026): revisión mensual de la bitácora. Los dos robots comunes («Limpiar ramas» y «Sin firmas de
  Claude») y el `AGENTS.md` común, como en los demás repositorios.
- PR 7 (14-dic-2026): M.3, primera parte. Seleccionar con pulsación larga y asas; resaltar, subrayar, tachar, copiar;
  tocar para borrar; dibujar con el dedo o el lápiz; deshacer y rehacer. Arreglado: otro PDF enseñaba las páginas del
  anterior; ampliar lejos del principio saltaba de página.
- PR 8 (15-dic-2026): M.3, segunda parte. Notas (poner, leer, cambiar y borrar), presión del lápiz y selección entre
  dos páginas. Arreglado: al abrir una nota por segunda vez el teclado no escribía en ella.
- PR 9 (15-dic-2026): M.4, primera parte. Diario de cambios (vuelve todo si la app se cierra a la fuerza), «Guardar»
  seguro con copia de cómo estaba, pregunta al salir con cambios (y luego sale sola) y la nota a medio escribir. Arreglado: un PDF recibido
  otra vez pisaba la copia con lo guardado.
- PR 10 (23-dic-2026): M.4, segunda parte. Menú del documento (tocar su nombre): Guardar una copia con el selector de
  Android, Versiones anteriores (volver a una sin perder la de ahora) y Cambios que no guardaste (ponerlos otra vez).
- PR 11 (23-dic-2026): «Compartir…» en el menú del documento (la lista de apps de Android, con lo no guardado) y
  «Guardar solo mientras trabajo», apagado de serie como en el ordenador. Arreglado: atrás con el menú del documento
  abierto mandaba la app al fondo en vez de cerrarlo.
- PR 12 (23-dic-2026): repaso con los dedos en móvil pequeño, tableta y en horizontal. Hojas de abajo y avisos de
  ancho cómodo y centrados; el menú del documento se desliza si no cabe; la lista de resultados más alta en
  horizontal. La app se llama «Papiro PDF» y lleva el icono del programa. La prueba de gestos se pasa en cualquier
  tamaño (`PAPIRO_PRUEBA_TAMANO=915x412`).
- PR 13 (23-dic-2026): «Página» enseña todas las páginas en pequeño (la de ahora marcada, un toque lleva a ella, «Ir
  a…» para escribir el número); cada documento vuelve a abrirse en su sitio exacto y con su zoom. Arreglado: el asa
  del borde no se dejaba coger con el dedo (la lista se quedaba el toque y movía las páginas), y el contador de
  arriba enseñaba «1 / 39» un momento cuando el hueco entre dos páginas pasaba por un tercio de la pantalla.
- **2026-12-24** — `CLAUDE.md`: las reglas del producto están también en `docs/producto.md` de Papiro-PDF (repaso para Opus 5.6).
- PR 15 (24-dic-2026): auditoría del código de la app. Arreglado: un PDF con contraseña no se abría (ahora la pide); uno
  dañado o que no es PDF no decía nada; al girar el móvil se saltaba a otra página; atrás con el índice, Aspecto o los
  resultados abiertos podía sacar de la app; cerrar una nota tocando fuera perdía lo escrito; lo apartado con «No
  guardar» no se borraba nunca (ahora a los días que dice); en horizontal, los botones quedaban bajo la cámara. Nuevo:
  los enlaces del PDF se tocan (con «Volver»; los de internet preguntan), «Palabra completa» y «Tildes y mayúsculas» al
  buscar, y cambiar el color de algo ya marcado.
- PR 16 (24-dic-2026): estudiar, rellenar, firmar e idiomas. «Tus documentos» (abrir y quitar los PDF que guarda la app),
  marcadores, la lista de lo anotado por colores, ir a «art. 14», modo repaso y compartir el
  resumen. Formularios: tocar un hueco escribe, marca
  o elige. Firma dibujada una vez y colocada con el dedo. La app en español, inglés, catalán, euskera y gallego.
  Arreglado: la copia de seguridad de Android subía los documentos de la app a la cuenta de Google; ahora no sale nada.
  Arreglado: al buscar, la pista «Buscar en el documento» se salía por arriba de la barra.
  Arreglado: en euskera y con letra ancha, «Laster-markak» y «Gorde berez lanean ari naizela» salían cortados.
- PR 17 (24-dic-2026): «Mis datos»: se escriben una vez y rellenan un formulario de un toque. Bienvenida la primera vez, en
  vez del BOE de ejemplo.
  La lógica de PDF (`papiro/`), al día con la 1.3.2 del ordenador: sus arreglos de deshacer y guardar llegan al móvil.
- PR 18 (25-dic-2026): más rápida. Las pantallas van compiladas de antemano, los paneles se crean al abrirlos, al volver a un
  PDF se dibuja solo la página donde se dejó y el primer arranque desempaqueta menos. El emulador mide el arranque por partes.
  Nuevo: «Sellos e iniciales» (✓, ✗, ●, fecha de hoy, iniciales en una página o en todas) y, en «Mis datos», perfiles de
  otras personas y empresas.
- PR 19 (29-dic-2026): la lógica, al día con Papiro 1.4.0, y lo que falta en el móvil, comparado en `PLAN.md` con las cifras de
  rapidez. Arreglado: en un PDF firmado, guardar dos veces perdía las notas del primer guardado. El arranque se mide por pasos.
- PR 20 (29-dic-2026): «Editar texto» con el dedo: escribir en los párrafos del PDF, cambiar su aspecto, sus líneas y listas, moverlos,
  quitarlos y escribir donde no hay nada. «Buscar y reemplazar», en un sitio o en todos. Apuntado en `PLAN.md` cómo se reparte la app y qué se hace cuando esté completa.
- PR 21 (29-dic-2026): «Anotar» con herramientas: doce formas, textos, globos con flecha y resaltar una zona (también en escaneados).
  Lo ya puesto se coge con un toque: se mueve, se estira, se duplica y se le cambia el color (cualquiera), el grosor o la opacidad.
  También subrayado ondulado, comentarios, respuestas a las notas de otras personas, enlaces e imágenes.
  De paso, buscar una palabra muy repetida ya no para la pantalla (3.120 resultados en 800 páginas: de 4,3 s parada a 0,05; la búsqueda entera, de 5,2 s a 1,7 en el PC).
- PR 22 (29-dic-2026): «Página» sirve también para ordenar el PDF: girar, mover con el dedo, duplicar, borrar, añadir hojas, imágenes u otro
  PDF, sacar páginas a un PDF nuevo, dividirlo, recortar, márgenes para apuntes, números y marca de agua. En uno de 520 páginas, cada
  cambio tarda menos de medio segundo en el ordenador.
- PR 23 (29-dic-2026): «Lectura» (antes «Aspecto»): leer en voz alta con las voces del móvil, ver solo el texto con la letra al gusto y
  desplazamiento automático. En el menú del documento, contar palabras y capas de planos y mapas.
- PR 23 (29-dic-2026): «Escanear»: fotos de hojas de papel, con la cámara del móvil o de las que ya hay, a un PDF nuevo o al que se lee.
  Encuentra la hoja, la endereza y la limpia. Papiro no pide permiso de cámara: usa la aplicación de cámara del móvil.
- PR 23 (29-dic-2026): «Reconocer texto» en páginas escaneadas, dentro del móvil: castellano, inglés, catalán, euskera y gallego. Se ofrece
  al abrir un escaneado; mientras trabaja se puede seguir leyendo, y si Android cierra la app, sigue por donde iba.
  De paso, la app de Android ya sabe leer fotos JPEG, WebP y GIF por sí misma: la herramienta que la empaqueta dejaba esas piezas donde Qt no las busca.
- PR 24 (29-dic-2026): «Tapar datos»: el dedo marca cajas, o «Buscar datos» encuentra DNI, teléfonos, correos, cuentas y lo que se escriba;
  se miran y se tapan todas de una vez, borrando de verdad lo de debajo. Salir con cajas sin tapar, avisa.
- PR 24 (29-dic-2026): «Preparar para enviar»: una copia con lo rellenado y las firmas fijas, sin datos ocultos, que pese menos o quepa
  en lo que pida la sede, con contraseña (para abrirla o para cambiarla) o en PDF/A. Se guarda o se comparte; el PDF abierto no cambia.
- PR 24 (29-dic-2026): los datos de un formulario salen a Excel, CSV o FDF y vuelven, y se vacía de una vez; «Rellenar en serie» hace una
  copia por cada fila de una tabla, en un .zip o en un solo PDF.
- PR 24 (29-dic-2026): «Crear formulario»: con el dedo se ponen campos de texto, casillas, opciones, listas, fechas y huecos de firma en
  cualquier PDF, se mueven y se cambian; «Buscar huecos» los pone solo en todas las páginas, y un «Deshacer» los quita.
- PR 25 (29-dic-2026): «Convertir»: el PDF sale como Word, PowerPoint, Excel (sus tablas), texto o una imagen por página, y se sacan sus
  fotos; todas las páginas, una o algunas, para guardar o compartir. Si es un escaneado sin texto, lleva a «Reconocer texto».
- PR 25 (29-dic-2026): «Comparar con otro»: qué cambió entre dos versiones, en una lista y marcado en la página, pasando de un cambio a
  otro. «Archivos adjuntos»: se ven, se sacan, se meten y se quitan los que lleva el PDF dentro, avisando de los que son un programa.
- PR 25 (29-dic-2026): «Medir en un plano»: distancias, recorridos y superficies a su escala, con una lupa sobre el dedo y pegándose solo
  a las líneas del plano. La escala se escribe o sale de algo que se sabe cuánto mide. Lista con totales, para copiarla a una hoja de cálculo.
- PR 25 (29-dic-2026): «Imprimir», con la pantalla de impresión de Android: todas las páginas, unas o las pares e impares, varias por cara de papel
  o en folleto, con las marcas o sin ellas.
- PR 26 (29-dic-2026): «Firmar con certificado», con un archivo .p12 o uno instalado en el móvil: vista en la página o sin ver, en los huecos de firma
  del PDF, con sello de tiempo o cerrando el documento. «Comprobar firmas»: de quién es cada una, cuándo y si vale. Arreglado: el motor pintaba
  una etiqueta naranja «SIGN» sobre los huecos por firmar.
- PR 26 (29-dic-2026): la app avisa de que hay versión nueva en GitHub, la descarga, la comprueba y se la pasa a Android para instalarla
  encima. Se puede apagar. Y todo listo para firmar los `.apk` al publicar, a falta de la clave de Julen. Arreglado: alguna
  vez «Atrás» cerraba un panel y además mandaba la app al fondo (Qt daba por no atendida la tecla); ahora solo sale cuando lo dice la app.
  encima. Se puede apagar. Y todo listo para firmar los `.apk` al publicar, a falta de la clave de Julen.
- PR 27 (29-dic-2026): «Traducir» una página o lo seleccionado dentro del móvil, con el motor y los idiomas del ordenador. Los paquetes de
  Python de CTranslate2 y SentencePiece no existen para Android: van juntos en una biblioteca nuestra, llamada con `ctypes`.
- PR 27 (30-dic-2026): «Varios a la vez» en «Tus documentos»: unir, numerar, comprimir, reconocer, contraseña, firmar, pasar a Word… muchos archivos de
  una vez, sobre copias. Compartir manda ya varios archivos juntos.
- PR 27 (30-dic-2026): se abren también Word, Excel, PowerPoint, libros y fotos, que se pasan a PDF. Varios compartidos de golpe van a «Varios a la vez». Un PDF dañado ya no se queda en la lista, y
  uno recibido sin «.pdf» en el nombre se abre igual.
- PR 27 (30-dic-2026): repaso de velocidad, primera parte: abrir otro PDF, tres veces más rápido en el ordenador, y la app arranca creando un
  tercio de lo de antes. La prueba del emulador mide también lo que tarda cada página y la memoria.
- PR 27 (30-dic-2026): restos de «Páginas» (tamaño del papel, recortar a mano, textos arriba y abajo, añadir un PDF con contraseña, PDF en blanco) y de «Editar texto»
  (tipo de letra y separación entre letras). Botón discreto «Apoyar» a Ko-fi. Con el móvil tumbado, «Poner» y el panel de «Lectura» caben enteros.
- PR 27 (30-dic-2026): se cambia el texto de una página escaneada (se reconoce sola al tocarla), «Solo el texto» deja elegir palabras para resaltar, subrayar, copiar o traducir, y enseña
  lo ya marcado; e «Imprimir» saca una página en póster.
- PR 27 (1-ene-2027): arreglado que la app se quedara en blanco, de vez en cuando, al volver a ella (Qt deja escapar la superficie que le da Android): si su
  pantalla no contesta, se le da otra vez. Los idiomas de «Traducir» se descargan en Android (faltaban sus autoridades de confianza).
- PR 28 (2-ene-2027): se prueba también en el Android más antiguo que admite, que pasa a ser el 10: en el 9 las piezas de Qt para Python no cargan y la app se cerraba al abrirla. El README empieza por qué hace la app y cómo se instala.
- PR 28: también, lo que faltaba del programa de ordenador: «Imágenes y líneas», cambiar el índice, sustituir páginas, intercalar caras y dorsos, buscar en
  todos los documentos, ocultar las anotaciones y una copia sin ellas, propiedades, sellos propios, «Recibido» con número y capturar una zona. Con el móvil tumbado, la tarjeta de lo elegido ya no tapa sus esquinas.
  Del Android 10 salieron tres fallos, arreglados: la firma con certificado no cargaba, «Atrás» no hacía nada la primera vez tras quitar el teclado y el reloj no se veía.
- PR 29 (2-ene-2027): auditoría final antes de publicar. Clave de firma puesta. Nada falla ya en silencio: lo que no estaba previsto se avisa, con «Copiar informe de error»
  (solo al portapapeles), y ningún trabajo se queda «en marcha» para siempre. Un PDF se abre aunque un cambio sin guardar no se pueda recuperar, y ese cambio queda
  apartado. Se avisa si otra app no llega a pasar el PDF o si no queda sitio. Los escaneados ya no llenan la memoria (de 286 a 64 MB tras 30 páginas) y las páginas
  larguísimas tampoco. Los botones de la barra de abajo, las listas y los colores tienen nombre para los lectores de pantalla. Avisos largos que se cortaban,
  «Apoyar» encima del texto, botones pequeños y campos que no se veían al escribir, arreglados.
- PR 30 (2-ene-2027): el ensayo 0.9.0 no arrancaba: Android no instala, en una app que no es de prueba, las librerías que no empiezan por «lib». Arreglado,
  y desde ahora en cada PR, y antes de publicar, se abre en Android 15 y 10 un `.apk` hecho y firmado como el de verdad. Un permiso menos (el de almacenamiento, que no se
  usaba) y las cifras de rapidez al día. Versión 0.9.1.
