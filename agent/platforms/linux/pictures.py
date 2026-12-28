"""Pictures of the desktop with grim. It works on compositors with the wlr-screencopy protocol: niri, sway, Hyprland."""

import io
import subprocess
import time
from pathlib import Path

from PIL import Image


def shot(box=None):
    area = ["-g", "{},{} {}x{}".format(*(round(v) for v in box))] if box else []
    r = subprocess.run(["grim", *area, "-t", "ppm", "-"], stdout=subprocess.PIPE, check=True)
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


def save():
    """The whole desktop, in the folder of pictures of the person."""
    try:
        folder = Path(
            subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True).stdout.strip() or Path.home() / "Pictures"
        )
    except OSError:
        folder = Path.home() / "Pictures"
    folder.mkdir(parents=True, exist_ok=True)
    return subprocess.run(["grim", str(folder / time.strftime("Sayhop %Y-%m-%d %H-%M-%S.png"))]).returncode == 0
