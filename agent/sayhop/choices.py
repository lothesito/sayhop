"""What the person chose in the panel. It stays for the next time. A variable of the environment wins over the file."""

import json
import os
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

import language
from platforms import here

from . import shortcut

FILE = Path(os.environ.get("SAYHOP_CHOICES") or "~/.config/sayhop/choices.json").expanduser()
LOOKS = ("horizon", "glass", "trail", "swarm")  # the same words as ui/look.blood
SHAPES = ("sentence", "index", "world")  # of the window. The same words as ui/shape.blood
FIRST = 97, 54  # the talk key of the first versions, which wrote it in the file as a number. Many keyboards do not have it
VARIABLES = dict(talk="SAYHOP_KEY", microphone="SAYHOP_MIC", mute="SAYHOP_MUTE", language="SAYHOP_LANGUAGE")


@dataclass
class Choices:
    look: str = LOOKS[0]
    shape: str = SHAPES[0]
    talk: tuple = here.talk_key
    stop: tuple = here.stop_key
    microphone: str = ""  # empty = the one of the system
    mute: float = 180  # seconds without orders before the microphone closes
    language: str = ""  # empty = the one of the system

    @classmethod
    def load(cls):
        try:
            saved = json.loads(FILE.read_text())
        except (OSError, ValueError):
            saved = {}
        mine = cls()
        for f in fields(cls):
            keys = f.name in ("talk", "stop")
            value = saved.get(f.name) if isinstance(saved, dict) else None
            if keys:
                value = None if value in FIRST else shortcut.clean(value)
            if value is not None and _good(f.name, value):
                setattr(mine, f.name, value)
            if value := os.environ.get(VARIABLES.get(f.name, "")):
                setattr(mine, f.name, shortcut.clean(value) or f.default if keys else type(f.default)(value))
        if mine.talk == mine.stop:
            mine = replace(mine, talk=cls.talk, stop=cls.stop)
        mine.speak()
        return mine

    def speak(self):
        """Everything that the person reads and says is in this language from now on."""
        language.use(self.language or here.language())

    def keep(self, **new):
        for name, value in new.items():
            setattr(self, name, value)
        self.speak()
        try:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            FILE.write_text(json.dumps(asdict(self), indent=2) + "\n")
        except OSError as x:
            print("choices:", x, flush=True)


def _good(name, value):
    if name == "look":
        return value in LOOKS
    if name == "shape":
        return value in SHAPES
    if name in ("talk", "stop"):
        return not shortcut.problem(value)
    if name == "mute":
        return isinstance(value, (int, float)) and value > 0
    if name == "language":
        return value in ("", *language.LANGUAGES)
    return isinstance(value, str)
