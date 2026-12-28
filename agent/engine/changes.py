"""What changed between two readings of a window: in its text, and in its picture."""

import difflib
import re

from PIL import Image, ImageChops, ImageDraw

from .tree import letters

PIECE = "piece"  # where our own piece was, in the notes of a picture
NOTHING = "no cambió nada"
VISIBLE = 24  # of 255: less than this is noise of the picture


# --- in words, for the models


def in_text(before, after):
    """Line by line and in its place. A number by itself says what it is of."""
    old, new = (re.sub(r"\[\d+\] ?", "", t).split("\n") for t in (before, after))
    gone, come = [], []
    for what, a1, a2, b1, b2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if what != "equal":
            gone += [_with_title(old, i) for i in range(a1, a2)]
            come += [_with_title(new, i) for i in range(b1, b2)]
    if len(gone) + len(come) > 8:
        return "cambió la pantalla"
    if not come:
        return "desapareció " + " / ".join(line[:60] for line in gone[:2])
    return ("cambió: " + " / ".join(line[:90] for line in gone[:2]) + " → " if gone else "cambió: apareció ") + " / ".join(
        line[:90] for line in come[:3]
    )


def _with_title(lines, i):
    """A line with almost no letters goes with the first text above it that has some."""
    if letters(lines[i]) > 3:
        return lines[i]
    for above in reversed(lines[max(0, i - 3) : i]):
        title = re.sub(r"(casilla|botón) «.*", "", above)
        if letters(title) > 3:
            return title[:40].strip(" ·#") + ": " + lines[i]
    return ": " + lines[i]


# --- in the picture


def _marks(a, b):
    return ImageChops.difference(a, b).convert("L").point(lambda v: 255 * (v > VISIBLE))


def in_colour(a, b):
    """Enough of it changed to be the colour of a button, and not a cursor."""
    return sum(_marks(a, b).histogram()[128:]) > 2500


def in_small(a, b, w, x, y, away=70):
    """Something as small as one digit changed, not near (x, y). A text cursor that blinks does not count."""
    k = a.width / w
    marks = _marks(a, b)
    ImageDraw.Draw(marks).rectangle([int(v * k) for v in (x - away, y - away, x + away, y + away)], fill=0)
    box = marks.getbbox()
    return bool(box) and box[2] - box[0] > 3 * k


def difference(a, b, w, h):
    """How much changed between two pictures of a w × h window, where, and the map of changes."""
    if not b:
        return 0, None, None
    marks = _marks(a, b).resize((480, 300), Image.BOX).point(lambda v: 255 * (v > 40))
    box, k, j = marks.getbbox(), w / 480, h / 300
    if not box:
        return 0, None, marks
    x, y = max(0, box[0] * k - 12), max(0, box[1] * j - 12)
    return sum(marks.histogram()[1:]) / 144000, (x, y, min(w, box[2] * k + 12) - x, min(h, box[3] * j + 12) - y), marks


def without_piece(a, b, w):
    """Our own piece grows with the words, over the window. What it covers in either picture is not a change of the program."""
    boxes = {i.info[PIECE] for i in (a, b) if i and PIECE in i.info}
    if len(boxes) < 2 and all(not i or PIECE in i.info for i in (a, b)):
        return a, b  # the same place in both

    def hide(i):
        if not i:
            return i
        i, k = i.copy(), i.width / w
        for x, y, bw, bh in boxes:
            ImageDraw.Draw(i).rectangle([int(v * k) for v in (x, y, x + bw, y + bh)], fill=0)
        return i

    return hide(a), hide(b)
