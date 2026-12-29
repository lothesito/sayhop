"""macOS 15 or later, on Apple Silicon."""

import AppKit

from ..base import Platform
from . import ax, checks, system
from .windows import MacDesktop


class MacPlatform(Platform):
    name = "mac"
    talk_key = 59, 49  # virtual key codes: Control + Space
    stop_key = (53,)
    shortcut_keys = {
        54: "Right Command",
        61: "Right Option",
        62: "Right Control",
        63: "Fn",
        57: "Caps Lock",
        53: "Esc",
        **dict(
            zip(
                (122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111, 105, 107, 113, 106, 64, 79, 80, 90),
                (f"F{n}" for n in range(1, 21)),
                strict=True,
            )
        ),
    }
    modifiers = {59: "Control", 58: "Option", 55: "Command", 56: "Shift"}
    other_keys = {
        49: "Space",
        48: "Tab",
        36: "Enter",
        51: "Delete",
        126: "↑",
        125: "↓",
        123: "←",
        124: "→",
        **dict(zip((18, 19, 20, 21, 23, 22, 26, 28, 25, 29), "1234567890", strict=True)),
        **dict(
            zip(
                (12, 13, 14, 15, 17, 16, 32, 34, 31, 35, 0, 1, 2, 3, 5, 4, 38, 40, 37, 6, 7, 8, 9, 11, 45, 46),
                "QWERTYUIOPASDFGHJKLZXCVBNM",
                strict=True,
            )
        ),
    }
    mouse_buttons = (-1,)
    back_keys = ["cmd", "["]
    private_apps = (
        "1password",
        "bitwarden",
        "keepass",
        "keychain",
        "com.apple.passwords",
        "securityagent",
        "terminal",
        "iterm",
        "kitty",
        "alacritty",
        "ghostty",
        "wezterm",
        "dev.warp",
    )

    def __init__(self):
        self.desktop = MacDesktop()

    def frame(self, win):
        return ax.frame(win)

    def frame_by_title(self, title):
        return ax.frame(next(w for w in self.desktop.windows() if w.title == title))

    def accessibility(self, on=None):
        return True  # each program is asked when its window is read (ax.frame)

    def actions(self):
        return system.actions()

    def programs(self):
        return system.programs()

    def browsers(self):
        return system.browsers()

    def open_url(self, url, browser=None):
        browser.visit(url) if browser else system.open_url(url)

    def language(self):
        """The first one of the settings: an app that the person opens gets no variables."""
        return (AppKit.NSLocale.preferredLanguages() or [super().language()])[0]

    def recorder(self, hands, microphone=""):
        return [hands, "-microfono", *(["-dispositivo", microphone] if microphone else [])]

    def missing_permissions(self, hands, ask=False):
        return checks.missing(hands, ask)

    def checks(self, hands):
        return checks.run(hands)
