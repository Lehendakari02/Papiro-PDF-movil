"""Android's voices, as an engine of the desktop program's ``speaking.Speaker``.

The Java side of the app (android/recetas/actividad) speaks; it is told
through files, as the rest: ``papiro-voz.txt`` has the order, and
``papiro-voz-ahora.txt`` where it is. The voices are in ``papiro-voces.txt``:
only those inside the phone, never the ones that send the text out.

Android has no pause: it stops, and goes on later from the same word.
"""

import time
from pathlib import Path

import papiro_core  # noqa: F401  (makes ``app.core`` of the desktop program importable)
from app.core.voices import DONE, SPEAKING, Progress, Voice, VoiceError

ANSWER_S = 12  # the first time, the voices of a slow phone take some seconds


class Interrupted(VoiceError):
    """Something else wanted the sound: a call, music."""


class AndroidVoices:
    def __init__(self, folder):
        self.folder = Path(folder)
        self._number = int(time.time() * 1000)  # never one used before
        self._said = None   # (text, voice, speed) being said
        self._base = 0      # where in the text the last order began
        self._place = 0
        self._length = 0

    def _order(self, *lines):
        self._number += 1
        partial = self.folder / "papiro-voz.txt.parcial"
        partial.write_text("\n".join((str(self._number), *lines)), encoding="utf-8")
        partial.replace(self.folder / "papiro-voz.txt")

    def _told(self):
        """[state, where, length] of the last order, or None: nothing yet."""
        try:
            parts = (self.folder / "papiro-voz-ahora.txt").read_text(encoding="utf-8").split()
        except (OSError, UnicodeDecodeError):
            return None
        return parts[1:] if parts and parts[0] == str(self._number) else None

    def voices(self):
        self._order("voces")
        until = time.monotonic() + ANSWER_S
        while time.monotonic() < until:
            told = self._told()
            if told and told[0] == "voces":
                break
            if told and told[0] == "fallo":
                raise VoiceError("Android has no voices")
            time.sleep(0.03)
        else:
            raise VoiceError("Android's voices do not answer")
        found = []
        for line in (self.folder / "papiro-voces.txt").read_text(encoding="utf-8").splitlines():
            name, language, quality = line.split("\t")
            found.append(Voice(name, name, language, int(quality)))
        return sorted(found, key=lambda voice: (voice.language, -voice.quality, voice.name))

    def _begin(self, start):
        text, voice, speed = self._said
        self._base = self._place = start
        self._length = 0
        self._order("di", voice.id, str(speed), text[start:])

    def speak(self, text, voice, speed):
        self._said = (text, voice, speed)
        self._begin(0)

    def pause(self):
        self.poll()
        self._order("calla")

    def resume(self):
        if self._said is not None:
            self._begin(self._place)

    def stop(self):
        self._said = None
        self._order("calla")

    def poll(self):
        told = self._told()
        if told:
            if told[0] == "fallo":
                raise VoiceError("Android could not speak")
            if told[0] == "quitada":
                raise Interrupted("something else has the sound")
            if told[0] == "fin":
                return Progress(DONE)
            if told[0] == "palabra" and self._said is not None:
                # (Android counts as Java does: two for a character out of the usual
                # ones, but ``read_aloud.spoken`` leaves none of those.)
                self._place = min(self._base + int(told[1]), len(self._said[0]))
                self._length = int(told[2])
                return Progress(SPEAKING, self._place, self._length)
        return Progress(SPEAKING)

    def close(self):
        self._order("adios")
