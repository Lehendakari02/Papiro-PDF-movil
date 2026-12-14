"""python-for-android recipe: every key goes to the app.

The Qt bootstrap's PythonActivity takes any key (not only Back) that comes
after two quiet seconds, shows "Click again to close the app" in English and
drops it. So the first letter typed after a pause was lost, and Android's
Back button never reached the app the first time (it must close the search
before it closes the app). This takes that method out of the activity, in
the copy of the bootstrap that goes into the app, before it is packed: keys
go to Qt, as in any Qt app.
"""

import re
from pathlib import Path

from pythonforandroid.logger import info
from pythonforandroid.recipe import PythonRecipe

DOUBLE_BACK = re.compile(
    r"\n    long lastBackClick = SystemClock\.elapsedRealtime\(\);\n.*?"
    r"return super\.onKeyDown\(keyCode, event\);\n    }\n", re.S)


class KeysRecipe(PythonRecipe):
    version = "1"
    depends = ["PySide6"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def build_arch(self, arch):
        activity = Path(self.ctx.bootstrap.build_dir, "src", "main", "java", "org", "kivy",
                        "android", "PythonActivity.java")
        text = activity.read_text(encoding="utf-8")
        text, found = DOUBLE_BACK.subn("\n", text)
        if found != 1:
            raise RuntimeError(f"PythonActivity.java changed: no «Click again» in {activity}")
        activity.unlink()  # it may be a link to python-for-android's own copy
        activity.write_text(text, encoding="utf-8")
        info("Teclas: PythonActivity ya no se queda con las teclas")


recipe = KeysRecipe()
