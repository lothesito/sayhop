"""The animation the person chose for the piece. It stays for the next time."""
import os
from pathlib import Path

FILE = Path(os.environ.get("SAYHOP_LOOK_FILE") or "~/.config/sayhop/look").expanduser()
LOOKS = ("horizon", "glass", "trail", "swarm")  # the same words as ui/look.blood


def look():
    try: word = FILE.read_text().strip()
    except OSError: word = ""
    return word if word in LOOKS else LOOKS[0]


def keep(word):
    if word not in LOOKS: return
    try: FILE.parent.mkdir(parents=True, exist_ok=True); FILE.write_text(word + "\n")
    except OSError as x: print("look:", x, flush=True)
