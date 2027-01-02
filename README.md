# Papiro PDF para Android

Lector y editor de PDF gratuito, hecho para usarse con el dedo. La app de móvil de
[Papiro PDF](https://github.com/Lehendakari02/Papiro-PDF), el programa de Windows, Mac y Linux. Sin anuncios, sin cuentas y sin
nube: los PDF no salen del móvil. Software libre (AGPL-3.0).

## Qué hace

- **Leer y estudiar**: subrayar, notas, dibujar, buscar sin tildes, índice, marcadores, modo repaso, de noche, en voz alta.
- **Rellenar y firmar**: formularios, «Mis datos», firma con el dedo y con certificado digital.
- **Editar**: cambiar el texto, las imágenes y las líneas; mover, girar, sustituir y borrar páginas; tapar datos, numerar, márgenes, índice.
- **Encontrar**: sin tildes, en el documento o en todos los que guarda la app a la vez.
- **Escanear y reconocer texto** con la cámara, traducir, comparar, medir, pasar a Word, Excel o imágenes, y varios archivos a la vez.

Lo que se guarda es PDF normal: se abre igual en el ordenador y en cualquier otro lector.

## Instalarla

Hace falta Android 10 o más nuevo (64 bits).

1. En el móvil, entra en [la última versión](https://github.com/Lehendakari02/Papiro-PDF-movil/releases/latest) y descarga el archivo
   que acaba en `arm64.apk`.
2. Ábrelo. La primera vez, Android pregunta si dejas que el navegador instale aplicaciones: acepta y vuelve atrás.
3. Si Google Play Protect avisa de que no conoce la app, es porque no está en su tienda: «Más detalles» → «Instalar de todos modos».

Cuando salga otra versión, la propia app avisa y se instala encima, sin perder nada.

## Estado

Hecho lo del programa de ordenador que tiene sentido en un móvil (lo que no está, en `PLAN.md`); falta publicar la 1.0.0 (ver `PLAN.md` y `pendientes.md`).

## Cómo funciona

- `app/`: la app. `main.py` (Python) abre el PDF con PyMuPDF y le pasa las páginas dibujadas a la pantalla, que está
  hecha con Qt Quick (`app/qml/`), pensada para el dedo.
  - Cada página se dibuja una vez al ancho de la pantalla. Al ampliar, cuando el dedo se para, se dibuja nítido solo el
    trozo que se ve (y un cuarto de pantalla alrededor): dibujar la página entera a 6 aumentos tardaba casi un minuto.
  - La app ocupa toda la pantalla: la barra de arriba crece lo que mide la barra de estado de Android (mismo color hasta
    el borde) y nada que se toque queda debajo de las barras del sistema (`SafeArea`).
  - Abajo, al alcance del pulgar: **Buscar** (sin tildes; resultados resaltados, flechas y lista con la frase),
    **Índice** (panel desde la izquierda, solo con el botón: los bordes son del gesto de volver de Android), **Página**
    (todas las páginas en pequeño, la de ahora marcada; un toque lleva a ella, y «Ir a…» o tocar «12 / 39» arriba
    para escribir el número) y **Aspecto** (papel claro, sepia o de noche, como en el ordenador; se recuerda).
  - Cada documento vuelve a abrirse en su sitio exacto y con su zoom (ajustes `sitio/…`). Al mover las páginas sale
    un asa en el borde derecho; arrastrarla salta por el documento enseñando la página (la toma un `TapHandler`
    para que la lista no se quede el dedo).
  - **Abrir** (arriba a la izquierda) usa el selector de archivos de Android. Un PDF enviado desde otra app («Abrir con»
    en el gestor de archivos, o «Compartir») también se abre: la parte Java lo copia en `documentos/.llegando/` de la
    app y deja su ruta en `papiro-abrir.txt`, que `main.py` mira cada 0,7 s. `app/documentos.py` le da su sitio en
    `documentos/`: el mismo PDF recibido otra vez abre la misma copia (con lo que se guardó en ella) y otro con el mismo
    nombre se llama «nombre (2).pdf». Cada documento vuelve a la página donde se dejó y, al
    abrir la app, sale el último que se leyó.
  - **Anotar** (`app/anotar.py`, con las órdenes del programa de ordenador: `app/core/commands.py`, `drawing.py`,
    `notes.py`): una pulsación larga sobre una palabra la selecciona, con dos asas para coger más o menos, y sale un
    menú con cinco colores (un toque resalta), Subrayar, Tachar y Copiar. Tocar algo marcado o dibujado ofrece borrarlo.
    «Anotar» en la barra de abajo pone un dedo a dibujar (dos dedos mueven y amplían), con color, grosor, goma,
    Deshacer, Rehacer y Listo; un lápiz dibuja siempre. Tras cada cambio sale un aviso con «Deshacer». Lo marcado son
    anotaciones PDF normales, con los mismos nombres que en el ordenador: se ven igual allí y en cualquier lector.
    Tocar algo marcado también ofrece otros colores.
  - **Enlaces**: tocar un enlace del PDF lleva a su página, con un aviso para volver; uno de internet enseña la dirección
    y pregunta antes de salir de la app. **Contraseña**: un PDF protegido la pide (se recuerda solo mientras la app está
    abierta) y se guarda con ella. Lo que no se puede abrir dice por qué.
  - **Tus documentos** (la carpeta de arriba, `Documents.qml`): los PDF que guarda la app, con su página, para abrirlos o
    quitarlos, y «Abrir un PDF» con el selector de Android. **Índice** (`OutlinePanel.qml`) tiene tres pestañas: el
    índice, los marcadores (los del ordenador: van en el PDF) y lo anotado, por colores, con «Repasar»: tapa lo
    resaltado y un toque lo destapa; «Compartir el resumen» manda un PDF con lo marcado y escrito, página a página. «Página» admite también un sitio: «art. 14».
  - **Rellenar y firmar** (`app/rellenar.py`, con `forms.py`, `my_signature.py` y `pictures.py` del ordenador): los
    huecos de un formulario salen en azul; tocarlos escribe, marca o elige. «Firmar», en el menú del documento: la firma
    se dibuja una vez (`firma/`, solo en la app) y se coloca con el dedo; la esquina la agranda. «Sellos e iniciales»: ✓, ✗,
    ● (se ponen varios seguidos, tocando dónde), la fecha de hoy y las iniciales, en una página o en todas.
    **Mis datos** (`MyData.qml`, con `my_data.py` del ordenador; `mis-datos.json`, solo en la app): «Rellenar con mis
    datos» pone los que pida el formulario, y al tocar un hueco se ofrece el suyo.
  - **Abrir lo que no es un PDF** (`app/otros.py` y `Opener.receive` en `app/main.py`, con `other_formats.py` del ordenador): Word, Excel,
    PowerPoint, libros, texto y fotos (HEIC, por Android) se pasan a PDF en un hilo aparte y salen en «Tus documentos». Qué es lo dice
    el contenido, no el nombre. El mismo archivo abierto otra vez da el mismo PDF, con lo guardado en él.
  - **Buscar en todos** (`app/todos.py` y `Everywhere.qml`), encima de la lista: las mismas palabras en todos los PDF que guarda la app, en un
    hilo que cede el paso a la pantalla en cada página. Un toque abre el documento en esa página y con la misma búsqueda.
  - **Imágenes y líneas** (`app/objetos.py`, con `page_images.py` y `page_shapes.py`), **Cambiar el índice** (`app/apartados.py`, con
    `outline_orders.py`), **Copia sin anotaciones** (`app/limpia.py`), **Propiedades** y **Capturar una zona** (`app/ficha.py`) y los
    **sellos propios** (`app/sellos.py`, con `stamps.py`).
  - **Varios a la vez** (`app/varios.py` y `ManyPanel.qml`, con `many_files.py` y `combine.py` del ordenador), en «Tus documentos»:
    se eligen por orden, de la app o del móvil (también Word, Excel o fotos), se marca qué hacer y se hace todo seguido sobre copias.
    Lo que sale se deja en Papiro, se comparte (varios archivos de una vez) o se guarda; al cerrar no queda nada más.
  - **Traducir** (`app/traducir.py` y `TranslatePanel.qml`, con `translation.py` del ordenador): la página o lo seleccionado, en una
    hoja sobre el PDF. Los idiomas (unos 80 MB cada uno) se descargan de la página de Papiro-PDF cuando se piden y se quitan
    desde ahí mismo; el texto no sale del móvil. El motor son CTranslate2 y SentencePiece, los del ordenador, en una biblioteca
    nuestra (`android/traducir/`; 3 MB). Al cerrar la hoja, un minuto después, suelta la memoria.
  - **Editar texto** (`app/editar.py` y `TextEditor.qml`, con `paragraphs.py` del ordenador), en el menú del documento: cada
    párrafo sale con un marco; tocarlo abre un editor arriba, libre del teclado, con su letra, tamaño, color, líneas y listas
    (a lo elegido o, sin elegir nada, a todo el párrafo). Dejar el dedo puesto lo coge para moverlo. Donde no hay texto deja
    escribir. El cambio se hace aparte, sin parar la pantalla; si no cabe, dice por qué y lo escrito sigue ahí. Lo que se está
    escribiendo se apunta cada 2 s. El módulo no se carga hasta que se usa, para que la app abra antes.
  - **Anotar** (`app/anotar.py` el lápiz; `app/piezas.py`, con `drawing.py` y `arrange.py` del ordenador, lo demás): la
    primera herramienta de la barra abre `ToolTray.qml` (lápiz, resaltar una zona, texto, globo y doce formas); «Trazo»
    (`LookPanel.qml`), su color, grosor, opacidad, a rayas o con relleno; «+», cualquier color (`ColourPanel.qml`). Una línea casi
    recta sale recta. Un toque en algo puesto lo coge (`PieceFrame.qml`): por dentro se mueve, por las asas se estira. Mientras se
    arrastra solo se dibujan sus líneas en la pantalla; el PDF cambia al soltar.
  - **Comentarios** (`app/comentarios.py` y `Conversation.qml`, con `conversations.py` del ordenador): «Comentar» en una marca o
    un dibujo; la nota de otra persona se abre como conversación, para responder o corregir. **Enlaces** (`app/enlaces.py` y
    `LinkEditor.qml`): el texto elegido lleva a una web, un correo, una página o un sitio («art. 14»). **Imagen**
    (`app/imagenes.py`): una foto del móvil, derecha y sin más puntos de los que se imprimen; las HEIC, que Qt no lee, las
    convierte Android (`android/recetas/actividad`).
  - **Páginas** (`app/paginas.py`, con `page_orders.py` y sus vecinos del ordenador, y `PagesPanel.qml`): «Página» enseña todas;
    un toque va a una y dejar el dedo la coge para llevarla a otro sitio (cerca del borde, las páginas pasan solas). «Elegir»
    marca varias para girarlas, moverlas, duplicarlas, borrarlas, recortarlas o sacarlas a un PDF nuevo. «Numerar»
    (`DressDialog.qml`) pone números, un texto arriba o abajo y marca de agua. «Más» recorta a mano (`CropDialog.qml`) y cambia el
    tamaño del papel. El «+» de «Tus documentos» hace un PDF en blanco, de rayas o de cuadros. Los cambios se hacen aparte; `pagesChanged` dice a la pantalla dónde está
    ahora cada página, y se sigue leyendo en la misma.
  - **Escanear** (`app/escanear.py`, `ScanScreen.qml`, con `photo_scan.py` del ordenador): la foto la hace la aplicación de cámara del
    móvil, a la que la parte Java presta un archivo. Lo que se está escaneando se guarda en `escaneando/` según llega, porque Android
    puede cerrar Papiro mientras la cámara está abierta.
  - **Reconocer texto** (`app/reconocer.py`, `app/leer_letras.py`, `RecognizePanel.qml`, con `ocr.py`, `ocr_cache.py` y `text_layer.py`
    del ordenador): el Tesseract que MuPDF lleva dentro, llamado directamente (ctypes) para que Python no se pare mientras lee.
  - **Tapar datos** (`app/tapar.py`, `CoverFind.qml`, con `redaction.py` y `personal_data.py` del ordenador): las cajas son solo de la
    pantalla hasta pulsar «Tapar»; entonces se borra lo de debajo, en un único paso que se puede deshacer.
  - **Datos del formulario y Rellenar en serie** (`app/tablas.py`, `FormPanel.qml`, `SeriesPanel.qml`, con `form_data.py` y `series.py`
    del ordenador). openpyxl va dentro del `.apk` (lo copia el flujo de GitHub, la misma versión que el ordenador).
  - **Crear formulario** (`app/disenar.py`, `FieldTray.qml`, `FieldPanel.qml`, con `form_design.py` y `form_detect.py` del programa
    de ordenador): un toque pone un campo del tamaño normal y arrastrar lo hace a medida; el que está cogido se mueve, se agranda, se
    duplica, se quita o se cambia («Cómo es»). «Buscar huecos» pone de una vez los de todas las páginas. Campos estándar de PDF.
  - **Convertir** (`app/convertir.py`, `ConvertPanel.qml`): a Word, PowerPoint, Excel (las tablas), texto o imágenes, todas las páginas o
    algunas, para guardar o compartir; y sacar las fotos que lleva dentro. Sobre una copia y fuera de la pantalla.
  - **Versión de Papiro** (`app/novedad.py`, `NewsPanel.qml`, con `updates.py` del ordenador): una vez al día pregunta a GitHub si hay
    una nueva en las Releases de este repositorio, sin avisar si no hay red, y se puede apagar. La descarga, comprueba tamaño y huella
    y se la pasa a la pantalla de instalar de Android (`papiro-instalar.txt`). El número está en `app/version.py`.
  - **Firmar con certificado y comprobar firmas** (`app/certificado.py`, `CertificatePanel.qml`, `SignaturesPanel.qml`, con `signing.py` y
    `signature_check.py` del ordenador): se firma una copia, «…-firmado». El archivo .p12 se guarda en la app tal como vino, cerrado con su
    contraseña, que se pide cada vez y no se guarda. Con uno instalado en el móvil, firma Android y la clave no sale de él. Las piezas
    compiladas (`cryptography` con su OpenSSL dentro) las hace `android/firma/compilar.sh`; pyHanko va como Python dentro del `.apk`.
  - **Imprimir** (`app/imprimir.py`, `PrintPanel.qml`): prepara en un PDF aparte las páginas que van al papel (unas, varias por cara o en folleto)
    y abre la pantalla de impresión de Android, donde se eligen la impresora, las copias y el color.
  - **Medir** (`app/medir.py`, `ScalePanel.qml`, `MeasuresPanel.qml`, `Loupe.qml`): distancias, recorridos y superficies en un plano,
    con los mismos cálculos y el mismo formato que en el ordenador (`app/core/measures.py`, `plan_lines.py`).
  - **Comparar** (`app/comparar.py`, `ComparePanel.qml`): qué se ha añadido, quitado o cambiado respecto a otra versión, en una lista y
    marcado en la página. **Archivos adjuntos** (`app/adjuntos.py`, `FilesPanel.qml`): sacar, meter y quitar los que lleva dentro.
  - **Preparar para enviar** (`app/enviar.py`, `SendPanel.qml`, con `prepare_send.py`, `compress.py` y `protection.py` del ordenador):
    trabaja sobre una copia en `enviar/`, que se borra al cerrar la ventana. La contraseña no se guarda en ningún sitio.
  - **Leer** (`app/leer.py`, con `read_aloud.py`, `speaking.py`, `word_count.py` y `layers.py` del ordenador): «Lectura» tiene el papel,
    leer en voz alta (marca la frase y la palabra; un toque lee desde ahí), ver solo el texto (`TextOnly.qml`) y el
    desplazamiento automático. Las voces son las del móvil (`app/voces.py` habla con la parte Java por archivos,
    como el resto): solo las que funcionan dentro, nunca las que mandan el texto fuera. Una llamada la para, y sigue donde iba.
    En el menú del documento, contar palabras y, si el PDF las tiene, las capas.
  - **Buscar y reemplazar** (`replace_text.py` del ordenador): el botón de las flechas cruzadas al buscar, o el menú del
    documento. «Este» cambia el resultado marcado y pasa al siguiente; «Todos», todos, y dice cuáles no se han podido.
  - La primera vez sale una bienvenida (`Documents.qml`, `greeting`): abrir un PDF o ver el de ejemplo.
  - **Idiomas** (`app/idioma.py`): español, inglés, catalán, euskera y gallego; el del móvil, u otro en «Aspecto». Los
    textos se escriben en español con `qsTr("…")`; tras añadir uno, `python herramientas/idiomas.py` y traducirlo en
    `app/idiomas/*.po` (las pruebas fallan si falta).
  - Al girar el móvil se sigue en el mismo sitio de la página (`held` en `Main.qml`). Atrás cierra siempre el panel de
    encima: un panel nuevo se añade a la lista `panels`. Los grandes van dentro de `Later { … }`: se crean al
    abrirlos por primera vez, para que un PDF se abra antes.
  - **No perder nada** (M.4), con las piezas del ordenador (`app/core/journal.py`, `saving.py`, `versions.py`): cada
    cambio se apunta al momento en el diario (`diario/` de la app), y una nota a medio escribir cada 2 s. Si Android
    cierra la app, o se abre otro PDF, al volver a abrir ese PDF vuelve todo, con un aviso. El PDF solo cambia con
    **Guardar** (arriba, solo cuando hay algo sin guardar): se escribe entero al lado y luego ocupa su sitio, y la
    primera vez de cada sesión se guarda una copia de cómo estaba (`versiones/`). Atrás con cambios pregunta: Guardar,
    No guardar (lo no guardado queda aparte unos días) o Cancelar, y luego sale (Python escribe `papiro-salir.txt` y la
    parte Java manda la app al fondo). Tocar el nombre del documento, arriba, abre su menú: Guardar, **Guardar una
    copia…** (con el selector de Android, también lo no guardado), **Compartir…** (la lista de apps de Android; la
    copia se deja en `compartir/` y la parte Java se la presta a la app elegida, solo para leerla), **Versiones anteriores** (volver a una; cómo está
    ahora se guarda también como versión) y **Cambios que no guardaste** (lo apartado con «No guardar» o al volver a
    una versión, para ponerlo otra vez). Ahí está también **Guardar solo mientras trabajo**, apagado de serie como en
    el ordenador: encendido, guarda tras 30 s sin cambios, al irse la app al fondo y con atrás (sin preguntar); nunca
    un PDF firmado.
- `papiro/`: el programa de ordenador ([Papiro-PDF](https://github.com/Lehendakari02/Papiro-PDF)) como submódulo de
  git, fijado en un commit. Su `app/core` (la lógica de PDF, sin Qt) se usa tal cual, sin copiarla al repositorio:
  `app/papiro_core.py` la deja importar y el `.apk` la lleva dentro. Para clonar: `git clone --recurse-submodules` (o
  `git submodule update --init`). Para usar una versión nueva del programa: `cd papiro && git checkout <commit>` y PR.
- En el ordenador se prueba con `python app/main.py [archivo.pdf]` (PySide6 6.12 y PyMuPDF 2.1).
- `pruebas/probar_gestos.py`: prueba los gestos en el ordenador con toques de verdad (pellizco con dos dedos, mover,
  doble toque) y la barra de abajo (buscar, índice, página, aspecto), y guarda capturas. `QT_QPA_PLATFORM=offscreen python pruebas/probar_gestos.py [carpeta]`.
  `pruebas/probar_lector.py`: lo demás del lector (contraseña, girar, enlaces, buscar, colores, atrás), con las
  piezas comunes de `pruebas/pantalla.py`. `probar_estudiar.py`, `probar_rellenar.py`, `probar_editar.py`,
  `probar_mover.py`, `probar_formas.py`, `probar_paginas.py`, `probar_leer.py` (con una voz fingida), `probar_escanear.py` (con una cámara fingida), `probar_reconocer.py`, `probar_tapar.py`, `probar_enviar.py`, `probar_formularios.py`, `probar_crear.py`, `probar_convertir.py`, `probar_comparar.py`, `probar_medir.py`, `probar_imprimir.py`, `probar_certificado.py`, `probar_version.py` (con un GitHub fingido), `probar_comentarios.py`, `probar_textos.py`, `probar_reemplazar.py` (con `parrafos.py`) `probar_objetos.py`, `probar_indice.py`, `probar_todos.py`, `probar_limpio.py` y `probar_idiomas.py`: lo suyo.
  `bash pruebas/todas.sh [carpeta]` las pasa todas en los cuatro tamaños, varias a la vez.
  `PAPIRO_PRUEBA_TAMANO=915x412` prueba otro tamaño de pantalla (GitHub la pasa también en 360x640, 915x412 y 800x1280).
- **Publicar una versión**: poner el número en `app/version.py` y crear en GitHub una Release con la etiqueta `v` + ese número. El mismo
  flujo hace los `.apk` (ya no de prueba), los firma con `android/firmar_apk.sh`, comprueba en el emulador que el firmado se instala y se
  abre (`android/probar_publicada.sh`) y los añade a la Release con su `SHA256SUMS.txt`. La clave
  sale de dos secretos del repositorio, `PAPIRO_ANDROID_CLAVE` (el archivo `.p12` en base64) y `PAPIRO_ANDROID_PALABRA` (su contraseña);
  con una clave que no tenga la huella de `android/huella-clave.txt` no firma nada. En cada PR se prueba con claves inventadas.
- `.github/workflows/motor-android.yml`, en cada PR:
  0. **Gestos en el ordenador**: `pruebas/todas.sh`, en dos máquinas: el móvil de pie, y tumbado con la tableta.
  1. **PyMuPDF para Android**, para `x86_64` (el emulador) y `arm64-v8a` (los móviles de verdad): compila PyMuPDF 2.1 (y MuPDF) para Android con cibuildwheel. Los apaños para que
     compile están comentados en el propio flujo y en `android/motor/`. La rueda se guarda en la caché de GitHub
     mientras no cambie `android/motor/` (ver su `LEEME.md`).
  2. **App de prueba, .apk**: monta el `.apk` con `pyside6-android-deploy` (ruedas de Qt para Android) y la receta
     propia `android/recetas/pymupdf`; `android/preparar_pyside.py` ajusta la herramienta. La receta
     `android/recetas/adelgazar` quita lo que la app no usa y `android/recetas/actividad` cambia la parte Java de la app:
     todas las teclas llegan a la app y recibe los PDF de otras apps (`android/abrir_pdf.xml` la pone en «Abrir con» y
     «Compartir») (la herramienta mete PySide6 entero dos veces); para usar
     otro módulo de QML o de Qt hay que añadirlo a sus listas. `android/peso_apk.sh` enseña qué pesa el `.apk`.
  3. **App de prueba en el emulador**: instala el `.apk` en un emulador de Android, abre el BOE de ejemplo, prueba el
     pellizco con dos dedos (escribiendo los toques en bruto directamente en la pantalla táctil del emulador con
     `android/toques.py`, porque `adb input` solo manda un dedo), mover, el doble toque, ocultar las barras y la barra de
     abajo (la app escribe en su registro dónde está cada botón, «Sitio NOMBRE X Y», y la prueba lo toca ahí), y saca capturas
     (`android/probar_en_emulador.sh`). Entero en Android 15, y en Android 10, el más antiguo, lo básico: abrir, leer, buscar y volver a la app. Las capturas van en base64 en el
     registro del trabajo, entre `=== screenshot NOMBRE ===` y `=== end NOMBRE ===`.

## Fallos conocidos (síntoma → causa → arreglo)

- La 0.9.0 firmada se cerraba al abrirla y la de prueba no → de una app que no es de prueba, Android solo instala las librerías que empiezan
  por «lib», y la herramienta de Qt llama a las suyas `QtCore.abi3.so` → `adelgazar` las llama `libQtCore.abi3.so`, y en cada PR se abre
  en el emulador un `.apk` hecho y firmado como los que se publican (`android/probar_publicada.sh`).
- En un PDF ya firmado, guardar dos veces (o compartir y luego guardar) perdía las notas del primer guardado → el motor da
  por guardado lo que ya escribió, y el móvil seguía con el mismo documento abierto → tras escribirlo se abre otra vez
  (`Reader._go_on`), como hace el ordenador.
- Atrás con un panel abierto mandaba la app al fondo → los paneles de Qt no se cierran solos con la tecla de Android →
  `goBack` cierra el de encima; todo panel nuevo va en `panels`.
- Al girar el móvil se saltaba a otra página → las páginas cambian de alto y la lista sigue a la misma altura → se
  apunta el sitio cada vez que se para y se vuelve a él.
- La prueba «un toque oculta las barras» falló al poner los enlaces → el índice de la primera página del BOE son enlaces
  → se toca en el margen.

- Android copiaba la carpeta de la app (documentos, diario, firma) a la cuenta de Google → las apps lo permiten de serie →
  `android.allow_backup` apagado en `android/preparar_pyside.py`; la prueba del emulador lo comprueba.
- «Laster-markak» y «Gorde berez lanean ari naizela» salían cortados en GitHub y no en el ordenador de pruebas → cada
  aparato tiene su letra y algunas son más anchas → la pestaña encoge la letra y el interruptor usa dos líneas. Para
  verlo aquí: `PAPIRO_PRUEBA_LETRA="DejaVu Sans" PAPIRO_PRUEBA_IDIOMAS=eu PAPIRO_PRUEBA_TAMANO=360x640`.
- En el emulador «un formulario se abre» fallaba y la app estaba bien → ese trabajo de GitHub bajaba el repositorio sin
  `papiro/`, donde está el formulario de ejemplo → `submodules: true` también en el trabajo `emulador`.
- Un texto que se escribe igual en otro idioma («Sepia») salía vacío → un traductor de Qt que devuelve "" dice «la
  traducción es vacía», no «no la tengo» → devuelve siempre el texto.
- Al abrir otro PDF se veían las páginas del anterior → Qt guarda las imágenes por su dirección para toda la app, y la
  dirección era la misma («página 1, claro, 1080 px») → la dirección lleva un número por documento (`reader.key`) y
  otro por cambio de la página (al marcar).
- Ampliar o alejar lejos del principio del documento saltaba varias páginas → el zoom escalaba la posición de todo el
  documento, pero la lista solo sabe dónde están las páginas cercanas → se mantiene el sitio dentro de la página que
  está bajo los dedos.
- Arrastrar un asa de la selección movía la página → la lista se quedaba con el dedo antes que el asa → el asa se queda
  con el dedo al tocarla (`TapHandler` que lo coge al pulsar).
- Un PDF recibido otra vez con el mismo nombre habría pisado la copia con lo guardado en ella → la parte Java lo copiaba
  directamente en `documentos/` → se copia aparte (`.llegando/`) y `app/documentos.py` decide su sitio.
- Tras responder «¿Guardar los cambios?», atrás ya no sacaba la app → Qt solo la saca con un atrás que nadie ha
  cogido, y en el emulador el atrás siguiente no le llegaba como libre (lo más probable: su parte Java se queda con el
  estado del atrás que se cogió para preguntar; sin confirmar) → al responder, la
  app sale sola: Python deja `papiro-salir.txt` y la parte Java (`android/recetas/actividad`) hace `moveTaskToBack`.
- Al abrir una nota por segunda vez lo escrito no llegaba → la ventana devolvía el foco al último botón pulsado en ella
  («Guardar») → los botones de la ventana no cogen el foco y el texto lo pide justo después de abrirse.

- Se pierde la primera letra que se escribe tras una pausa, sale «Click again to close the app» y el botón de volver no
  cierra la búsqueda → la actividad de python-for-android (arranque «qt») se queda con cualquier tecla que llegue tras
  dos segundos quietos → la receta `actividad` quita ese método al montar el `.apk`.
- «Abrir» enseña el selector de Android pero, al elegir, no pasa nada → la actividad de python-for-android guardaba el
  resultado para sus oyentes y no se lo daba a Qt → la receta `actividad` añade `super.onActivityResult`.
- Tras cerrar la búsqueda con el botón de volver, la app se iba al fondo → Qt manda la app al fondo
  (`moveTaskToBack`) si nadie se queda con la tecla, y al quitar el teclado con volver a veces nada tiene el foco →
  `BackKey` (en `app/main.py`) se queda con la pulsación y la suelta en la ventana siempre que haya algo que cerrar
  (`backCloses` en `Main.qml`).
- Al probar «Abrir con» desde el emulador, «has no access» o «Permission Denial» → la consola de `adb` no puede prestar
  una dirección `content://` a otra app (un gestor de archivos sí); un archivo que la consola deja en la carpeta de la
  app en la tarjeta tampoco es de la app (EACCES) → la prueba lo copia como la app (`run-as`) a su carpeta interna y
  manda un `file://`.
- El teclado del emulador abre «Try out your stylus» encima de la app → los toques en bruto le parecen un lápiz →
  `settings put secure stylus_handwriting_enabled 0` en la prueba.

- `FileNotFoundError: /system/bin/sh` al compilar → dentro de la compilación `sys.platform` es `android` y Python
  busca el shell de Android → enlace `/system/bin/sh` al shell del ordenador.
- `ld: target emulation unknown` en las fuentes de MuPDF (`ld -r -b binary`) → el `ld` del NDK (lld) necesita `-m`
  → el `ld` del NDK pasa a ser un envoltorio (y para PyMuPDF, que usa `$LD` como compilador, llama a clang++).
- `undefined symbol: __android_log_print` → MuPDF escribe en el registro de Android → `XLIBS=-llog`.
- Código C++ de MuPDF que no compila (`size_t` como `int`) → su generador solo apaña `size_t` en «Linux» →
  `state.py` trata Android como Linux.
- `unable to find library -lpthread/-lutil` y sin libpython → pipcl pregunta al Python del ordenador →
  `android/motor/python-config-android` (y `-lmupdf`, porque Android enlaza con `--no-undefined`).
- `auditwheel`: no encuentra `libmupdfcpp.so.28.6` → nombres con versión → `USE_SONAME=no`.
- La prueba de cibuildwheel en su emulador falla sin enseñar nada → no saca la salida de Python → se prueba dentro
  de la app.
- `sdkmanager not installed` / build-tools 38 rc → buildozer busca `tools/bin` y quiere actualizar → enlaces y
  `android.skip_update`.
- `LT_SYS_SYMBOL_USCORE` al compilar libffi → faltan autotools → `apt-get install libtool…`.
- El emulador no arranca («Not enough space») → el `.apk` deja el disco lleno → emulador en otra máquina.
- `libcrypto_python.so not found` al abrir la app → la rueda usa el OpenSSL del Python de cibuildwheel → la receta
  cambia el nombre a `libcrypto.so` (el OpenSSL 3 de python-for-android) con patchelf.
- Triángulos y huecos en las capturas → el modo `swiftshader` del emulador dibuja mal Qt Quick →
  `-gpu swangle_indirect`.
- El pellizco ampliaba hacia un lado y no alrededor de los dedos → los gestos puestos dentro de una `ListView` viven en su
  contenido, que se mueve, y `centroid.position` cambia al ampliar → usar `scenePosition` pasado a la lista.
- Buscar tras cambiar el texto encontraba lo de antes → buscaba en el archivo, no en lo abierto → con cambios de texto sin guardar
  busca en una copia de lo abierto (`_own_copy` en `app/main.py`).
- El editor de texto se cerraba de golpe al cancelar → un `QTextCursor` sobre nada tumba la app (no es un error de Python) y lo
  que sale de un `QQuickTextDocument` muere con él → se pide cada vez y no se toca si el editor ya se está cerrando.
- Tras un cambio, los marcos de los párrafos se quedaban viejos → QML atendía `pageChanged` antes que Python → señal propia
  (`stale`), que sale cuando lo viejo ya se ha olvidado.
- El `.apk` pesaba 187 MB → `pyside6-android-deploy` mete la rueda de PySide6 entera dos veces (todas las librerías de Qt
  en las librerías de la app y otra vez en el paquete de Python, con todos los módulos de QML y FFmpeg) → receta
  `adelgazar`.
- `sendevent: Permission denied` al mandar los dos dedos al emulador → el usuario `shell` no puede escribir en la
  pantalla táctil → `adb root` antes (las imágenes `google_apis` lo dejan).
- El doble toque a veces no salía en el emulador → cada `adb shell input tap` arranca un programa y entre los dos toques
  pasaba demasiado tiempo → toques escritos también con `sendevent`, en una sola orden.
- La primera página empezaba tapada por la barra de arriba → la altura de la barra de estado llega cuando la ventana ya
  está en pantalla y la lista no se mueve sola → volver al principio cuando llega.
- El registro del emulador se perdía (el sistema escribe mucho y el búfer es pequeño) → se guarda entero desde el
  principio con `adb logcat` en segundo plano.
- En el emulador falla casi todo desde un punto, con capturas que se ven bien, y tarda el doble → el emulador se quedó sin
  conexión un segundo («device offline») y se cortó el registro que lee la prueba → el registro se vuelve a enganchar solo; tope
  de 40 minutos. El aviso «Pixel Launcher isn't responding», que se comía el primer toque, se quita antes de empezar.
- Una forma empezaba más allá de donde se ponía el dedo → `DragHandler` avisa cuando el dedo ya se ha movido → se empieza en
  `scenePressPosition`. Y un toque sin moverse no lo ve: lo recoge el `TapHandler` de las páginas (`inkLayer.touched`).
- Los avisos de abajo se comían el toque en lo que tapaban → sin botón, dejan pasar el dedo (`enabled: undoable`).
- Los dos dedos escritos con `sendevent` no hacían nada → la pantalla táctil del emulador mide la presión y Android toma un
  toque sin presión por un dedo en el aire → mandar también `ABS_MT_PRESSURE`.
- El doble toque y, a veces, el pellizco no salían en el emulador con `sendevent` → arranca un programa por cada dato
  del toque y en el emulador lento de GitHub los toques llegaban demasiado separados → `android/toques.py` escribe los
  toques en bruto y se mandan con `cat` (el doble toque, de una sola vez).
- Los gestos fallaban a ratos en el emulador → la pantalla preguntaba a Python el tamaño de cada página mientras Python
  dibujaba otra (solo puede hacer una cosa a la vez) y se quedaba esperando → tamaños y número de páginas se piden una
  sola vez al abrir.
- A veces la app se cerraba sola al abrirla, sin error en Python (`SIGSEGV` en `QJniEnvironment::getJniEnv`, desde el
  `JNI_OnLoad` de QtQuick) → `pyside6-android-deploy` guarda en un conjunto las librerías que Android carga al empezar y
  su orden sale al azar en cada `.apk`; si QtQuick va antes que QtCore, se rompe → `preparar_pyside.py` las ordena,
  QtCore primero.
- Un doble toque también ocultaba las barras → Qt avisa del primer toque de un doble toque como toque suelto → el toque
  suelto espera el tiempo de un doble toque antes de contar.
- `Received status code 429 from server: Too Many Requests` al crear el `.apk` → Maven Central limita a las máquinas de
  GitHub → las piezas de Gradle se guardan en la caché de GitHub; si aun así pasa, volver a lanzar el trabajo.
