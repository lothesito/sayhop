"""Pictures of the desktop with grim. It works on compositors with the wlr-screencopy protocol: niri, sway, Hyprland."""
import io
import subprocess

from PIL import Image


def shot(box=None):
    area = ["-g", "{},{} {}x{}".format(*(round(v) for v in box))] if box else []
    r = subprocess.run(["grim", *area, "-t", "ppm", "-"], stdout=subprocess.PIPE, check=True)
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")
