"""What the supported compositors have in common."""

import json
import subprocess

from language import say

from ..base import Desktop
from . import free_area, pictures


def ask(*command):
    return json.loads(subprocess.run(command, capture_output=True, text=True, timeout=3).stdout or "null")


def tell(*command):
    return subprocess.run(command, capture_output=True, timeout=3).returncode == 0


def short(app):
    return (app or "").split(".")[-1]


class Compositor(Desktop):
    def free_area(self, out):
        return free_area.measure(out, pictures.shot)

    def picture(self, win, box):
        return pictures.shot(box)

    def workspace_actions(self):
        """Actions on windows and workspaces, by the names of sayhop/questions.py."""
        return dict(captura=lambda: pictures.save() and say("Done, it is saved"))


class Placed(Compositor):
    """A compositor that tells where every window is. `raw` holds that place as (x, y)."""

    def corner(self, win, area, out):
        return win.raw[0] - out.x, win.raw[1] - out.y

    def layout(self, win):
        return (w := self.find(win.id)) and (w.raw, w.size)
