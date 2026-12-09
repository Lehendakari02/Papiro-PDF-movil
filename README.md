# Papiro PDF para móvil

La app de Android (y, más adelante, iPhone) de [Papiro PDF](https://github.com/Lehendakari02/Papiro-PDF): leer,
estudiar, rellenar y firmar PDF sin cuentas, sin nube y sin anuncios. Software libre (AGPL-3.0).

Estado: prueba de concepto (M.0). El motor de PDF (PyMuPDF) ya funciona en Android y la app abre un PDF en el
emulador.

## Cómo funciona

- `app/`: la app. `main.py` (Python) abre el PDF con PyMuPDF y le pasa las páginas dibujadas a la pantalla, que está
  hecha con Qt Quick (`app/qml/`), pensada para el dedo.
- En el ordenador se prueba con `python app/main.py [archivo.pdf]` (PySide6 6.12 y PyMuPDF 2.1).
- `.github/workflows/motor-android.yml`, en cada PR:
  1. **PyMuPDF para Android**: compila PyMuPDF 2.1 (y MuPDF) para Android con cibuildwheel. Los apaños para que
     compile están comentados en el propio flujo y en `android/motor/`. La rueda se guarda en la caché de GitHub
     mientras no cambie `android/motor/` (ver su `LEEME.md`).
  2. **App de prueba, .apk**: monta el `.apk` con `pyside6-android-deploy` (ruedas de Qt para Android) y la receta
     propia `android/recetas/pymupdf`; `android/preparar_pyside.py` ajusta la herramienta.
  3. **App de prueba en el emulador**: instala el `.apk` en un emulador de Android, abre el BOE de ejemplo, prueba el
     doble toque y deslizar, y saca capturas (`android/probar_en_emulador.sh`). Las capturas van en base64 en el
     registro del trabajo, entre `=== screenshot NOMBRE ===` y `=== end NOMBRE ===`.
