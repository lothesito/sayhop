"""Mouse and keyboard. The agent works in the coordinates of the window; the pointer needs those of the desktop."""
from cerebro import Manos

from .settings import HANDS, TEST


class Hands(Manos):
    def __init__(self, bar, on_key, talk): self.bar = bar; self.screen = None; super().__init__(HANDS, ciego=TEST, tecla=talk, al_hablar=on_key)
    def __call__(self, /, **m):
        go = super().__call__
        if "x" not in m: return go(**m)
        m["x"] += self.screen.x; m["y"] += self.screen.y; x, y, w, h = self.bar.box(self.screen)
        return self.bar.away(lambda: go(**m)) if x <= m["x"] <= x + w and y <= m["y"] <= y + h else go(**m)
    def close(self):
        try: self.p.stdin.close()
        except OSError: pass  # the service manager may stop them all at once
