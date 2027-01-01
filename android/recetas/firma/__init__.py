"""python-for-android recipe: the compiled pieces of «Firmar con certificado».

cryptography and the backend of cffi, built by the job "Piezas de la firma"
(android/firma/compilar.sh), with their own OpenSSL and libffi inside. Their
folder comes in PAPIRO_FIRMA_WHEELS. The rest (pyHanko) is Python alone and
goes with the app's own code (see motor-android.yml).
"""

import os
import zipfile
from pathlib import Path

from pythonforandroid.logger import info
from pythonforandroid.recipe import PythonRecipe


class SigningRecipe(PythonRecipe):
    version = "51.0.1"
    depends = ["python3"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def build_arch(self, arch):
        target = Path(self.ctx.get_python_install_dir(arch.arch)).resolve()
        wheels = sorted(Path(os.environ["PAPIRO_FIRMA_WHEELS"]).glob("*.whl"))
        if len(wheels) != 2:
            raise RuntimeError(f"Se esperaban cryptography y cffi: {wheels}")
        for wheel in wheels:
            info(f"Installing {wheel.name} into {target}")
            with zipfile.ZipFile(wheel) as archive:
                for member in archive.infolist():
                    # Of cffi, only what cryptography loads.
                    if not member.filename.startswith(("cryptography/", "_cffi_backend")):
                        continue
                    path = (target / member.filename).resolve()
                    if not path.is_relative_to(target):
                        raise RuntimeError(f"Refusing to extract {member.filename}")
                    archive.extract(member, target)


recipe = SigningRecipe()
