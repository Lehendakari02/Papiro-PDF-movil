# Plan de Papiro PDF para móvil

| Tarea | Qué | Estado |
|---|---|---|
| M.0 | Prueba de concepto: PyMuPDF compilado para Android abre el BOE en el emulador; app mínima con PySide6; medir peso y arranque | ✅ Hecho (09/12/2026, PR 1) |
| M.1 | Repositorio y `.apk` firmado en cada PR | ⏳ |
| M.2 | Leer (gestos: un dedo mueve, dos dedos amplían, doble toque, inercia) | ⏳ |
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
