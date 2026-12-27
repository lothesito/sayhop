"""Sound, brightness, music, programs and links on Linux."""
import json
import os
import re
import shutil
import subprocess
import time

from ..base import Program

_SINK = "@DEFAULT_AUDIO_SINK@"
_VOLUME = ["wpctl", "set-volume", "-l", "1.0", _SINK]


def _run(*command): return subprocess.run(command, capture_output=True, text=True, timeout=3)
def _do(*command): return lambda: _run(*command).returncode == 0 and "Listo"


def volume(): return float(re.search(r"[\d.]+", _run("wpctl", "get-volume", _SINK).stdout)[0])


def _louder():
    """In two steps: some desktop panels undo a sudden rise."""
    before = volume()
    for _ in range(2): _run(*_VOLUME, "5%+"); time.sleep(.35)
    return volume() > before and "Listo" or before >= .995 and "El volumen ya está al máximo"


def actions():
    tools = dict(
        wpctl=dict(volumen_mas=_louder, volumen_menos=_do(*_VOLUME, "10%-"), silencio=_do("wpctl", "set-mute", _SINK, "toggle")),
        brightnessctl=dict(brillo_mas=_do("brightnessctl", "set", "10%+"), brillo_menos=_do("brightnessctl", "set", "10%-")),
        playerctl=dict(musica_pausa=_do("playerctl", "play-pause"), musica_siguiente=_do("playerctl", "next"), musica_anterior=_do("playerctl", "previous")))
    if os.environ.get("NIRI_SOCKET"): tools["niri"] = dict(captura=lambda: _run("niri", "msg", "action", "screenshot-screen").returncode == 0 and "Listo, quedó guardada")
    tools["loginctl"] = dict(bloquear=_do("loginctl", "lock-session"))
    return {name: do for tool, group in tools.items() if shutil.which(tool) for name, do in group.items()}


def programs():
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio
    return [Program(a.get_name(), a.get_generic_name() or a.get_description() or "", (a.get_id() or "").removesuffix(".desktop"), lambda a=a: bool(a.launch([], None)))
            for a in Gio.AppInfo.get_all() if a.should_show()]


def microphones():
    try: sources = json.loads(_run("pactl", "-f", "json", "list", "sources").stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired): return []
    def name(s): own = s.get("properties", {}); return own.get("device.profile.description") or own.get("node.nick") or s["description"]  # the description starts with the name of the chip
    return [(s["name"], name(s)[:48]) for s in sources if not s["name"].endswith(".monitor")]


def open_url(url): subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
