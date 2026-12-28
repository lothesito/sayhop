"""What has to be installed and allowed on macOS.

macOS gives the permissions to Sayhop.app and to everything it starts. The terminal has its own, so there they say nothing about Sayhop."""

import json
import os
import shutil
import subprocess

NEEDED = dict(
    accesibilidad="Accesibilidad", pantalla="Grabación de pantalla", microfono="Micrófono"
)  # Accessibility also lets the hands see the talk key
NO = (False, 2)  # not given, or refused


def missing(hands, ask=False):
    r = subprocess.run([hands, "-permisos", "pedir" if ask else "ver"], capture_output=True, text=True, timeout=90)
    p = json.loads(r.stdout)
    return [name for key, name in NEEDED.items() if p[key] in NO]


def run(hands):
    yield bool(shutil.which("node")), "Programa node", "instálalo con: brew install node"
    if not os.environ.get("SAYHOP_APP"):
        yield True, "Permisos: Sayhop te los pide al abrirse", ""
        return
    for name in missing(hands):
        yield False, f"Permiso de {name}", f"actívalo para Sayhop en Ajustes del Sistema › Privacidad y seguridad › {name}"
