"""Turns the elements that a window publishes into text for the models: name, state, value and place of each one, also of those off screen.

It does not know which system they come from: it only uses Node, of platforms/base.py. The words of the text are in Spanish, because so
are the questions to the models, and they were measured with these."""

import re
import time
from collections import Counter
from dataclasses import dataclass
from typing import Any, NamedTuple, Optional

from platforms.base import Box, Gone, Node, NotPublished

ROW, FIELD, TEXT, CELL, BUTTON, ITEM, MENU = "fila", "campo", "texto", "celda", "botón", "ítem", "menú"
NAMELESS = "casilla"  # what the text says of a control that nobody has named yet
TOUCHABLE = {
    "button": BUTTON,
    "push button": BUTTON,
    "toggle button": BUTTON,
    "link": "enlace",
    "check box": "casilla",
    "radio button": "opción",
    "page tab": "pestaña",
    "menu item": MENU,
    "check menu item": MENU,
    "radio menu item": MENU,
    "combo box": "lista",
    "list item": ITEM,
    "tree item": ITEM,
    "icon": ITEM,
    "table cell": CELL,
    "switch": "interruptor",
    "slider": "deslizador",
    "spin button": "número",
}
MAY_CONTAIN = {"tree item", "icon", "table cell"}  # on a web page these hold other things: there they are not a button
WRITABLE = {"entry", "text", "password text", "spin button"}
WEB = "document web"
CHECKED = re.compile(r"(^|[ _-])(on|active|activo|selected|checked|current|pressed)($|[ _-])")  # in the class of a web element
DATE = re.compile(r"\d+ \w{3}\w*\.?( \d{4})?")
CODE = re.compile(r"#?\d{3,}")  # the number of an order, for example


@dataclass(eq=False)
class Element:
    node: Any
    id: int
    role: str
    name: str
    box: Optional[Box]
    value: Optional[str] = None
    checked: bool = False
    editable: bool = False
    disabled: bool = False
    owner: str = ""  # the row or the title that it belongs to
    pictured: bool = False  # its name comes from the picture

    @property
    def said(self):
        """How the notes for the models call it."""
        return f"«{self.name[:50]}»" + (f" de {self.owner}" if self.owner and self.role != ROW else "")


class Line(NamedTuple):
    parts: list  # texts and elements
    box: Optional[Box]
    loose: bool  # what is at the same height may join it


def letters(text):
    return len(re.findall(r"[^\W\d_]", text))


def shown(part):
    return part if isinstance(part, str) else part.name


def texts(line):
    return [p for p in line.parts if isinstance(p, str)]


def has_row(line):
    return any(not isinstance(p, str) and p.role == ROW for p in line.parts)


