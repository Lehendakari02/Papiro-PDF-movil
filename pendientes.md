# Pendientes

- Reparto (Julen, 29-dic; decisiones en `PLAN.md`, «Cómo se reparte»): firmar siempre con la misma clave (la crea Julen y
  la guarda en Bitwarden; GitHub la usa como secreto), publicar el `.apk` en las Releases de este repositorio y avisar
  de versión nueva desde la app.
- Arranque (emulador, 25-dic): 7,7 s la primera vez (13,4 antes de la PR 18) y unos 4 s las siguientes. Bajar las siguientes
  (el emulador dice por pasos en qué se va: «Pasos del arranque»).
- Seguir adelgazando: las fuentes de reserva de MuPDF (chino, japonés, coreano…) son buena parte de `libmupdf.so` (32 MB). Quitarlas
  cambia lo que se ve en PDF sin fuentes incluidas en esas escrituras: decisión de Julen (igual en el ordenador).
- Quitar los complementos de imágenes de Qt que no se usan (el de JPEG sí: «Imagen» lo necesita): arrastran QtPdf y QtSvg, unos 3 MB. Una
  prueba sin ellos falló, pero seguramente fue el cierre por el orden de carga (ver «Fallos conocidos»): repetirla.
- «Imagen» con una foto HEIC (la convierte Android, en Java): comprobarlo en el emulador o en un móvil de verdad.
- Probar en un móvil de verdad.
- Leer en voz alta con la pantalla apagada o en otra app: Android la para. Hace falta un servicio en primer plano.
- Firma con certificado, lo que falta: probarla con el certificado de verdad de Julen (archivo y el instalado en el móvil) y pasar una
  copia por VALIDe y Adobe; las raíces que Android no trae (la del DNIe) y los intermedios que un PDF no lleva dentro, que en el
  ordenador pone Windows; firmar varios documentos de una vez. El DNIe
  por NFC no está hecho: habría que hablar con la tarjeta directamente; mirar si compensa.
- M.3, lo que falta: la ronda de pulido con el dedo en un móvil de verdad.
- M.4, lo que falta: guardar también en el archivo de la otra app (pedir permiso de escritura), si hace falta: hoy
  se guarda en la copia de Papiro y se saca con «Guardar una copia» o «Compartir».
- Rapidez en móviles modestos (requisito de Papiro-PDF, 18-dic): fijar cifras (abrir la app, abrir un PDF de cientos
  de páginas y uno escaneado, pasar páginas) y medirlas en un Android modesto.
- Probar en móviles de verdad de varios tamaños (el ordenador ya prueba 360x640, 915x412 y 800x1280 en cada PR).
- Lo que falta de Papiro 1.4.0, por orden: `PLAN.md`, «Comparado con la 1.4.0».
