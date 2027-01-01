# Pendientes

- Reparto (Julen, 29-dic; `PLAN.md`, «Cómo se reparte»): falta la clave. La crea Julen en su ordenador, la guarda en Bitwarden y pone los
  dos secretos en GitHub (README, «Publicar una versión»); su huella, que es pública, va en `android/huella-clave.txt`. Después, un ensayo
  con una Release marcada como «pre-release» (la app no avisa de esas) antes de la 1.0.0.
- Arranque (emulador, 1-ene): 7,7-9,8 s la primera vez y 3,3 s las siguientes. Falta medirlo en un móvil de verdad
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
  ordenador pone Windows. El DNIe
  por NFC no está hecho: habría que hablar con la tarjeta directamente; mirar si compensa.
- M.3, lo que falta: la ronda de pulido con el dedo en un móvil de verdad.
- M.4, lo que falta: guardar también en el archivo de la otra app (pedir permiso de escritura), si hace falta: hoy
  se guarda en la copia de Papiro y se saca con «Guardar una copia» o «Compartir».
- Rapidez (requisito de Papiro-PDF, 18-dic): las cifras están en `PLAN.md`; falta medirlas en un Android modesto de verdad.
- Probar en móviles de verdad de varios tamaños (el ordenador ya prueba 360x640, 915x412 y 800x1280 en cada PR).
- Lo que falta de Papiro 1.4.0, por orden: `PLAN.md`, «Comparado con la 1.4.0».
- Traducir: medir en un móvil modesto cuánto tarda una página y cuánta memoria pide (en el ordenador que compila, 16 frases en menos de 1 segundo).
