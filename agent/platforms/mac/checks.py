"""What has to be installed and allowed on macOS.

macOS gives the permissions to Sayhop.app and to everything it starts. The terminal has its own, so there they say nothing about Sayhop."""

import json
import os
import shutil
import subprocess

from language import say

NEEDED = dict(
    accesibilidad=lambda: say("Accessibility"), pantalla=lambda: say("Screen Recording"), microfono=lambda: say("Microphone")
)  # Accessibility also lets the hands see the talk key
NO = (False, 2)  # not given, or refused


def missing(hands, ask=False):
    r = subprocess.run([hands, "-permisos", "pedir" if ask else "ver"], capture_output=True, text=True, timeout=90)
    p = json.loads(r.stdout)
    return [name() for key, name in NEEDED.items() if p[key] in NO]


def run(hands):
    yield bool(shutil.which("node")), say("Program {}", "node"), say("install it with: brew install node")
    if not os.environ.get("SAYHOP_APP"):
        yield True, say("Permissions: Sayhop asks for them when it opens"), ""
        return
    for name in missing(hands):
        yield False, say("Permission for {}", name), say("allow Sayhop in System Settings › Privacy & Security › {}", name)
