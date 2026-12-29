"""Hyprland, through hyprctl."""

from language import say

from ..base import Output, Space, Window
from .compositor import Placed, ask, short, tell


class Hyprland(Placed):
    lacks = dict(ver_todo="Hyprland has no overview without a plugin")

    def windows(self):
        return [self._window(c, i) for i, c in enumerate(ask("hyprctl", "-j", "clients") or []) if c.get("mapped", True)]

    def _window(self, c, order):
        return Window(
            int(c["address"], 16),
            c["class"],
            short(c["class"]),
            c["title"],
            c["pid"],
            tuple(c["size"]),
            order,
            -c.get("focusHistoryID", 0),
            tuple(c["at"]),
        )

    def focused(self):
        a = ask("hyprctl", "-j", "activewindow") or {}
        return a.get("address") and self.find(int(a["address"], 16))

    def focus(self, id):
        return tell("hyprctl", "dispatch", "focuswindow", f"address:{id:#x}")

    def close(self, id):
        return tell("hyprctl", "dispatch", "closewindow", f"address:{id:#x}")

    def output(self):
        M = ask("hyprctl", "-j", "monitors")
        m = next((m for m in M if m["focused"]), M[0])
        k = m["scale"]
        w, h = (m["height"], m["width"]) if m.get("transform", 0) % 2 else (m["width"], m["height"])
        return Output(m["name"], m["x"], m["y"], round(w / k), round(h / k), k)

    def window_actions(self):
        do = lambda command, before="": lambda w: tell("hyprctl", "dispatch", command, f"{before}address:{w.id:#x}")
        first = lambda *c: (
            lambda w: self.focus(w.id) and tell("hyprctl", "dispatch", *c)
        )  # Hyprland only does these to the window that has the focus
        return dict(
            maximizar=first("fullscreen", "1"),
            pantalla_completa=first("fullscreen", "0"),
            mitad=do("resizewindowpixel", "exact 50% 100%,"),
            mas_ancha=do("resizewindowpixel", "15% 0,"),
            mas_angosta=do("resizewindowpixel", "-15% 0,"),
            mover_izquierda=first("movewindow", "l"),
            mover_derecha=first("movewindow", "r"),
            flotar=do("togglefloating"),
        )

    def spaces(self):
        now = ask("hyprctl", "-j", "activeworkspace") or {}
        W = ask("hyprctl", "-j", "clients") or []
        return [
            Space(s["id"], s["id"] == now.get("id"), tuple(int(c["address"], 16) for c in W if c["workspace"]["id"] == s["id"]))
            for s in sorted(ask("hyprctl", "-j", "workspaces") or [], key=lambda s: s["id"])
            if s["id"] > 0 and s["monitor"] == now.get("monitor")
        ]

    def go_to_space(self, number):
        return tell("hyprctl", "dispatch", "workspace", str(number))

    def send_to_space(self, win, number):
        return tell("hyprctl", "dispatch", "movetoworkspacesilent", f"{number},address:{win.id:#x}")

    def workspace_actions(self):
        do = lambda *c: lambda: tell("hyprctl", "dispatch", *c) and say("Done")
        return {
            **super().workspace_actions(),
            **dict(
                espacio_abajo=do("workspace", "r+1"),
                espacio_arriba=do("workspace", "r-1"),
                ventana_izquierda=do("movefocus", "l"),
                ventana_derecha=do("movefocus", "r"),
            ),
        }
