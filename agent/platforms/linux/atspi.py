"""Elements that Linux programs publish through AT-SPI."""

import functools

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib

from ..base import Frame, Gone, Node, NotPublished

Atspi.init()
_S, _WINDOW = Atspi.StateType, Atspi.CoordType.WINDOW
_IN_PIXELS = ("chromium", "electron", "chrome")


def _safe(call):
    @functools.wraps(call)
    def run(*a, **k):
        try:
            return call(*a, **k)
        except GLib.Error as x:
            raise Gone(str(x)) from None

    return run


class _States:
    __slots__ = ("s",)

    def __init__(self, s):
        self.s = s

    def __contains__(self, name):
        return self.s.contains(getattr(_S, name.upper()))


class Element(Node):
    __slots__ = ("o",)

    def __init__(self, o):
        self.o = o

    def __eq__(self, other):
        return isinstance(other, Element) and self.o == other.o

    def __hash__(self):
        return hash(self.o)

    @property
    @_safe
    def role(self):
        return self.o.get_role_name()

    @property
    @_safe
    def name(self):
        return self.o.get_name() or ""

    @_safe
    def states(self):
        return _States(self.o.get_state_set())

    @_safe
    def attributes(self):
        return self.o.get_attributes() or {}

    @_safe
    def count(self):
        return self.o.get_child_count()

    def children(self):
        for i in range(self.count()):
            if c := self._child(i):
                yield Element(c)

    @_safe
    def _child(self, i):
        return self.o.get_child_at_index(i)

    @_safe
    def parent(self):
        return (p := self.o.get_parent()) and Element(p)

    def box(self):
        try:
            e = self.o.get_component_iface().get_extents(_WINDOW)
        except (GLib.Error, AttributeError):
            return None
        return e.x, e.y, e.width, e.height

    def at(self, x, y):
        try:
            o = self.o.get_component_iface().get_accessible_at_point(int(x), int(y), _WINDOW)
        except GLib.Error:
            return None
        return o and Element(o)

    def reveal(self):
        try:
            self.o.get_component_iface().scroll_to(Atspi.ScrollType.ANYWHERE)
        except (GLib.Error, AttributeError):
            pass

    @_safe
    def text(self, end=-1):
        return Atspi.Text.get_text(self.o, 0, end) or ""

    @_safe
    def caret(self):
        return Atspi.Text.get_caret_offset(self.o)

    def clickable(self):
        try:
            return Atspi.Action.get_n_actions(self.o) > 0 and Atspi.Action.get_action_name(self.o, 0) in ("click", "press", "jump")
        except GLib.Error:
            return False

    @_safe
    def cells(self):
        table, part = self.o.get_table_iface(), self.o.get_component_iface()
        e = part.get_extents(_WINDOW)
        first = part.get_accessible_at_point(e.x + 60, e.y + 30, _WINDOW)
        if not table or not first:
            return []
        i = first.get_index_in_parent()
        row, col = max(table.get_row_at_index(i), 0), max(table.get_column_at_index(i), 0)
        return [
            Element(c)
            for r in range(row, row + 40)
            for k in range(col, col + 16)
            if (c := table.get_accessible_at(r, k)) and Atspi.Text.get_character_count(c)
        ]

    @_safe
    def refresh(self, deep=True):
        self.o.clear_cache() if deep else self.o.clear_cache_single()

    @_safe
    def pid(self):
        return self.o.get_process_id()

    @_safe
    def toolkit(self):
        return (self.o.get_toolkit_name() or "").lower()


def programs():
    return Element(Atspi.get_desktop(0)).children()


def _frame(program, node):
    chromium = program.toolkit() in _IN_PIXELS
    return Frame(node, pixels=chromium, lazy=chromium)


def frame(win):
    """The frame that looks most like the window: same title, same process, active."""
    found = []
    for p in programs():
        try:
            same = p.pid() == win.pid
            for f in p.children():
                found.append((2 * (f.name == win.title) + same + bool(same and "active" in f.states()), p, f))
        except Gone:
            continue
    score, p, f = max(found, key=lambda x: x[0], default=(0, None, None))
    if not score:
        raise NotPublished(win.name)
    return _frame(p, f)


def frame_by_title(title):
    for p in programs():
        for f in p.children():
            if f.name == title:
                return _frame(p, f)
    raise NotPublished(title)
