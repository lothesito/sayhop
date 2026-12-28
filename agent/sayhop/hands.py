"""Mouse and keyboard. The agent works in the coordinates of the window; the pointer needs those of the desktop."""
import threading

from cerebro import Manos

from platforms import here

from .settings import HANDS, TEST


class Hands(Manos):
    def __init__(self, bar, on_key, talk): self.bar = bar; self.screen = None; self.turn = threading.Lock(); super().__init__(HANDS, ciego=TEST, tecla=talk, al_hablar=on_key)
    def __call__(self, /, **m):
        order = super().__call__
        def go(**m):
            with self.turn: return order(**m)  # the window is read in the background, and each answer belongs to one order
        if "x" not in m: return go(**m)
        m["x"] += self.screen.x; m["y"] += self.screen.y; x, y, w, h = self.bar.box(self.screen)
        if "menu" in m: m["menu"] = [side + self.screen.x for side in m["menu"]]
        if here.desktop.focus_follows_pointer: m["ventana"] = [self.screen.x, self.screen.y, self.screen.w, self.screen.h]
        return self.bar.away(lambda: go(**m)) if x <= m["x"] <= x + w and y <= m["y"] <= y + h else go(**m)
    def close(self):
        try: self.p.stdin.close()
        except OSError: pass  # the service manager may stop them all at once
