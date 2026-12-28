"""What the picture says of an element and the program does not: its name, or that it is the one chosen."""

import colorsys
import hashlib
import re
from concurrent.futures import ThreadPoolExecutor, wait

from PIL import Image, ImageChops, ImageStat

import providers

from . import models
from .tree import BUTTON, CELL, FIELD, NAMELESS, ROW, TEXT
from .words import plain

ICON = "Es un botón de un programa que solo tiene un ícono. Responde en una línea: nombre de la acción en una a tres palabras (dibujo en dos a cuatro palabras). Ejemplo: Eliminar (bote de basura). Si es solo un cuadrado o círculo vacío, responde: vacío"
STRIP = "Es un trozo de la pantalla de un programa. Copia solo el texto que se lee, en una línea, con « · » entre partes. Si no hay texto responde: vacío"
WAIT = 1.0  # seconds. An icon without a name does not hold the order: the name comes for the next reading
SMALL = 90  # points: bigger than this it is not an icon
HAS_WORDS = (ROW, FIELD, TEXT)
_pool = ThreadPoolExecutor(16)


class Looks:
    """Remembers what it saw: the same picture is never asked twice."""

    def __init__(self, ledger):
        self.ledger = ledger
        self.names = {}  # picture → name, or "" when it has none
        self.asked = {}  # picture → answer on its way
        self.on = {}  # element → is it on? Of the buttons that only change their colour

    def forget(self):
        self.on = {}

    def complete(self, text, els, image, w, h):
        """The text of the window with the names and the marks that only the picture has. The elements get them too."""
        view = _View(image, w, h)
        text = self._name_blocks(text, els, view)
        icons = {e.id: view.crop(e.box) for e in els.values() if not e.name and e.role not in (*HAS_WORDS, CELL) and view.is_icon(e.box)}
        self._ask_icons(icons)
        text = _mark_the_odd_one(text, els, view)
        for id, picture in icons.items():
            if name := self.names.get(_icon_key(picture)):
                text = _name(text, els[id], name)
        for e in els.values():
            if self.on.get((e.role, e.name, e.owner)) and not e.checked and not e.disabled:
                text = _mark(text, e)
        return text

    def switched(self, role, name, owner, was_on):
        """A button changed only its colour: now it is the other way."""
        self.on[role, name, owner] = not was_on

    # --- names
    def _name_blocks(self, text, els, view):
        """Buttons that are only a colour, and rows that do not say their text."""
        found, strips = {}, {}
        for e in els.values():
            if e.name or e.role in HAS_WORDS or not view.has(e.box, 900, 200):
                continue
            picture = view.crop(e.box)
            if view.is_icon(e.box):
                if colour := _flat_colour(picture):
                    found[e.id] = "color " + colour
            else:
                strips[e.id] = _strip_key(picture), picture
        new = {key: picture for key, picture in strips.values() if key not in self.names}
        self.names.update(zip(new, _pool.map(self._read_strip, new.values())))
        found |= {id: self.names[key] for id, (key, _) in strips.items()}
        for id, name in found.items():
            if name:
                text = _name(text, els[id], name)
        return text

    def _ask_icons(self, icons):
        """All of them at once."""
        waiting = []
        for picture in icons.values():
            key = _icon_key(picture)
            if key in self.names:
                continue
            if _is_flat(picture):
                self.names[key] = ""
                continue
            if key not in self.asked:
                self.asked[key] = _pool.submit(self._read_icon, picture)
            waiting.append(self.asked[key])
        wait(waiting, timeout=WAIT)
        for key in [key for key, answer in self.asked.items() if answer.done()]:
            self.names[key] = self.asked.pop(key).result()

    def _read_icon(self, picture):
        if known := sign(picture):
            return known
        big = Image.new("RGB", (max(picture.width, 64), max(picture.height, 64)), picture.getpixel((1, 1)))
        big.paste(picture, ((big.width - picture.width) // 2, (big.height - picture.height) // 2))
        return re.sub(r"[«»\"\n].*", "", self._ask(ICON, big.resize((256, 256), Image.BICUBIC), 40).strip())[:60]

    def _read_strip(self, picture):
        return re.sub(r"\s+", " ", self._ask(STRIP, picture.convert("RGB"), 90)).strip(" .«»")[:120]

    def _ask(self, what, picture, most):
        try:
            answer = providers.lines("vision").ask(
                models.CHAT, models.looking(models.NAMES, what, picture, max_tokens=most, provider=models.FASTEST)
            )
            self.ledger.paid(answer)
            text = models.text_of(answer)
            return "" if plain(text.strip(" .«»")).startswith("vaci") else text
        except Exception as x:
            self.ledger.failed("picture", x)
            return ""


class _View:
    """The picture of the window, asked in its own points."""

    def __init__(self, image, w, h):
        self.image, self.w, self.h, self.k = image, w, h, image.width / w

    def has(self, box, w=float("inf"), h=float("inf")):
        """All of it is in the picture, and it is neither too small nor bigger than this."""
        return (
            bool(box)
            and 4 < box[2] <= w
            and 4 < box[3] <= h
            and box[0] >= 0
            and box[1] >= 0
            and box[0] + box[2] <= self.w
            and box[1] + box[3] <= self.h
        )

    def is_icon(self, box):
        return self.has(box, SMALL, SMALL)

    def crop(self, box):
        x, y, w, h = (v * self.k for v in box)
        return self.image.crop((int(x), int(y), int(x + w), int(y + h)))


# --- the text of the window


def _name(text, e, name):
    e.name, e.pictured = name, True
    return text.replace(f"[{e.id}] {NAMELESS} «»", f"[{e.id}] {BUTTON} «{name}»")


def _mark(text, e):
    e.checked = True
    return re.sub(rf"(\[{e.id}\] .*?)(?= · |\n|$)", lambda m: m[1] + " (marcado)", text, count=1)


# --- colours


def _distance(a, b):
    return sum(abs(x - y) for x, y in zip(a, b))


def _mark_the_odd_one(text, els, view):
    """In a line of three or more equal buttons, the one of another colour is the one chosen."""
    for line in text.split("\n"):
        group = [els[int(i)] for i in re.findall(r"\[(\d+)\] (?:botón|opción|pestaña|enlace|«)", line)]
        if len(group) < 3 or any(e.checked for e in group) or not all(view.has(e.box) for e in group):
            continue
        heights = [e.box[3] for e in group]
        if max(heights) - min(heights) > 6:
            continue
        colours = [_colours(view, e.box) for e in group]
        if odd := next((e for e in (_odd(group, [c[part] for c in colours]) for part in range(3)) if e), None):
            text = _mark(text, odd)
    return text


def _colours(view, box):
    """Of the ground, the border and the letters of a button."""
    x, y, w, h = (v * view.k for v in box)
    m = min(6 * view.k, h / 5, w / 5)
    inside = view.image.crop((int(x + m), int(y + m), int(x + w - m), int(y + h - m))).resize((24, 24), Image.NEAREST).getcolors(576)
    ground = max(inside)[1]
    border = max(
        view.image.crop((int(x + w * 0.1), int(y + h - 2), int(x + w * 0.9), int(y + h - 1))).resize((40, 1), Image.NEAREST).getcolors(99)
    )[1]
    ink = max([(n, p) for n, p in inside if _distance(p, ground) > 120], default=(0, ground))[1]
    return ground, border, ink


def _odd(group, colours):
    """The only one that is far from all the others, when these are alike."""
    others = len(group) - 1
    odd = [i for i, c in enumerate(colours) if sum(_distance(c, d) > 60 for d in colours) == others]
    if len(odd) != 1:
        return None
    rest = [c for i, c in enumerate(colours) if i != odd[0]]
    return group[odd[0]] if all(_distance(c, rest[0]) <= 24 for c in rest) else None


def colour_name(rgb):
    """The Spanish name of a vivid colour. Greys and almost whites have none."""
    r, g, b = rgb[:3]
    hue, light, vivid = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if light < 0.1 or light > 0.95 or vivid < 0.22 or max(r, g, b) - min(r, g, b) < 38:
        return ""
    limits = (
        (14, "rojo"),
        (42, "naranja"),
        (68, "amarillo"),
        (165, "verde"),
        (195, "celeste"),
        (255, "azul"),
        (292, "morado"),
        (340, "rosado"),
        (361, "rojo"),
    )
    name = next(name for limit, name in limits if hue * 360 < limit)
    return "marrón" if name == "naranja" and light < 0.4 else name


def _middle(picture):
    m = int(min(picture.size) * 0.28)
    return picture.crop((m, m, picture.width - m, picture.height - m))


def _flat_colour(picture):
    middle = ImageStat.Stat(_middle(picture).convert("RGB"))
    return colour_name([int(v) for v in middle.mean]) if max(middle.stddev) < 9 else ""


# --- icons


def _is_flat(picture):
    return ImageStat.Stat(_middle(picture.convert("L"))).stddev[0] < 9


def _icon_key(picture):
    return hashlib.md5(picture.resize((24, 24)).convert("L").point(lambda v: v // 40).tobytes()).hexdigest()


def _strip_key(picture):
    small = picture.resize((max(picture.width // 3, 1), max(picture.height // 3, 1)))
    return "strip " + hashlib.md5(small.convert("L").point(lambda v: v // 32).tobytes()).hexdigest()


def sign(picture):
    """Tells −, + and × by their shape: where the ink is inside the box of the drawing."""
    m = int(min(picture.size) * 0.16)
    drawing = picture.crop((m, m, picture.width - m, picture.height - m))
    ground = max(drawing.getcolors(1 << 20))[1]
    ink = ImageChops.difference(drawing, Image.new("RGB", drawing.size, ground)).convert("L").point(lambda v: 255 * (v > 50))
    if not (box := ink.getbbox()):
        return None
    ink = ink.crop(box)
    w, h = ink.size
    if w < 5:
        return None
    if h <= w * 0.3:
        return "−" if sum(ink.histogram()[128:]) > 0.75 * w * h else None
    if not 0.8 < w / h < 1.25:
        return None
    ink = ink.resize((15, 15), Image.BOX)
    dots = {(x, y) for x in range(15) for y in range(15) if ink.getpixel((x, y)) > 110}
    if not dots:
        return None
    part = lambda rule: sum(rule(x, y) for x, y in dots) / len(dots)
    reaches = lambda ends: all(any((x + i, y + j) in dots for i in (-1, 0, 1) for j in (-1, 0, 1)) for x, y in ends)
    if part(lambda x, y: abs(x - 7) <= 2 or abs(y - 7) <= 2) > 0.97 and reaches([(7, 1), (7, 13), (1, 7), (13, 7), (7, 7)]):
        return "+"
    sides = {(0, 7), (1, 7), (13, 7), (14, 7), (7, 0), (7, 1), (7, 13), (7, 14), (10, 0), (10, 1), (10, 14), (10, 13)}
    if (
        part(lambda x, y: abs(x - y) <= 2 or abs(x + y - 14) <= 2) > 0.97
        and reaches([(1, 1), (13, 13), (1, 13), (13, 1), (7, 7)])
        and not dots & sides
    ):
        return "× cerrar"
    return None
