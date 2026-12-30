# Motor (PyMuPDF) para Android

El trabajo «PyMuPDF para Android» guarda la rueda compilada en la caché de GitHub. La clave sale de los archivos de
esta carpeta: si cambia cómo se compila el motor (pasos del flujo, versiones), cambia también la línea de abajo para
que se vuelva a compilar.

Receta: PyMuPDF 2.1, MuPDF 1.28.6, Python 3.14, cibuildwheel 4.3.5, con Tesseract y Leptonica (los de MuPDF; la app los
usa por su interfaz de C, ver `app/leer_letras.py`), USE_SONAME=no.
