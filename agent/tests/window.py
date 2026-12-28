"""A window, a mouse and models that only exist here: the engine works on them as on the real ones, without a screen or a network."""

import base64
import io
import json
import re
import threading

from engine import models
from PIL import Image, ImageChops, ImageDraw
from platforms.base import Desktop, Frame, Gone, Node, Output, Popup, Window

W, H = 800, 600


class Control(Node):
    def __init__(
        self, role, name="", box=(0, 0, W, H), *kids, does=None, menu=None, takes=None, text=None, off=False, click=False, hidden=False
    ):
        """What happens with a click, with the right button, and when something else is dropped on it. What is hidden is on screen, but the program does not publish it;
        «announced» is that it says so when it opens."""
        self.role, self.name, self.place, self.kids, self.does, self.written, self.press = role, name, box, list(kids), does, text, click
        self.menu, self.takes, self.hidden = menu, takes, hidden
        self.on = {"showing", *(() if off else ("sensitive",)), *(() if text is None else ("editable",))}

    def states(self):
        return set(self.on)

    def count(self):
        return len(self.children())

    def children(self):
        return [k for k in self.kids if not k.hidden]

    def parent(self):
        return None

    def box(self):
        return self.place

    def clickable(self):
        return self.press

    def text(self, end=-1):
        if self.written is None:
            raise Gone("no text")
        return self.written

    def caret(self):
        return len(self.text())

    def at(self, x, y):
        """The one on top at that point."""
        for kid in reversed(self.kids):
            if found := kid.at(x, y):
                return found
        left, top, w, h = self.place
        return self if left <= x <= left + w and top <= y <= top + h else None


class Entry(Control):
    """Of a menu that is not in the tree of the window."""

    floats = True


class Menu(Popup):
    """Its entries are in the window at a place that only the engine finds out."""

    def __init__(self, entries):
        x, y, w, h = entries[0].place
        self.entries, self.corner, self.beside = entries, None, None
        self.rows = [(c.place[1] - y, c.place[3]) for c in entries]
        self.size = w, sum(height for _, height in self.rows)

    def children(self):
        x, y = self.corner
        return [Entry("menu item", c.name, (x, y + top, self.size[0], height)) for c, (top, height) in zip(self.entries, self.rows)]


class Screenful(Desktop):
    """A desktop with one window, and the hands on it. `did` keeps what was touched."""

    bar_in_pictures = False

    def __init__(self, *controls):
        self.root = Control("frame", "Prueba", (0, 0, W, H), *controls)
        self.window = Window(1, "test", "Test", "Test", 10, (W, H))
        self.did, self.waiting = [], False
        self.person = threading.Event()

    def focused(self):
        return self.window

    def windows(self):
        return [self.window]

    def focus(self, id):
        return True

    def close(self, id):
        return True

    def output(self):
        return Output("x", 0, 0, W, H)

    def free_area(self, out):
        return 0, 0, W, H

    def corner(self, win, area, out):
        return 0, 0

    def layout(self, win):
        return 1

    def frame(self, win):
        return Frame(self.root)

    def picture(self, win, box):
        image = Image.new("RGB", (W, H), "white")
        draw = ImageDraw.Draw(image)
        for c in self.root.kids:
            x, y, w, h = c.place
            draw.rectangle([x, y, x + w, y + h], outline="gray", fill="blue" if "checked" in c.on else "white")
            draw.text((x + 6, y + 6), c.name, fill="black")
        return image

    def start(self, node):
        """Also the part of the system that hears about the menus."""
        self.waiting = True

    def open(self):
        entries = [c for c in self.root.kids if c.hidden == "announced"] if self.waiting else []
        return [Menu(entries)] if entries else []

    def stop(self):
        self.waiting = False

    def hands(self, /, **m):
        if m["op"] not in ("clic", "texto", "arrastrar"):
            return dict(ok=True)
        c = self.root.at(m["x"], m["y"])
        if m["op"] == "arrastrar":
            onto = self.root.at(*m["hasta"])
            self.did.append((c.name, f"a {onto.name}"))
            happens, what = onto.takes, c
        else:
            self.did.append((c.name, m.get("s") or m.get("boton") or m.get("n", 1)))
            happens, what = c.menu if "boton" in m else c.does, c
        if m["op"] == "texto":
            c.written = m["s"]
        elif happens:
            happens(what)
        return dict(ok=True)


def blue(body):
    """The box of what is blue in the picture, in hundredths of it, as Jev gives it."""
    (picture,) = body["assets"].values()
    image = Image.open(io.BytesIO(base64.b64decode(picture["data_base64"]))).convert("RGB")
    red, _, blue = image.split()
    box = ImageChops.subtract(blue, red).point(lambda v: 255 * (v > 128)).getbbox()
    if not box:
        return dict(confidence=0.1, box=dict(left=0, top=0, right=1, bottom=1))
    sides = zip(("left", "top", "right", "bottom"), box, image.size * 2)
    return dict(confidence=0.9, box={side: round(v / whole, 2) for side, v, whole in sides})


class Script:
    """The models. `picks` is what Jev chooses, one after another: (name or reason, how sure, how finished); `plans`, what the planner writes, with names in place of numbers."""

    def __init__(self, picks=(), plans=(), risky=(), fields=None, gesture="normal", sight=None):
        self.picks, self.plans, self.risky, self.fields, self.gesture = list(picks), list(plans), risky, fields or {}, gesture
        self.sight = sight  # what Jev says of a picture; the place is the one of the blue control
        self.pictures = 0  # how many it was sent
        self.rules = []  # and its instructions
        self.asked = []  # what the planner was told

    def __call__(self, role):
        return self

    def ask(self, path, body):
        assert path == models.DECISIONS, path  # the window of the test has no nameless buttons to look at
        if "assets" in body:
            self.pictures += 1
            return dict(
                answers={id: dict(noul=self.sight.get(id)) for id in body["questions"]} | dict(donde=blue(body)), usage=dict(cost=0.001)
            )
        return dict(answers={id: self._answer(id, q, body["state"]) for id, q in body["questions"].items()}, usage=dict(cost=0.001))

    def _answer(self, id, q, state):
        if id == "accion":
            name, self.sure, self.finished = (*self.picks.pop(0), 0)[:3]
            what = next((f"e{e['id'][1:]}" for e in state["pantalla"]["elementos"] if e.get("nombre") == name), name)
            return dict(choice=what, probabilities={what: self.sure})
        if id == "gesto":
            return dict(choice=self.gesture, probabilities={self.gesture: 0.9})
        if q["type"] == "extract_text":
            value = next((text for name, text in self.fields.items() if f"«{name}»" in q["instructions"]), None)
            return dict(value=value, p_null=0 if value else 1)
        if id == "cumplido":
            return dict(noul=self.finished)
        return dict(noul=1 if id == "tocar" else float(q["instructions"]["boton"] in self.risky))

    def stream(self, path, body):
        asked = body["messages"][-1]["content"]
        self.asked.append(asked)
        self.rules.append(body["messages"][0]["content"])

        def number(name):
            return "[" + re.search(r".(\d+). [^\[]*?«?" + re.escape(name[1]), asked)[1] + "]"

        text = re.sub(r"\[([^\]\d][^\]]*)\]", number, self.plans.pop(0))
        yield b"data: " + json.dumps(dict(choices=[dict(delta=dict(content=text))])).encode() + b"\n"
