"""Hyprland, through hyprctl."""
from ..base import Output, Window
from .compositor import Placed, ask, short, tell


class Hyprland(Placed):
    def windows(self):
        return [self._window(c, i) for i, c in enumerate(ask("hyprctl", "-j", "clients") or []) if c.get("mapped", True)]
    def _window(self, c, order):
        return Window(int(c["address"], 16), c["class"], short(c["class"]), c["title"], c["pid"], tuple(c["size"]), order, -c.get("focusHistoryID", 0), tuple(c["at"]))
    def focused(self):
        a = ask("hyprctl", "-j", "activewindow") or {}; return a.get("address") and self.find(int(a["address"], 16))
    def focus(self, id): return tell("hyprctl", "dispatch", "focuswindow", f"address:{id:#x}")
    def close(self, id): return tell("hyprctl", "dispatch", "closewindow", f"address:{id:#x}")
    def output(self):
        M = ask("hyprctl", "-j", "monitors"); m = next((m for m in M if m["focused"]), M[0]); k = m["scale"]
        w, h = (m["height"], m["width"]) if m.get("transform", 0) % 2 else (m["width"], m["height"])
        return Output(m["name"], m["x"], m["y"], round(w / k), round(h / k), k)
    def workspace_actions(self):
        do = lambda *c: lambda: tell("hyprctl", "dispatch", *c) and "Listo"
        return dict(espacio_abajo=do("workspace", "r+1"), espacio_arriba=do("workspace", "r-1"), ventana_izquierda=do("movefocus", "l"), ventana_derecha=do("movefocus", "r"))
