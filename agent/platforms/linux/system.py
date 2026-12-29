"""Sound, brightness, music, programs and links on Linux."""

import functools
import json
import re
import shutil
import subprocess
import time

from language import say

from ..base import Program

_SINK = "@DEFAULT_AUDIO_SINK@"
_VOLUME = ["wpctl", "set-volume", "-l", "1.0", _SINK]


def _run(*command):
    return subprocess.run(command, capture_output=True, text=True, timeout=3)


def _do(*command):
    return lambda: _run(*command).returncode == 0 and say("Done")


@functools.cache
def _scope():
    """What programs are opened with, so that they outlive Sayhop: it runs as a service, and stopping a service closes everything that was started inside it."""
    apart = ["systemd-run", "--user", "--scope", "--collect", "--quiet", "--slice=app.slice"]
    try:
        return apart if _run(*apart, "true").returncode == 0 else []
    except (OSError, subprocess.TimeoutExpired):
        return []


def start_apart(*command):
    return subprocess.Popen(
        [*_scope(), *command], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True
    )


def _launch(info, *urls):
    return (
        bool(start_apart("gio", "launch", info.get_filename(), *urls))
        if _scope() and shutil.which("gio") and info.get_filename()
        else bool(info.launch_uris(list(urls), None))
    )


def volume():
    return float(re.search(r"[\d.]+", _run("wpctl", "get-volume", _SINK).stdout)[0])


def _louder():
    """In two steps: some desktop panels undo a sudden rise."""
    before = volume()
    for _ in range(2):
        _run(*_VOLUME, "5%+")
        time.sleep(0.35)
    return volume() > before and say("Done") or before >= 0.995 and say("The volume is already at its highest")


def actions():
    tools = dict(
        wpctl=dict(volumen_mas=_louder, volumen_menos=_do(*_VOLUME, "10%-"), silencio=_do("wpctl", "set-mute", _SINK, "toggle")),
        brightnessctl=dict(brillo_mas=_do("brightnessctl", "set", "10%+"), brillo_menos=_do("brightnessctl", "set", "10%-")),
        playerctl=dict(
            musica_pausa=_do("playerctl", "play-pause"),
            musica_siguiente=_do("playerctl", "next"),
            musica_anterior=_do("playerctl", "previous"),
        ),
    )
    tools["loginctl"] = dict(bloquear=_do("loginctl", "lock-session"))
    return {name: do for tool, group in tools.items() if shutil.which(tool) for name, do in group.items()}


def players():
    if not shutil.which("playerctl"):
        return {}
    found = {}
    for id in _run("playerctl", "-l").stdout.split():  # «firefox.instance_1_52» is one of the windows of firefox
        found.setdefault(id.split(".")[0], functools.partial(_play, id))
    return found


def _play(id):
    """Some answer that they will play and stay silent: only what plays counts."""
    _run("playerctl", "-p", id, "play")
    for _ in range(10):
        if _run("playerctl", "-p", id, "status").stdout.strip() == "Playing":
            return say("Done")
        time.sleep(0.1)
    return None


def programs():
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio

    return [_program(a) for a in Gio.AppInfo.get_all() if a.should_show()]


def _program(a):
    return Program(
        a.get_name(),
        a.get_generic_name() or a.get_description() or "",
        (a.get_id() or "").removesuffix(".desktop"),
        lambda: _launch(a),
        a.get_startup_wm_class() or "",
        lambda url: _launch(a, url),
    )


def browser():
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio

    a = Gio.AppInfo.get_default_for_uri_scheme("https")
    return a and _program(a)


def browsers():
    """Other programs also open addresses: only the ones that say that they are a browser."""
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio

    found = {}
    for a in Gio.AppInfo.get_all_for_type("x-scheme-handler/https"):
        if a.should_show() and "WebBrowser" in (a.get_categories() or ""):
            found.setdefault(a.get_name(), _program(a))
    return list(found.values())


def microphones():
    try:
        sources = json.loads(_run("pactl", "-f", "json", "list", "sources").stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []

    def name(s):
        own = s.get("properties", {})
        return (
            own.get("device.profile.description") or own.get("node.nick") or s["description"]
        )  # the description starts with the name of the chip

    return [(s["name"], name(s)[:48]) for s in sources if not s["name"].endswith(".monitor")]


def open_url(url):
    start_apart("xdg-open", url)
