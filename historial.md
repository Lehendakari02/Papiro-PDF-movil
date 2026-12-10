# Historial

Una línea por PR.

- PR 1 (9-dic-2026): M.0, prueba de concepto. PyMuPDF compilado para Android, `.apk` con PySide6 y lector mínimo
  para el dedo que abre el BOE en el emulador.
- PR 2 (9-dic-2026): fallos conocidos de M.0 en el README; las notas (`*.md`) ya no lanzan la prueba de Android.
- PR 3 (9-dic-2026): M.1 y M.2, primera parte. Se compila para móviles reales (arm64), el `.apk` adelgaza de 187 a unos
  60 MB, al ampliar solo se dibuja el trozo que se ve, la barra de arriba llega bajo la de estado y los gestos (pellizco
  con dos dedos incluido) se prueban en el ordenador y en el emulador con capturas.
