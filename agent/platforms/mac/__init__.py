"""macOS 15 or later, on Apple Silicon."""
from ..base import Platform
from . import ax, checks, system
from .windows import MacDesktop


class MacPlatform(Platform):
    name = "mac"
    talk_key = 54  # virtual key code
    talk_key_name = "Comando derecho"
    back_keys = ["cmd", "["]
    private_apps = ("1password", "bitwarden", "keepass", "keychain", "com.apple.passwords", "securityagent",
                    "terminal", "iterm", "kitty", "alacritty", "ghostty", "wezterm", "dev.warp")

    def __init__(self): self.desktop = MacDesktop()
    def frame(self, win): return ax.frame(win)
    def frame_by_title(self, title): return ax.frame(next(w for w in self.desktop.windows() if w.title == title))
    def accessibility(self, on=None): return True  # each program is asked when its window is read (ax.frame)
    def actions(self): return system.actions()
    def programs(self): return system.programs()
    def open_url(self, url): system.open_url(url)
    def recorder(self, hands, microphone=""): return [hands, "-microfono", *(["-dispositivo", microphone] if microphone else [])]
    def missing_permissions(self, hands, ask=False): return checks.missing(hands, ask)
    def checks(self, hands): return checks.run(hands)
