"""What the person chose in the panel. It stays for the next time. A variable of the environment wins over the file."""

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from platforms import here

from . import shortcut

FILE = Path(os.environ.get("SAYHOP_CHOICES") or "~/.config/sayhop/choices.json").expanduser()
LOOKS = ("horizon", "glass", "trail", "swarm")  # the same words as ui/look.blood
FIRST = 97, 54  # the talk key of the first versions, which wrote it in the file as a number. Many keyboards do not have it
VARIABLES = dict(talk="SAYHOP_KEY", microphone="SAYHOP_MIC", mute="SAYHOP_MUTE")


@dataclass
class Choices:
    look: str = LOOKS[0]
    talk: tuple = here.talk_key
    stop: tuple = here.stop_key
    microphone: str = ""  # empty = the one of the system
    mute: float = 180  # seconds without orders before the microphone closes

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
        return mine if mine.talk != mine.stop else cls(look=mine.look, microphone=mine.microphone, mute=mine.mute)

    def keep(self, **new):
        for name, value in new.items():
            setattr(self, name, value)
        try:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            FILE.write_text(json.dumps(asdict(self), indent=2) + "\n")
        except OSError as x:
            print("choices:", x, flush=True)


def _good(name, value):
    if name == "look":
        return value in LOOKS
    if name in ("talk", "stop"):
        return not shortcut.problem(value)
    if name == "mute":
        return isinstance(value, (int, float)) and value > 0
    return isinstance(value, str)
