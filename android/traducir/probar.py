"""The engine of «Traducir», with a real model of Papiro's page.

    bash android/traducir/compilar.sh pc /tmp/pc
    python android/traducir/probar.py /tmp/pc/libpapiro_traducir.so [folder for the model]
"""

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["PAPIRO_TRADUCIR"] = str(Path(sys.argv[1]).resolve())
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))

import papiro_core  # noqa: E402, F401  (makes ``app.core`` of the desktop program importable)
import traducir  # noqa: E402
from app.core import translation  # noqa: E402

TEXT = ("The tenant shall pay the rent in advance on the first day of every month. "
        "Photosynthesis is the process by which plants turn light into chemical energy.\nArticle 12: Amendments.")
EXPECTED = ("inquilino", "alquiler", "fotosíntesis", "Artículo 12: Enmiendas.")

folder = Path(sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp())
for model in translation.missing_models(folder, translation.route("en", "es")):
    translation.download(folder, model)
started = time.perf_counter()
said = translation.Translator(folder, traducir.Engine).translate(TEXT, "en", "es")
print(f"{said}\n{time.perf_counter() - started:.2f} s")
missing = [word for word in EXPECTED if word not in said]
try:
    traducir.Engine(folder / "no-esta")
except translation.TranslationError as error:
    print(f"Sin modelo, lo dice: {error}")
else:
    missing.append("un aviso cuando no hay modelo")
if missing:
    sys.exit(f"Falta: {missing}")
