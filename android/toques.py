"""Writes touches as raw Linux input events, for the emulator test.

`sendevent` starts a program per value, too slow for a double tap (Qt wants
both taps within a few hundred ms) and for a steady pinch on GitHub's slow
emulator. These files are copied to the phone and written to the
touchscreen with `cat`.

    python toques.py toque CARPETA X Y MAX_X MAX_Y ANCHO ALTO
        CARPETA/abajo, CARPETA/arriba (one finger at X, Y screen pixels) and
        CARPETA/doble (a double tap, in one write).
    python toques.py pellizco CARPETA CX CY DESDE HASTA MAX_X MAX_Y ANCHO ALTO
        CARPETA/pellizco-NN: two fingers around CX, CY going from DESDE to
        HASTA pixels apart, one file per step (the last one lifts them).
    python toques.py trazo CARPETA X0 Y0 X1 Y1 MAX_X MAX_Y ANCHO ALTO
        CARPETA/trazo-NN: one finger from X0, Y0 to X1, Y1 in a zigzag (a
        stroke drawn with the finger), one file per step.
"""

import struct
import sys
from pathlib import Path

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BTN_TOUCH = 330
ABS_MT_SLOT, ABS_MT_TOUCH_MAJOR, ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 47, 48, 53, 54
ABS_MT_TRACKING_ID, ABS_MT_PRESSURE = 57, 58
STEPS = 12


def event(kind, code, value):
    # struct input_event on 64-bit Linux: timeval (two longs), type, code, value.
    return struct.pack("<qqHHi", 0, 0, kind, code, value)


class Screen:
    def __init__(self, max_x, max_y, width, height):
        self.max_x, self.max_y, self.width, self.height = max_x, max_y, width, height

    def finger(self, slot, x, y, new=False):
        out = [event(EV_ABS, ABS_MT_SLOT, slot)]
        if new:
            out.append(event(EV_ABS, ABS_MT_TRACKING_ID, 10 + slot))
        out += [event(EV_ABS, ABS_MT_POSITION_X, x * self.max_x // self.width),
                event(EV_ABS, ABS_MT_POSITION_Y, y * self.max_y // self.height),
                event(EV_ABS, ABS_MT_PRESSURE, 60),
                event(EV_ABS, ABS_MT_TOUCH_MAJOR, 6)]
        return b"".join(out)

    @staticmethod
    def lift(slot):
        return event(EV_ABS, ABS_MT_SLOT, slot) + event(EV_ABS, ABS_MT_TRACKING_ID, -1)


SYN = event(EV_SYN, 0, 0)


def tap(folder, x, y, *size):
    screen = Screen(*size)
    down = screen.finger(0, x, y, new=True) + event(EV_KEY, BTN_TOUCH, 1) + SYN
    up = screen.lift(0) + event(EV_KEY, BTN_TOUCH, 0) + SYN
    (folder / "abajo").write_bytes(down)
    (folder / "arriba").write_bytes(up)
    (folder / "doble").write_bytes(down + up + down + up)


def pinch(folder, cx, cy, start, end, *size):
    screen = Screen(*size)
    for step in range(STEPS + 1):
        half = (start + (end - start) * step // STEPS) // 2
        first = step == 0
        frame = screen.finger(0, cx - half, cy, first) + screen.finger(1, cx + half, cy, first)
        if first:
            frame += event(EV_KEY, BTN_TOUCH, 1)
        frame += SYN
        if step == STEPS:
            frame += screen.lift(0) + screen.lift(1) + event(EV_KEY, BTN_TOUCH, 0) + SYN
        (folder / f"pellizco-{step:02d}").write_bytes(frame)


def line(folder, x0, y0, x1, y1, *size):
    screen = Screen(*size)
    steps = 24
    for step in range(steps + 1):
        x = x0 + (x1 - x0) * step // steps
        y = y0 + (y1 - y0) * step // steps + (20 if step % 4 in (1, 2) else -20)
        frame = screen.finger(0, x, y, step == 0)
        if step == 0:
            frame += event(EV_KEY, BTN_TOUCH, 1)
        frame += SYN
        if step == steps:
            frame += screen.lift(0) + event(EV_KEY, BTN_TOUCH, 0) + SYN
        (folder / f"trazo-{step:02d}").write_bytes(frame)


if __name__ == "__main__":
    kind, folder, *numbers = sys.argv[1:]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    {"toque": tap, "pellizco": pinch, "trazo": line}[kind](folder, *(int(n) for n in numbers))
