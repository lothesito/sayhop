"""sway, and i3-like compositors that answer to swaymsg."""

from language import say

from ..base import Output, Space, Window
from .compositor import Placed, ask, short, tell


def _walk(node):
    yield node
    for c in node.get("nodes", []) + node.get("floating_nodes", []):
        yield from _walk(c)


class Sway(Placed):
    lacks = dict(maximizar="sway fills the screen with windows by itself: there is only full screen", ver_todo="sway has no overview")

    def _nodes(self):
        return [n for n in _walk(ask("swaymsg", "-r", "-t", "get_tree") or {}) if n.get("pid") and n.get("type") in ("con", "floating_con")]

    def _window(self, n):
        r, inner = n["rect"], n["window_rect"]
        app = n.get("app_id") or (n.get("window_properties") or {}).get("class") or ""
        return Window(
            n["id"],
            app,
            short(app),
            n.get("name") or "",
            n["pid"],
            (inner["width"], inner["height"]),
            n["id"],
            float(n["focused"]),
            (r["x"] + inner["x"], r["y"] + inner["y"]),
        )

    def windows(self):
        return [self._window(n) for n in self._nodes()]

    def focused(self):
        return next((self._window(n) for n in self._nodes() if n["focused"]), None)

    def focus(self, id):
        return tell("swaymsg", f"[con_id={id}] focus")

    def close(self, id):
        return tell("swaymsg", f"[con_id={id}] kill")

    def output(self):
        outs = [o for o in ask("swaymsg", "-r", "-t", "get_outputs") if o.get("active")]
        o = next((o for o in outs if o["focused"]), outs[0])
        r = o["rect"]
        return Output(o["name"], r["x"], r["y"], r["width"], r["height"], o.get("scale") or 1.0)

    def window_actions(self):
        do = lambda c: lambda w: tell("swaymsg", f"[con_id={w.id}] {c}")
        return dict(
            pantalla_completa=do("fullscreen toggle"),
            mitad=do("resize set width 50 ppt"),
            mas_ancha=do("resize grow width 15 ppt"),
            mas_angosta=do("resize shrink width 15 ppt"),
            mover_izquierda=do("move left"),
            mover_derecha=do("move right"),
            flotar=do("floating toggle"),
        )

    def spaces(self):
        tree = {n["name"]: n for n in _walk(ask("swaymsg", "-r", "-t", "get_tree") or {}) if n.get("type") == "workspace"}
        S = ask("swaymsg", "-r", "-t", "get_workspaces") or []
        here = next((s["output"] for s in S if s["focused"]), None)
        return [
            Space(s["num"], s["focused"], tuple(n["id"] for n in _walk(tree.get(s["name"], {})) if n.get("pid")))
            for s in S
            if s["output"] == here and s["num"] > 0
        ]

    def go_to_space(self, number):
        return tell("swaymsg", f"workspace number {number}")

    def send_to_space(self, win, number):
        return tell("swaymsg", f"[con_id={win.id}] move container to workspace number {number}")

    def workspace_actions(self):
        do = lambda c: lambda: tell("swaymsg", c) and say("Done")
        return {
            **super().workspace_actions(),
            **dict(
                espacio_abajo=do("workspace next_on_output"),
                espacio_arriba=do("workspace prev_on_output"),
                ventana_izquierda=do("focus left"),
                ventana_derecha=do("focus right"),
            ),
        }
