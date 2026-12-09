"""python-for-android recipe: puts our PyMuPDF wheel for Android in the app.

The wheel is built by the "PyMuPDF para Android" job (cibuildwheel); its
path comes in PAPIRO_PYMUPDF_WHEEL. Same idea as PySide6's own recipe.
"""

import os
import shutil
import subprocess
import zipfile
from pathlib import Path

from pythonforandroid.logger import info
from pythonforandroid.recipe import PythonRecipe


# Headers and static library for building against MuPDF: not needed on a phone.
SKIP = ("pymupdf/mupdf-devel/",)


# The wheel was linked against the OpenSSL of cibuildwheel's Android Python,
# called libcrypto_python.so; in the app the OpenSSL that python-for-android
# builds (3.x as well) is called libcrypto.so.
OPENSSL_NAMES = {"libcrypto_python.so": "libcrypto.so", "libssl_python.so": "libssl.so"}


class PyMuPDFRecipe(PythonRecipe):
    version = "2.1"
    depends = ["openssl"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def build_arch(self, arch):
        wheel = Path(os.environ["PAPIRO_PYMUPDF_WHEEL"])
        target = Path(self.ctx.get_python_install_dir(arch.arch)).resolve()
        info(f"Installing {wheel.name} into {target}")
        with zipfile.ZipFile(wheel) as archive:
            for member in archive.infolist():
                if member.filename.startswith(SKIP):
                    continue
                path = (target / member.filename).resolve()
                if not path.is_relative_to(target):
                    raise RuntimeError(f"Refusing to extract {member.filename}")
                archive.extract(member, target)
        patchelf = shutil.which("patchelf")
        for library in (target / "pymupdf").glob("*.so"):
            needed = subprocess.run([patchelf, "--print-needed", library], check=True,
                                    capture_output=True, text=True).stdout.split()
            for old, new in OPENSSL_NAMES.items():
                if old in needed:
                    info(f"{library.name}: {old} -> {new}")
                    subprocess.run([patchelf, "--replace-needed", old, new, library], check=True)


recipe = PyMuPDFRecipe()
