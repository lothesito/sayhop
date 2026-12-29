"""What has to be installed and allowed on Linux."""

import glob
import os
import shutil
import subprocess

from language import say


def _microphone():
    chosen = os.environ.get("SAYHOP_MIC")
    if chosen:
        return chosen, True
    name = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True).stdout.strip() if shutil.which("pactl") else ""
    return name, bool(name) and not name.endswith(".monitor")


def run(compositor):
    yield (
        compositor is not None,
        say("A session of niri, sway or Hyprland"),
        say("Sayhop needs one of those three: GNOME and KDE do not let a program move the mouse"),
    )
    for command, package in dict(node="nodejs", grim="grim", parec="libpulse", busctl="systemd").items():
        yield bool(shutil.which(command)), say("Program {}", command), say("install the package {}", package)
    events = glob.glob("/dev/input/event*")
    yield (
        bool(events) and all(os.access(e, os.R_OK) for e in events),
        say("Permission to see the talk key"),
        say("run: sudo usermod -aG input $USER  and log in again"),
    )
    try:
        import cairo  # noqa: F401
        import gi
        import PIL  # noqa: F401

        gi.require_version("Atspi", "2.0")
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        yield True, say("Python libraries"), ""
    except (ImportError, ValueError) as x:
        yield (
            False,
            say("Python libraries ({})", x),
            say("install python-gobject, python-cairo, python-pillow, at-spi2-core and gtk4-layer-shell"),
        )
    name, good = _microphone()
    yield good, say("Microphone {}", name or say("none")), say("choose a microphone in the sound settings or in SAYHOP_MIC")
