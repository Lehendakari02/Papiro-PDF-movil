"""The language of the app: Spanish, English, Catalan, Basque or Galician.

As in the desktop program, whose ``app/core/i18n.py`` does the work: the app is
written in Spanish and each language is a catalog (``idiomas/<code>.po``). The
phone's own language is used unless another is chosen; English if the app does
not have it. ``herramientas/idiomas.py`` keeps the catalogs up to date.
"""

from pathlib import Path

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from PySide6.QtCore import QCoreApplication, QLocale, QTranslator

from app.core import i18n

FOLDER = Path(__file__).resolve().parent / "idiomas"
_FROM_SPAIN = ("es", "ca", "eu", "gl")


class _Catalog(QTranslator):
    """What the screens ask for with ``qsTr``, looked up in the catalog in use."""

    def translate(self, context, text, disambiguation=None, n=-1):
        return i18n.tr(text) if text else text  # as it is written, if there is none

    def isEmpty(self):  # noqa: N802 - Qt's name
        return False


_catalog = None


def use(wanted):
    """Uses a language: a code, or ``i18n.SYSTEM`` for the phone's."""
    global _catalog
    code = i18n.choose(wanted, QLocale.system().uiLanguages())
    i18n.use(code, FOLDER)
    # Dates and numbers too; the phone's own way if it is in that language.
    phone = QLocale.system()
    same = phone.name().split("_")[0] == code
    QLocale.setDefault(phone if same else QLocale(f"{code}_ES" if code in _FROM_SPAIN else code))
    app = QCoreApplication.instance()
    if app is not None:
        if _catalog is not None:
            app.removeTranslator(_catalog)
        _catalog = _Catalog(app)
        app.installTranslator(_catalog)
    print(f"Idioma: {code}", flush=True)
    return code
