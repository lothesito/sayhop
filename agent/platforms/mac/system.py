"""Sound, brightness, music, spaces, programs and links on macOS."""

import plistlib
import re
import subprocess
import time
from pathlib import Path

import AppKit
import Quartz
from language import say

from ..base import Program

FOLDERS = ("/Applications", "/Applications/Utilities", "/System/Applications", "/System/Applications/Utilities", "~/Applications")
# Keys of the top row of the keyboard (IOKit, ev_keymap.h)
MUTE, BRIGHTER, DARKER, PLAY, NEXT, PREVIOUS = 7, 2, 3, 16, 17, 18
LEFT, RIGHT, Q = 123, 124, 12


def _run(*command):
    return subprocess.run(command, capture_output=True, text=True, timeout=5)


def _media(key, times=1):
    def press():
        for _ in range(times):
            for state in (0xA, 0xB):  # down, up
                e = AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                    AppKit.NSEventTypeSystemDefined, (0, 0), state << 8, 0, 0, None, 8, key << 16 | state << 8, -1
                )
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, e.CGEvent())
        return say("Done")

    return press


def _shortcut(key, flags):
    def press():
        for down in (True, False):
            e = Quartz.CGEventCreateKeyboardEvent(None, key, down)
            Quartz.CGEventSetFlags(e, flags)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, e)
        return say("Done")

    return press


def _space(arrow):
    """Control and an arrow: the shortcut of the system to change space."""
    return _shortcut(arrow, Quartz.kCGEventFlagMaskControl | Quartz.kCGEventFlagMaskSecondaryFn | Quartz.kCGEventFlagMaskNumericPad)


def _picture():
    return _run(
        "screencapture", "-x", str(Path.home() / "Pictures" / time.strftime("Sayhop %Y-%m-%d %H-%M-%S.png"))
    ).returncode == 0 and say("Done, it is saved")


def volume():
    """From 0 to 1, or None when the output has no volume of its own, as with some monitors."""
    v = _run("osascript", "-e", "output volume of (get volume settings)").stdout.strip()
    return int(v) / 100 if re.fullmatch(r"\d+", v) else None


def _change_volume(by):
    def change():
        before = volume()
        if before is None:
            return None
        if by > 0 and before >= 0.995:
            return say("The volume is already at its highest")
        return _run("osascript", "-e", f"set volume output volume {round(100 * min(1, max(0, before + by)))}").returncode == 0 and say(
            "Done"
        )

    return change


def actions():
    return dict(
        volumen_mas=_change_volume(0.1),
        volumen_menos=_change_volume(-0.1),
        silencio=_media(MUTE),
        brillo_mas=_media(BRIGHTER, 2),
        brillo_menos=_media(DARKER, 2),
        musica_pausa=_media(PLAY),
        musica_siguiente=_media(NEXT),
        musica_anterior=_media(PREVIOUS),
        espacio_abajo=_space(RIGHT),
        espacio_arriba=_space(LEFT),
        ver_todo=lambda: _run("open", "-a", "Mission Control").returncode == 0 and say("Done"),
        captura=_picture,
        bloquear=_shortcut(Q, Quartz.kCGEventFlagMaskControl | Quartz.kCGEventFlagMaskCommand),
    )


def _program(bundle):
    try:
        info = plistlib.loads((bundle / "Contents/Info.plist").read_bytes())
    except (OSError, plistlib.InvalidFileException):
        return None
    name = AppKit.NSFileManager.defaultManager().displayNameAtPath_(str(bundle)).removesuffix(".app")
    about = str(info.get("LSApplicationCategoryType", "")).removeprefix("public.app-category.").replace("-", " ")
    visit = lambda url: _run("open", "-a", str(bundle), url).returncode == 0
    opens = any("https" in kind.get("CFBundleURLSchemes", ()) for kind in info.get("CFBundleURLTypes", ()))
    return Program(
        name,
        about,
        info.get("CFBundleIdentifier", bundle.stem),
        lambda: _run("open", str(bundle)).returncode == 0,
        visit=visit if opens else None,
    )


def programs():
    return [p for f in FOLDERS for b in sorted(Path(f).expanduser().glob("*.app")) if (p := _program(b))]


def browsers():
    return [p for p in programs() if p.visit]


def open_url(url):
    subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
