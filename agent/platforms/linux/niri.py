"""niri. It tells sizes and order, but not positions: niri_place works them out."""

import functools
import json
import os
import re
import socket
import time
from pathlib import Path

from language import say

from ..base import Output, Space, Window
from . import niri_place, pictures
from .compositor import Compositor, ask, short, tell

SLIDE = 0.4  # seconds that a window may take to slide into place
MOVES = tuple(
    '{"' + e for e in ("WindowFocusChanged", "WindowLayoutsChanged", "WorkspaceActivated")
)  # not the ones of each new title: a terminal may send ten per second


def query(*a):
    return ask("niri", "msg", "-j", *a)


def action(*a):
    return tell("niri", "msg", "action", *a)


def _seconds(stamp):
    return (stamp or {}).get("secs", 0) + (stamp or {}).get("nanos", 0) / 1e9


def _settings(path):
    """The lines of the settings that count, also those of the files that they include."""
    try:
        lines = [l.strip() for l in path.read_text().splitlines()]
    except OSError:
        return
    for l in lines:
        if m := re.match(r'include\s+(?:optional=\S+\s+)?"([^"]+)"', l):
            yield from _settings(path.parent / Path(m[1]).expanduser())
        else:
            yield l


class Niri(Compositor):
    @functools.cached_property
    def focus_follows_pointer(self):
        return any(
            l.startswith("focus-follows-mouse")
            for l in _settings(Path(os.environ.get("NIRI_CONFIG") or "~/.config/niri/config.kdl").expanduser())
        )

    def _window(self, w):
        app = w["app_id"] or ""
        return Window(
            w["id"],
            app,
            short(app),
            w["title"] or "",
            w["pid"],
            tuple(w["layout"]["window_size"]),
            w["id"],
            _seconds(w.get("focus_timestamp")),
            w,
        )

    def focused(self):
        return (w := query("focused-window")) and self._window(w)

    def windows(self):
        return [self._window(w) for w in query("windows") or []]

    def focus(self, id):
        return action("focus-window", "--id", str(id))

    def close(self, id):
        return action("close-window", "--id", str(id))

    def output(self):
        o = query("focused-output")
        v = o["logical"]
        return Output(o["name"], v["x"], v["y"], v["width"], v["height"], v["scale"])

    def changes(self):
        """niri tells them as they happen."""
        yield
        try:
            with socket.socket(socket.AF_UNIX) as s:
                s.connect(os.environ["NIRI_SOCKET"])
                s.sendall(b'"EventStream"\n')
                for line in s.makefile():
                    if line.startswith(MOVES):
                        yield
        except OSError:
            pass
        yield from super().changes()

    def settled(self, win):
        ago = time.monotonic() - win.focused_at
        if not 0 <= ago < SLIDE:
            return win
        time.sleep(SLIDE - ago)
        return self.focused() or win

    def corner(self, win, area, out):
        def center():
            action("center-column")
            time.sleep(SLIDE)

        return niri_place.origin(win.raw, [w.raw for w in self.windows()], area, out, center, pictures.shot)

    def layout(self, win):
        return sorted((w.id, json.dumps(w.raw["layout"])) for w in self.windows() if w.raw["workspace_id"] == win.raw["workspace_id"])

    def window_actions(self):
        do = lambda *a: lambda w: action(a[0], "--id", str(w.id), *a[1:])
        first = lambda a: lambda w: self.focus(w.id) and action(a)  # niri only does these to the window that has the focus
        return dict(
            maximizar=first("maximize-column"),
            pantalla_completa=do("fullscreen-window"),
            mitad=do("set-window-width", "50%"),
            mas_ancha=do("set-window-width", "+15%"),
            mas_angosta=do("set-window-width", "-15%"),
            mover_izquierda=first("move-column-left"),
            mover_derecha=first("move-column-right"),
            flotar=do("toggle-window-floating"),
        )

    def spaces(self):
        W = query("windows") or []
        S = query("workspaces") or []
        here = next((s["output"] for s in S if s["is_focused"]), None)
        return [
            Space(s["idx"], s["is_focused"], tuple(w["id"] for w in W if w["workspace_id"] == s["id"]))
            for s in sorted(S, key=lambda s: s["idx"])
            if s["output"] == here
        ]

    def go_to_space(self, number):
        return action("focus-workspace", str(number))

    def send_to_space(self, win, number):
        return action("move-window-to-workspace", "--window-id", str(win.id), "--focus", "false", str(number))

    def workspace_actions(self):
        do = lambda c: lambda: action(c) and say("Done")
        return dict(
            espacio_abajo=do("focus-workspace-down"),
            espacio_arriba=do("focus-workspace-up"),
            ventana_izquierda=do("focus-column-left"),
            ventana_derecha=do("focus-column-right"),
            ver_todo=do("toggle-overview"),
            captura=lambda: action("screenshot-screen") and say("Done, it is saved"),
        )
