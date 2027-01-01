"""The version of the app: what the phone shows, and what a new one is compared with.

The .apk takes it from here (android/preparar_pyside.py). To publish one: this
number, and a Release of this repository called "v" + the number.
"""

VERSION = "0.9.0"  # 1.0.0 is the first one published


def code(version=VERSION):
    """Android's own number, which must grow with every version published: 1.2.3 is 10203."""
    first, second, third = (int(part) for part in version.split("."))
    if not (second < 100 and third < 100):
        raise ValueError(version)
    return first * 10000 + second * 100 + third
