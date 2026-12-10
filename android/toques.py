"""Writes a finger touching or leaving the screen as raw Linux input events.

For the emulator test: `sendevent` starts a program per event, too slow for
a double tap (Qt wants both taps within a few hundred ms). These files are
copied to the phone and written to the touchscreen with `cat`, at once.

    python toques.py CARPETA X Y MAX_X MAX_Y ANCHO ALTO
writes CARPETA/abajo (finger down at X, Y screen pixels), CARPETA/arriba and
CARPETA/doble (a double tap).
"""

import struct
import sys
from pathlib import Path

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BTN_TOUCH = 330
ABS_MT_SLOT, ABS_MT_TOUCH_MAJOR, ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 47, 48, 53, 54
ABS_MT_TRACKING_ID, ABS_MT_PRESSURE = 57, 58


def event(kind, code, value):
    # struct input_event on 64-bit Linux: timeval (two longs), type, code, value.
    return struct.pack("<qqHHi", 0, 0, kind, code, value)


def main(folder, x, y, max_x, max_y, width, height):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    down = b"".join([
        event(EV_ABS, ABS_MT_SLOT, 0),
        event(EV_ABS, ABS_MT_TRACKING_ID, 7),
        event(EV_ABS, ABS_MT_POSITION_X, x * max_x // width),
        event(EV_ABS, ABS_MT_POSITION_Y, y * max_y // height),
        event(EV_ABS, ABS_MT_PRESSURE, 60),
        event(EV_ABS, ABS_MT_TOUCH_MAJOR, 6),
        event(EV_KEY, BTN_TOUCH, 1),
        event(EV_SYN, 0, 0),
    ])
    up = b"".join([
        event(EV_ABS, ABS_MT_SLOT, 0),
        event(EV_ABS, ABS_MT_TRACKING_ID, -1),
        event(EV_KEY, BTN_TOUCH, 0),
        event(EV_SYN, 0, 0),
    ])
    (folder / "abajo").write_bytes(down)
    (folder / "arriba").write_bytes(up)
    # Two taps in one write: on a busy emulator, starting `cat` four times
    # takes longer than a double tap may last.
    (folder / "doble").write_bytes(down + up + down + up)


if __name__ == "__main__":
    main(sys.argv[1], *(int(a) for a in sys.argv[2:8]))
