"""Keeps the catalogs of the languages up to date.

    python herramientas/idiomas.py            # adds the new texts to each catalog
    python herramientas/idiomas.py --check    # only says what is missing (the tests use it)

It finds the Spanish of every ``qsTr("…")`` in ``app/qml``, and of every
``tr("…")`` in the modules of the desktop program the app uses: they are what
gets written in the PDF and in the names of the files. A new text takes the
translation the desktop program has for it, if any; the rest are left empty, to
be written in ``app/idiomas/<code>.po`` (Poedit opens them). Texts no longer in
the app are taken out.
"""

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "papiro"))

from app.core import i18n  # noqa: E402

FOLDER = ROOT / "app" / "idiomas"
NAMES = {"en": "English", "ca": "Català", "eu": "Euskara", "gl": "Galego"}
_STRING = r'"(?:[^"\\]|\\.)*"'
_CALL = re.compile(rf"qsTr\(\s*({_STRING}(?:\s*\+\s*{_STRING})*)\s*\)")


def modules_used(path):
    """Which modules of ``app/core`` a file of Python asks for."""
    core, found = ROOT / "papiro" / "app" / "core", set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module == "app.core":
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("app.core."):
            found.add(node.module.split(".")[2])
        elif isinstance(node, ast.Import):
            found |= {alias.name.split(".")[2] for alias in node.names if alias.name.startswith("app.core.")}
    return {core / f"{name}.py" for name in found if (core / f"{name}.py").exists()}


def core_texts():
    """{text: modules of the desktop program where it is}."""
    found, seen = {}, set()
    waiting = [module for path in (ROOT / "app").glob("*.py") for module in modules_used(path)]
    while waiting:
        path = waiting.pop()
        if path in seen:
            continue
        seen.add(path)
        waiting += modules_used(path)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant)
                    and getattr(node.func, "id", getattr(node.func, "attr", "")) in ("tr", "N_")):
                found.setdefault(node.args[0].value, set()).add(path.name)
    return found


def texts():
    """{text: files where it is}."""
    found = {}
    for path in sorted((ROOT / "app" / "qml").glob("*.qml")):
        code = path.read_text(encoding="utf-8")
        calls = _CALL.findall(code)
        if len(calls) != code.count("qsTr("):
            raise SystemExit(f"{path.name}: hay un qsTr() que no lleva un texto fijo")
        for call in calls:
            found.setdefault("".join(json.loads(s) for s in re.findall(_STRING, call)), set()).add(f"app/qml/{path.name}")
    for text, where in core_texts().items():
        found.setdefault(text, set()).update(f"papiro/app/core/{name}" for name in where)
    return found


def problems(code, wanted):
    """What is wrong in a catalog, in words."""
    path = i18n.catalog_path(code, FOLDER)
    catalog = i18n.read_po(path.read_text(encoding="utf-8")) if path.exists() else {}
    wrong = [f"falta «{text}»" for text in wanted if text not in catalog]
    wrong += [f"sobra «{text}»" for text in catalog if text not in wanted]
    wrong += [f"no lleva los mismos huecos «{text}»" for text in wanted
              if text in catalog and set(re.findall(r"%\d|\{\d\}", text)) != set(re.findall(r"%\d|\{\d\}", catalog[text]))]
    return wrong


def write(code, wanted):
    path = i18n.catalog_path(code, FOLDER)
    known = i18n.read_po(path.read_text(encoding="utf-8")) if path.exists() else {}
    desktop = i18n.read_po(i18n.catalog_path(code).read_text(encoding="utf-8"))
    entries = [{"comments": [f"# Papiro PDF para el móvil: {NAMES[code]}"], "fuzzy": False, "msgid": "",
                "msgstr": f"Content-Type: text/plain; charset=UTF-8\nLanguage: {code}\nX-Source-Language: es\n"}]
    for text in sorted(wanted, key=lambda t: (t.casefold(), t)):
        entries.append({"comments": [f"#: {name}" for name in sorted(wanted[text])], "fuzzy": False,
                        "msgid": text, "msgstr": known.get(text) or desktop.get(text, "")})
    FOLDER.mkdir(exist_ok=True)
    path.write_text(i18n.write_po(entries), encoding="utf-8", newline="\n")


def main(arguments):
    wanted, wrong = texts(), 0
    for code in NAMES:
        if "--check" not in arguments:
            write(code, wanted)
        found = problems(code, wanted)
        wrong += len(found)
        print(f"{code}: {len(wanted)} textos, {len(found)} por arreglar")
        for line in found:
            print(f"  {line}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
