"""Teaches pyside6-android-deploy about Papiro's extra pieces.

The tool writes buildozer.spec itself and runs buildozer at once, with no
place for other packages. This adds, in the installed tool:
- our recipes next to its PySide6 recipes: pymupdf (the PDF engine),
  adelgazar (takes out what the app does not use) and teclas (every key,
  Back included, goes to the app), in the requirements;
- the Qt libraries the app loads at start in a fixed order, Core first: the
  tool takes them from a set (random order) and Android crashes when QtQuick
  loads before QtCore (QJniEnvironment::getJniEnv in JNI_OnLoad); and the
  list in PAPIRO_QT_LIBS for adelgazar;
- .pdf among the files copied into the app (the sample document);
- no SDK updates: the workflow installs what is needed (buildozer would
  otherwise try to fetch the newest build-tools, even a test one).
Run once after `pip install PySide6`.
"""

import sys
from pathlib import Path

import PySide6

RECIPES = Path(__file__).resolve().parent / "recetas"

tool = Path(PySide6.__file__).parent / "scripts" / "deploy_lib" / "android" / "buildozer.py"
text = tool.read_text(encoding="utf-8")
changes = {
    '"python3,shiboken6,PySide6"': '"python3,shiboken6,PySide6,pymupdf,adelgazar,teclas"',
    '        modules = ",".join(qt_libs_modules)\n':
        '        order = ["Core", "Gui", "Network", "OpenGL", "Qml", "QmlModels", "Quick"]\n'
        '        qt_libs_modules = sorted(qt_libs_modules,\n'
        '                                 key=lambda m: order.index(m) if m in order else len(order))\n'
        '        modules = ",".join(qt_libs_modules)\n'
        '        os.environ["PAPIRO_QT_LIBS"] = modules\n',
    'f"{include_exts},qml,js"': 'f"{include_exts},qml,js,pdf"\n'
        '        self.set_value("app", "android.skip_update", "True", raise_warning=False)\n'
        '        self.set_value("app", "android.accept_sdk_license", "True", raise_warning=False)',
    "        self.set_value('app', \"p4a.local_recipes\", str(pysidedeploy_config.recipe_dir))\n":
        "        self.set_value('app', \"p4a.local_recipes\", str(pysidedeploy_config.recipe_dir))\n"
        "        import shutil\n"
        f"        shutil.copytree({str(RECIPES)!r}, pysidedeploy_config.recipe_dir,"
        " dirs_exist_ok=True)\n",
}
for old, new in changes.items():
    if old not in text:
        sys.exit(f"pyside6-android-deploy changed: {old!r} not found in {tool}")
    text = text.replace(old, new, 1)
tool.write_text(text, encoding="utf-8")
print(f"Ajustado {tool}")
