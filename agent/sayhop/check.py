"""Checks everything Sayhop needs and says how to fix what is missing. Never prints a key.  python3 -m sayhop.check"""

import os
import sys

import providers
from language import say
from platforms import here

from .choices import Choices
from .settings import HANDS, PIECE


def programs():
    for path, what in ((HANDS, say("Control of the mouse and the keyboard")), (PIECE, say("The arrow and its messages"))):
        yield os.access(path, os.X_OK), what, say("run: sayhop setup")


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
                (False, say("there is no key"), say("save your key with: sayhop setup"))
                if "no key" in str(x)
                else (False, say("badly configured"), str(x))
            )
        groups.setdefault(state, []).append(role)
    for (ok, what, fix), roles in groups.items():
        yield ok, say("Models ({}): {}", ", ".join(roles), what), fix


def main():
    Choices.load()  # it also sets the language
    missing = 0
    for source in (here.checks(HANDS), programs(), models()):
        for ok, what, fix in source:
            missing += not ok
            print(("  ok     " if ok else say("  MISSING  ")) + what + ("" if ok or not fix else f"\n         → {fix}"))
    sys.exit(bool(missing))


if __name__ == "__main__":
    main()
