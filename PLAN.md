# Plan de Papiro PDF para móvil

| Tarea | Qué | Estado |
|---|---|---|
| M.0 | Prueba de concepto: PyMuPDF compilado para Android abre el BOE en el emulador; app mínima con PySide6; medir peso y arranque | ✅ Hecho (09/12/2026, PR 1) |
| M.1 | Repositorio y `.apk` firmado en cada PR | 🔶 `.apk` para móviles reales (arm64) y adelgazado (PR 3); falta la firma propia |
| M.2 | Leer (gestos: un dedo mueve, dos dedos amplían, doble toque, inercia) | 🔶 Ampliar por trozos, barras del sistema y gestos probados en el emulador (PR 3) |
| M.3 | Anotar con el dedo y el lápiz | ⏳ |
| M.4 | No perder nada (diario, guardar seguro, versiones) | ⏳ |
| M.5 | Estudiar (repaso, marcadores, ir a artículo) | ⏳ |
| M.6 | Rellenar y firmar | ⏳ |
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
