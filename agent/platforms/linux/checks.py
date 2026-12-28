"""What has to be installed and allowed on Linux."""

import glob
import os
import shutil
import subprocess


def _microphone():
    chosen = os.environ.get("SAYHOP_MIC")
    if chosen:
        return chosen, True
    name = subprocess.run(["pactl", "get-default-source"], capture_output=True, text=True).stdout.strip() if shutil.which("pactl") else ""
    return name, bool(name) and not name.endswith(".monitor")


def run(compositor):
    yield (
        compositor is not None,
        "Sesión de niri, sway o Hyprland",
        "Sayhop necesita uno de esos tres; GNOME y KDE no dejan mover el mouse desde un programa",
    )
    for command, package in dict(node="nodejs", grim="grim", parec="libpulse", busctl="systemd").items():
        yield bool(shutil.which(command)), f"Programa {command}", f"instala el paquete {package}"
    events = glob.glob("/dev/input/event*")
    yield (
        bool(events) and all(os.access(e, os.R_OK) for e in events),
        "Permiso para ver la tecla de hablar",
        "ejecuta: sudo usermod -aG input $USER  y vuelve a entrar en la sesión",
    )
    try:
        import cairo  # noqa: F401
        import gi
        import PIL  # noqa: F401

        gi.require_version("Atspi", "2.0")
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        yield True, "Bibliotecas de Python", ""
    except (ImportError, ValueError) as x:
        yield False, f"Bibliotecas de Python ({x})", "instala python-gobject, python-cairo, python-pillow, at-spi2-core y gtk4-layer-shell"
    name, good = _microphone()
    yield good, f"Micrófono {name or 'ninguno'}", "elige un micrófono en los ajustes de sonido o en SAYHOP_MIC"
