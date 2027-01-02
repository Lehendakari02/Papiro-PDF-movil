"""Teaches pyside6-android-deploy about Papiro's extra pieces.

The tool writes buildozer.spec itself and runs buildozer at once, with no
place for other packages. This adds, in the installed tool:
- our recipes next to its PySide6 recipes: pymupdf (the PDF engine), firma
  (what signing with a certificate needs compiled), traducir (its engine),
  adelgazar (takes out what the app does not use) and actividad (every key,
  Back included, goes to the app; PDF from other apps are received), in the
  requirements;
- the app in the "Abrir con" and "Compartir" lists for PDF
  (android/abrir_pdf.xml) and a single copy of it running (singleTask);
- the Qt libraries the app loads at start in a fixed order, Core first: the
  tool takes them from a set (random order) and Android crashes when QtQuick
  loads before QtCore (QJniEnvironment::getJniEnv in JNI_OnLoad); and the
  list in PAPIRO_QT_LIBS for adelgazar;
- .pdf (the sample document), .po (the languages), .traineddata (to read scans) and .qmlc (the screens already
  compiled: the workflow makes them) among the files copied into the app;
- the version of the app (app/version.py) and its two permissions;
- the name on the phone, "Papiro PDF" (the tool would show the --name,
  PapiroPDF, which also makes the package and must not change), and the
  program's own icon instead of Python's;
- no SDK updates: the workflow installs what is needed (buildozer would
  otherwise try to fetch the newest build-tools, even a test one).
Run once after `pip install PySide6`.
"""

import sys
from pathlib import Path

import PySide6

RECIPES = Path(__file__).resolve().parent / "recetas"
ICON = Path(__file__).resolve().parent / "icono.png"  # the desktop program's (papiro/packaging/papiro-pdf.ico)
INTENTS = Path(__file__).resolve().parent / "abrir_pdf.xml"

tool = Path(PySide6.__file__).parent / "scripts" / "deploy_lib" / "android" / "buildozer.py"
text = tool.read_text(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from version import VERSION, code  # noqa: E402

changes = {
    # Internet: only to ask GitHub for a new version and for the time of a
    # signature. And to open Android's installing screen with that version.
    '        permissions = ", ".join(permissions)\n':
        '        permissions = ", ".join(sorted({*permissions, "android.permission.INTERNET",\n'
        '                                        "android.permission.REQUEST_INSTALL_PACKAGES"}\n'
        # Qt asks for it by custom; Papiro reads and keeps files through Android's own screens.
        '                                       - {"android.permission.WRITE_EXTERNAL_STORAGE"}))\n'
        f'        self.set_value("app", "version", "{VERSION}", raise_warning=False)\n'
        '        self.set_value("app", "android.release_artifact", "apk", raise_warning=False)\n'
        f'        self.set_value("app", "android.numeric_version", "{code()}", raise_warning=False)\n',
    # What is published is not a test build (PAPIRO_MODO=release).
    '"buildozer", "android", mode]': '"buildozer", "android", os.environ.get("PAPIRO_MODO") or mode]',
    '"python3,shiboken6,PySide6"': '"python3,shiboken6,PySide6,pymupdf,firma,traducir,adelgazar,actividad"',
    '        modules = ",".join(qt_libs_modules)\n':
        '        order = ["Core", "Gui", "Network", "OpenGL", "Qml", "QmlModels", "Quick"]\n'
        '        qt_libs_modules = sorted(qt_libs_modules,\n'
        '                                 key=lambda m: order.index(m) if m in order else len(order))\n'
        '        modules = ",".join(qt_libs_modules)\n'
        '        os.environ["PAPIRO_QT_LIBS"] = modules\n',
    'f"{include_exts},qml,js"': 'f"{include_exts},qml,qmlc,js,pdf,po,traineddata"\n'
        '        self.set_value("app", "android.skip_update", "True", raise_warning=False)\n'
        f'        self.set_value("app", "android.manifest.intent_filters", {str(INTENTS)!r}, raise_warning=False)\n'
        '        self.set_value("app", "android.manifest.launch_mode", "singleTask", raise_warning=False)\n'
        # Nothing leaves the phone: without this, Android copies the app's folder
        # (the PDF, the journal, the signature) to the person's Google account.
        '        self.set_value("app", "android.allow_backup", "False", raise_warning=False)\n'
        '        self.set_value("app", "android.accept_sdk_license", "True", raise_warning=False)',
    "        self.set_value('app', \"p4a.local_recipes\", str(pysidedeploy_config.recipe_dir))\n":
        "        self.set_value('app', \"p4a.local_recipes\", str(pysidedeploy_config.recipe_dir))\n"
        "        import shutil\n"
        f"        shutil.copytree({str(RECIPES)!r}, pysidedeploy_config.recipe_dir,"
        " dirs_exist_ok=True)\n",
    '        self.set_value("app", "icon.filename", pysidedeploy_config.icon)\n':
        f'        self.set_value("app", "icon.filename", {str(ICON)!r})\n'
        '        self.set_value("app", "title", "Papiro PDF")\n',
}
for old, new in changes.items():
    if old not in text:
        sys.exit(f"pyside6-android-deploy changed: {old!r} not found in {tool}")
    text = text.replace(old, new, 1)
tool.write_text(text, encoding="utf-8")

# Android 10 at least. The tool says 9 (API 28), but its own libshiboken6.so
# does not load there ("unknown reloc type": threads' variables as Android
# knows them since API 29), and the app closed as soon as it was opened.
levels = tool.with_name("android_utilities.py")
text = levels.read_text(encoding="utf-8")
old = 'MIN_ANDROID_API_LEVEL = "28"'
if old not in text:
    sys.exit(f"pyside6-android-deploy changed: {old!r} not found in {levels}")
levels.write_text(text.replace(old, 'MIN_ANDROID_API_LEVEL = "29"', 1), encoding="utf-8")
print(f"Ajustado {tool}")
