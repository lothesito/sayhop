"""The hands, in the coordinates of the window: the engine does not know where it is on the desktop, nor that our own piece may be in the way."""

import threading

from engine import hands
from platforms import here

from .settings import HANDS, TEST


class Hands(hands.Hands):
    def __init__(self, bar, on_talk, talk):
        self.bar = bar
        self.screen = None  # the window; the session brings it
        self._turn = threading.Lock()  # the window is read in the background, and each answer belongs to one order
        super().__init__(HANDS, blind=TEST, talk=talk, on_talk=on_talk)

    def __call__(self, /, **m):
        order = super().__call__

        def go():
            with self._turn:
                return order(**m)

        if "x" not in m:
            return go()
        s = self.screen
        m["x"] += s.x
        m["y"] += s.y
        if "menu" in m:
            m["menu"] = [side + s.x for side in m["menu"]]
        if here.desktop.focus_follows_pointer:
            m["ventana"] = [s.x, s.y, s.w, s.h]
        x, y, w, h = self.bar.box(s)
        return self.bar.away(go) if x <= m["x"] <= x + w and y <= m["y"] <= y + h else go()
