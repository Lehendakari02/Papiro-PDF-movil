"""python-for-android recipe: takes out of the app what it does not use.

pyside6-android-deploy puts the whole PySide6 wheel in the app twice: every
Qt library goes into the app's libraries and, again, inside the Python
bundle (with all of Qt's QML modules, plugins, headers and tools). This runs
after the PySide6 and PyMuPDF recipes and, before the app is packed:
- in the Python bundle, deletes the second copy of Qt's libraries, the
  Python modules and QML modules the app does not import, and what is only
  for building (headers, type descriptions...); strips the libraries;
- also there, Qt's own .qml files: its libraries carry them inside, compiled,
  and use those ("prefer" in each qmldir). Hundreds of small files fewer to
  unpack the first time the app starts;
- in the app's libraries, keeps only the Qt libraries that something kept
  needs (followed through each library's NEEDED list);
- also there, names «libQtCore.abi3.so» what the tool names «QtCore.abi3.so»:
  of an app that is not a test one, Android only puts in the phone the
  libraries that begin with «lib», and the app closed on opening.
Keeping a QML module or Qt piece = adding it to the lists below.
"""

import os
import shlex
import shutil
import subprocess
from pathlib import Path

from pythonforandroid.logger import info
from pythonforandroid.recipe import PythonRecipe

# QML modules the screen imports (and what they import), by folder of Qt/qml.
QML_KEEP = {"QML", "QtQml", "QtQuick"}
# Inside QtQuick: what the app does not use.
QTQUICK_DROP = {
    "Particles", "VirtualKeyboard", "Pdf", "Scene2D", "Scene3D", "Timeline",
    "LocalStorage", "NativeStyle", "VectorImage", "Studio", "tooling", "Shapes/DesignHelpers",
}
# Inside QtQml: what the app does not use.
QTQML_DROP = {"StateMachine", "XmlListModel"}
# Controls styles: Material (Android's) and Basic (what the others build on).
STYLES_DROP = {"Fusion", "Imagine", "Universal", "FluentWinUI3", "iOS", "macOS", "Windows"}
# Qt plugins. On Android Qt looks for them only among the app's libraries,
# and the deploy tool leaves those that read pictures in the Python bundle:
# without this, no photo (JPEG) could be seen. The rest go.
PICTURES = ("qjpeg", "qwebp", "qgif")
# Only for building against Qt.
PYSIDE_DROP = ("include", "typesystems", "glue", "scripts", "doc", "examples",
               "Qt/lib", "Qt/modules", "Qt/metatypes", "Qt/mkspecs", "Qt/libexec", "Qt/sbom")
# Qt's own translations: only the app's languages.
LANGUAGES = ("es", "en", "ca", "eu", "gl")


def size(path):
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def needed(library):
    out = subprocess.run([shutil.which("patchelf"), "--print-needed", library],
                         capture_output=True, text=True)
    return out.stdout.split() if out.returncode == 0 else []


