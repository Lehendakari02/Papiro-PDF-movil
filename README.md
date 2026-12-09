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

## Fallos conocidos (síntoma → causa → arreglo)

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
