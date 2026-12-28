"""Checks everything Sayhop needs and says how to fix what is missing. Never prints a key.  python3 -m sayhop.check"""

import os
import sys

import providers
from platforms import here

from .settings import HANDS, PIECE


def programs():
    for path, what in ((HANDS, "Control del mouse y el teclado"), (PIECE, "La flecha y sus mensajes")):
        yield os.access(path, os.X_OK), what, "ejecuta: sayhop setup"


def models():
    """One line for each group of roles in the same state."""
    groups = {}
    for role in providers.NEEDED:
        try:
            c = providers.config(role)
            providers.key(role)
            state = (True, c["url"].split("/")[2], "")
        except (RuntimeError, OSError, ValueError) as x:
            state = (
                (False, "falta la llave", "guarda tu llave con: sayhop setup") if "no key" in str(x) else (False, "mal configurado", str(x))
            )
        groups.setdefault(state, []).append(role)
    for (ok, what, fix), roles in groups.items():
        yield ok, f"Modelos ({', '.join(roles)}): {what}", fix


def main():
    missing = 0
    for source in (here.checks(HANDS), programs(), models()):
        for ok, what, fix in source:
            missing += not ok
            print(("  ok     " if ok else "  FALTA  ") + what + ("" if ok or not fix else f"\n         → {fix}"))
    sys.exit(bool(missing))


if __name__ == "__main__":
    main()