class ThinRecipe(PythonRecipe):
    version = "4"
    depends = ["PySide6", "pymupdf"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def drop_inside(self, folder, drop):
        """What a QML module's library carries inside, up to the next module."""
        for path in list(folder.iterdir()):
            if path.is_dir():
                if not (path / "qmldir").exists():
                    self.drop_inside(path, drop)
            elif path.suffix in (".qml", ".js", ".mjs", ".png"):
                drop(path)

    def build_arch(self, arch):
        site = Path(self.ctx.get_python_install_dir(arch.arch)).resolve()
        libs = Path(self.ctx.get_libs_dir(arch.arch)).resolve()
        pyside = site / "PySide6"
        removed = 0

        def drop(path):
            nonlocal removed
            if path.exists():
                removed += size(path)
                shutil.rmtree(path) if path.is_dir() else path.unlink()

        before_bundle, before_libs = size(site), size(libs)
        qt_lib_names = {f.name for f in (pyside / "Qt" / "lib").glob("*.so")}

        # Python modules: the ones the deploy tool found (it copies them to libs).
        modules = {f.name for f in libs.glob("Qt*.abi3.so")}
        for module in pyside.glob("Qt*.abi3.so"):
            if module.name not in modules:
                drop(module)
        for stub in pyside.rglob("*.pyi"):
            drop(stub)
        for part in PYSIDE_DROP:
            drop(pyside / part)
        drop(site / "shiboken6" / "include")

        qml = pyside / "Qt" / "qml"
        for folder in qml.iterdir():
            if folder.is_dir() and folder.name not in QML_KEEP:
                drop(folder)
        for name in QTQUICK_DROP:
            drop(qml / "QtQuick" / name)
        for name in QTQML_DROP:
            drop(qml / "QtQml" / name)
        for name in STYLES_DROP:
            drop(qml / "QtQuick" / "Controls" / name)
        for pattern in ("*.qmltypes", "*.metainfo", "designer"):
            for path in list(qml.rglob(pattern)):
                drop(path)
        for qmldir in list(qml.rglob("qmldir")):
            if "\nprefer :/" in qmldir.read_text(encoding="utf-8"):
                self.drop_inside(qmldir.parent, drop)
        for name in PICTURES:
            plugin = f"libplugins_imageformats_{name}_{arch.arch}.so"
            shutil.copy2(pyside / "Qt" / "plugins" / "imageformats" / plugin, libs / plugin)
            subprocess.run(shlex.split(arch.get_env()["STRIP"]) + [str(libs / plugin)], check=False)
        drop(pyside / "Qt" / "plugins")
        for file in (pyside / "Qt" / "translations").glob("*.qm"):
            if not any(f"_{lang}." in file.name or f"_{lang}_" in file.name for lang in LANGUAGES):
                drop(file)
        info(f"Adelgazar: {removed / 1e6:.1f} MB fuera del paquete de Python")

        # Strip what python-for-android leaves unstripped (site-packages).
        strip = shlex.split(arch.get_env()["STRIP"])
        for library in site.rglob("*.so"):
            subprocess.run(strip + [str(library)], check=False)

        # App libraries: keep the Qt ones reachable from what stays.
        roots = [f for f in site.rglob("*.so")]
        roots += [f for f in libs.glob("*.so") if f.name not in qt_lib_names
                  or f.name.startswith("libplugins_")]
        qt_libs = os.environ.get("PAPIRO_QT_LIBS", "")  # deploy's --qt-libs, eagerly loaded
        roots += [libs / f"libQt6{name}_{arch.arch}.so" for name in qt_libs.split(",") if name]
        keep, todo = set(), [r for r in roots if r.exists()]
        while todo:
            library = todo.pop()
            for name in needed(library):
                if name not in keep and (libs / name).exists():
                    keep.add(name)
                    todo.append(libs / name)
        for library in libs.glob("*.so"):
            if library.name in qt_lib_names and library.name not in keep \
                    and not library.name.startswith("libplugins_"):
                drop(library)
        for library in libs.glob("Qt*.abi3.so"):
            library.rename(libs / f"lib{library.name}")
        names = Path(self.ctx.bootstrap.build_dir, "templates", "libs.tmpl.xml")
        text, old = names.read_text(encoding="utf-8"), "{{ arch }};Qt{{ qt_lib }}.abi3.so"
        if text.count(old) != 1:
            raise RuntimeError(f"python-for-android changed: {old} not found once in {names}")
        names.unlink()  # it may be a link to python-for-android's own copy
        names.write_text(text.replace(old, "{{ arch }};libQt{{ qt_lib }}.abi3.so"), encoding="utf-8")
        info(f"Adelgazar: paquete de Python {before_bundle / 1e6:.0f} -> {size(site) / 1e6:.0f} MB; "
             f"librerías {before_libs / 1e6:.0f} -> {size(libs) / 1e6:.0f} MB")
        info("Adelgazar: librerías de Qt que quedan: " + ", ".join(sorted(keep)))


recipe = ThinRecipe()
