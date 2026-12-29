"""Linux with Wayland, on a compositor that lets a program move the mouse: niri, sway or Hyprland."""

import os
import subprocess

from ..base import Platform
from . import checks, system


def _compositor():
    if os.environ.get("NIRI_SOCKET"):
        from .niri import Niri

        return Niri()
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        from .hyprland import Hyprland

        return Hyprland()
    if os.environ.get("SWAYSOCK"):
        from .sway import Sway

        return Sway()


class LinuxPlatform(Platform):
    name = "linux"
    talk_key = 29, 57  # evdev codes: Ctrl + Space
    stop_key = (1,)
    shortcut_keys = {
        97: "Ctrl derecho",
        100: "Alt derecho",
        126: "Super derecho",
        127: "Menú",
        58: "Bloq Mayús",
        70: "Bloq Despl",
        119: "Pausa",
        110: "Insert",
        1: "Esc",
        275: "Mouse atrás",
        276: "Mouse adelante",
        **{58 + n: f"F{n}" for n in range(1, 11)},
        87: "F11",
        88: "F12",
        **{170 + n: f"F{n}" for n in range(13, 25)},
    }
    modifiers = {29: "Ctrl", 56: "Alt", 125: "Super", 42: "Mayús"}
    other_keys = {
        57: "Espacio",
        15: "Tab",
        28: "Enter",
        14: "Retroceso",
        103: "↑",
        108: "↓",
        105: "←",
        106: "→",
        **{n + 1: str(n % 10) for n in range(1, 11)},
        **dict(
            zip(
                (16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 30, 31, 32, 33, 34, 35, 36, 37, 38, 44, 45, 46, 47, 48, 49, 50),
                "QWERTYUIOPASDFGHJKLZXCVBNM",
            )
        ),
    }
    mouse_buttons = (272, 273, 274)
    back_keys = ["alt", "left"]
    private_apps = (
        "1password",
        "bitwarden",
        "keepass",
        "seahorse",
        "secrets",
        "kwallet",
        "polkit",
        "kitty",
        "foot",
        "alacritty",
        "ghostty",
        "wezterm",
        "konsole",
        "terminal",
        "ptyxis",
    )

    def __init__(self):
        self.desktop = _compositor()

    def frame(self, win):
        from . import atspi

        return atspi.frame(win)

    def frame_by_title(self, title):
        from . import atspi

        return atspi.frame_by_title(title)

    def popups(self):
        from . import atspi

        return atspi.Popups()

    def accessibility(self, on=None):
        switch = ["org.a11y.Bus", "/org/a11y/bus", "org.a11y.Status", "IsEnabled"]
        if on is not None:
            subprocess.run(["busctl", "--user", "set-property", *switch, "b", "true" if on else "false"], capture_output=True)
        return subprocess.run(["busctl", "--user", "get-property", *switch], capture_output=True, text=True).stdout.strip() == "b true"

    def opened_too_early(self, win):
        """Programs made with Chromium read the switch only when they open. They are known by the file that all of them carry."""
        try:
            program = os.readlink(f"/proc/{win.pid}/exe")
        except OSError:
            return False
        return os.path.exists(f"/proc/{win.pid}/root{os.path.dirname(program)}/chrome_100_percent.pak")

    def players(self):
        return system.players()

    def actions(self):
        return {**(self.desktop.workspace_actions() if self.desktop else {}), **system.actions()}

    def programs(self):
        return system.programs()

    def browsers(self):
        return system.browsers()

    def tabs(self, browsers):
        from . import atspi

        found = []
        for w in self.desktop.windows() if self.desktop else []:
            private = any(p in w.title.lower() for p in self.private_titles)
            if not private and (browser := next((b for b in browsers if b.owns(w)), None)):
                found += atspi.tabs(browser, w, self.desktop.focus)
        return found

    def open_url(self, url, browser=None):
        """A browser that is already open gets a new page, and Wayland leaves its window where it was."""
        browser.visit(url) if browser else system.open_url(url)
        browser = browser or system.browser()
        mine = [w for w in self.desktop.windows() if browser.owns(w)] if browser and self.desktop else []
        if mine:
            self.desktop.focus(max(mine, key=lambda w: w.focused_at).id)

    def recorder(self, hands, microphone=""):
        return [
            "parec",
            "--raw",
            "--format=s16le",
            "--rate=24000",
            "--channels=1",
            "--latency-msec=20",
            "--client-name=sayhop",
            *(["--device=" + microphone] if microphone else []),
        ]

    def microphones(self):
        return system.microphones()

    def checks(self, hands):
        return checks.run(self.desktop)
