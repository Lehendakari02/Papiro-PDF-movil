"""Makes the PDF logic of the desktop program importable as ``app.core``.

The phone app does not copy that code: it uses Papiro-PDF's own ``app/core``
(Qt-free by design, a test there enforces it), pinned as the git submodule
``papiro/`` of this repository. When the .apk is built, the workflow puts
that folder inside the app as ``papiro/app/core`` (see motor-android.yml).
So searching, the outline and, later, annotating and saving behave exactly
as on the computer.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

for _root in (HERE / "papiro", HERE.parent / "papiro"):
    if (_root / "app" / "core" / "__init__.py").exists():
        sys.path.insert(0, str(_root))
        break
else:
    raise ImportError("Falta Papiro-PDF: git submodule update --init")
