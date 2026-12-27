"""niri. It tells sizes and order, but not positions: niri_place works them out."""
import json
import time

from ..base import Output, Window
from . import niri_place, pictures
from .compositor import Compositor, ask, short, tell

SLIDE = .4  # seconds that a window may take to slide into place


def query(*a): return ask("niri", "msg", "-j", *a)
def action(*a): return tell("niri", "msg", "action", *a)


def _seconds(stamp): return (stamp or {}).get("secs", 0) + (stamp or {}).get("nanos", 0) / 1e9


class Niri(Compositor):
    def _window(self, w):
        app = w["app_id"] or ""
        return Window(w["id"], app, short(app), w["title"] or "", w["pid"], tuple(w["layout"]["window_size"]), w["id"], _seconds(w.get("focus_timestamp")), w)
    def focused(self): return (w := query("focused-window")) and self._window(w)
    def windows(self): return [self._window(w) for w in query("windows") or []]
    def focus(self, id): return action("focus-window", "--id", str(id))
    def close(self, id): return action("close-window", "--id", str(id))
    def output(self):
        o = query("focused-output"); v = o["logical"]; return Output(o["name"], v["x"], v["y"], v["width"], v["height"], v["scale"])
    def settled(self, win):
        ago = time.monotonic() - win.focused_at
        if not 0 <= ago < SLIDE: return win
        time.sleep(SLIDE - ago); return self.focused() or win
    def corner(self, win, area, out):
        def center(): action("center-column"); time.sleep(SLIDE)
        return niri_place.origin(win.raw, [w.raw for w in self.windows()], area, out, center, pictures.shot)
    def layout(self, win):
        return sorted((w.id, json.dumps(w.raw["layout"])) for w in self.windows() if w.raw["workspace_id"] == win.raw["workspace_id"])
    def workspace_actions(self):
        do = lambda c: lambda: action(c) and "Listo"
        return dict(espacio_abajo=do("focus-workspace-down"), espacio_arriba=do("focus-workspace-up"), ventana_izquierda=do("focus-column-left"),
                    ventana_derecha=do("focus-column-right"), ver_todo=do("toggle-overview"))
