"""python-for-android recipe: the engine of «Traducir».

One library of ours with CTranslate2 and SentencePiece inside, built by the job
"Motor de traducir" (android/traducir/compilar.sh). Its folder comes in
PAPIRO_TRADUCIR_LIB. It goes with Python's packages: app/traducir.py looks
for it there and calls it with ctypes.
"""

import os
import shutil
from pathlib import Path

from pythonforandroid.logger import info
from pythonforandroid.recipe import PythonRecipe


class TranslatingRecipe(PythonRecipe):
    version = "1"
    depends = ["python3"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def build_arch(self, arch):
        target = Path(self.ctx.get_python_install_dir(arch.arch)).resolve()
        library = Path(os.environ["PAPIRO_TRADUCIR_LIB"]) / "libpapiro_traducir.so"
        info(f"Installing {library} into {target}")
        shutil.copy(library, target)


recipe = TranslatingRecipe()