class Tree:
    """The elements of one window. Whoever inherits says where they start (`root`), which children count and what is in view."""

    def __init__(self, scale):
        self.scale = scale
        self.start = None  # node
        self.els = {}
        self.text = ""

    def root(self) -> Node:
        raise NotImplementedError

    def children(self, node):
        return node.children()

    def in_area(self, box) -> bool:
        raise NotImplementedError

    def box(self, node):
        b = node.box()
        return b and tuple(v / self.scale for v in b)

    # --- reading
    def read(self):
        """Returns (text for the models, {id: element})."""
        for attempt in range(12):  # the page may change while it is read: then it is read again
            try:
                root = self.root()
                root.refresh()
                self.els = {}
                self._made = 0
                found = self.see(root)
                break
            except (Gone, NotPublished):
                if attempt == 11:
                    raise
                if attempt > 3:
                    self.start = None
                time.sleep(0.03)
        self.text = self._write(found)
        return self.text, self.els

    def new(self, node, role, name, **state):
        self._made += 1
        e = Element(node, self._made, role, name, self.box(node), **state)
        self.els[e.id] = e
        return e

    def see(self, node):
        """The lines of this node. A row or a card comes out in only one."""
        role, states = node.role, node.states()
        name = re.sub(r"\s+", " ", node.name).strip()
        if role == "static" or role == "label" and not node.count():
            return self._text_line(node, name)
        about = node.attributes()
        checked = any(s in states for s in ("checked", "pressed", "selected")) or bool(CHECKED.search(about.get("class", "")))
        hint = name or about.get("placeholder-text", "")
        if role == "password text":  # it is neither read nor touched
            return self._element_line(node, "contraseña", hint or "Contraseña", disabled=True)
        if role in WRITABLE and ("editable" in states or role == "entry"):
            return self._element_line(node, FIELD, hint, value=self._written(node), editable=True)
        if role == "table cell" and name and not node.count():
            name = (
                f"{name}: {value}" if (value := self._written(node, 80, None)) is not None else name
            )  # in a spreadsheet the name is the position
        if role in TOUCHABLE and (role not in MAY_CONTAIN or not node.count()):
            return self._element_line(node, TOUCHABLE[role], name, checked=checked, disabled="sensitive" not in states)
        if role == "image":
            return self._text_line(node, name and f"imagen «{name}»")
        return self._group(node, role, checked)

    def _text_line(self, node, text):
        return [Line([text], self.box(node), True)] if text else []

    def _element_line(self, node, role, name, **state):
        e = self.new(node, role, name, **state)
        return [Line([e], e.box or self.box(node), True)]

    def _written(self, node, end=-1, nothing=""):
        try:
            return node.text(end)
        except Gone:
            return nothing

    def _group(self, node, role, checked):
        row = self.new(node, ROW, "", checked=checked) if node.clickable() else None
        lines = self._joined(line for child in self.children(node) for line in self.see(child))
        parts = [p for line in lines for p in line.parts]
        if role == "heading" and parts:
            return [Line(["# " + " ".join(map(shown, parts))], self.box(node), False)]
        if 1 < len(parts) <= 10 and sum(len(line.parts) > 1 for line in lines) <= 1 and role != WEB:
            if row:
                row.name = " · ".join(p for p in parts if isinstance(p, str)) or "fila"
                parts = [row, *parts]
            return [Line(parts, self.box(node), False)]
        if row:
            if len(parts) == 1 and isinstance(parts[0], str):
                row.name, row.role = parts[0], TEXT
                return [Line([row], row.box, True)]
            if not lines and row.box and 8 <= row.box[2] <= 900 and 8 <= row.box[3] <= 200:
                row.role = BUTTON  # it can be touched and does not say what it is: the picture will
                return [Line([row], row.box, True)]
            del self.els[row.id]
        return lines

    @staticmethod
    def _joined(lines):
        """What is at the same height goes in the same line."""
        out = []
        for line in lines:
            last = out[-1] if out else None
            if last and last.loose and line.loose and last.box and line.box and line.box[0] > last.box[0]:
                (_, y1, _, h1), (_, y2, _, h2) = last.box, line.box
                if abs((y1 + h1 / 2) - (y2 + h2 / 2)) < 0.4 * max(h1, h2):
                    out[-1] = Line(last.parts + line.parts, line.box if h2 > h1 else last.box, True)
                    continue
            out.append(line)
        return out

    # --- writing it down
    def _write(self, lines):
        """Numbers the elements in the order of the text. A button that is repeated or has no name says whose it is."""
        repeated = Counter(p.name for line in lines for p in line.parts if not isinstance(p, str) and p.role not in (ROW, FIELD))
        times = Counter((text, has_row(line)) for line in lines for text in texts(line))
        out, previous, self.els = [], "", {}
        for line in lines:
            owner = self._owner(line, times) or previous
            start, words = "", []
            for part in line.parts:
                if isinstance(part, str):
                    words.append(part)
                    continue
                part.id = len(self.els) + 1
                self.els[part.id] = part
                part.owner = re.sub(r":( .*)?$", "", owner.lstrip("# "))[:50]
                if part.role == ROW:
                    start = f"[{part.id}] fila" + (" (marcada)" if part.checked else "") + ": "
                else:
                    words.append(self._words(part, repeated))
            out.append(start + " · ".join(words))
            previous = owner if texts(line) else "" if len(line.parts) > 1 else previous
        return "\n".join(out)

    @staticmethod
    def _owner(line, times):
        """The text that names a line: a number that only it has, its first own words, or its longest ones."""
        found, in_row = texts(line), has_row(line)
        if found and CODE.fullmatch(found[0]) and times[found[0], in_row] == 1:
            return found[0]
        words = [t for t in found if letters(t) > 2 and not DATE.fullmatch(t)]
        own = next((t for t in words if times[t, in_row] == 1), "")
        return own or max(words, key=len, default="") or (next((t for t in found if len(t) > 3), "") if len(found) > 1 else "")

    @staticmethod
    def _words(e, repeated):
        mark = " (marcado)" if e.checked else ""
        if e.editable:
            return f"[{e.id}] campo «{e.name or e.owner}» " + (f"tiene escrito «{e.value}»" if e.value else "vacío")
        if e.role == TEXT:
            return f"[{e.id}] «{e.name}»{mark}"
        whose = f" de {e.owner}" if e.owner and (repeated[e.name] > 1 or not e.name) else ""
        return f"[{e.id}] {e.role if e.name else NAMELESS} «{e.name}»{whose}{mark}" + (" (desactivado)" if e.disabled else "")

    # --- before touching
    def bring(self, e):
        """Scrolls until the element is in view. Returns its box, or None."""
        b = self.box(e.node)
        if not b or b[2] <= 0:
            return None
        if not self.in_view(e, b):
            e.node.reveal()
        return self.box(e.node)

    def in_view(self, e, box):
        return e.node.floats or self.in_area(box)

    def covering(self, e, x, y):
        """What is over the element at that point, if there is something."""
        top = self.root().at(x * self.scale, y * self.scale)
        return None if top is None or _inside(top, e.node) or _inside(e.node, top) else top


def _inside(node, other):
    for _ in range(30):
        if node is None:
            return False
        if node == other:
            return True
        node = node.parent()
    return False
