"""Elements that Linux programs publish through AT-SPI."""

import functools
import re
import threading
import time

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib

from .. import base
from ..base import Frame, Gone, Node, NotPublished, Tab

Atspi.init()
_S, _WINDOW = Atspi.StateType, Atspi.CoordType.WINDOW
_IN_PIXELS = ("chromium", "electron", "chrome")


_turn = threading.RLock()


def _alone(call):
    """The library cannot be used by two threads at once: each one takes the answer of the other, and both wait 20 seconds."""

    @functools.wraps(call)
    def run(*a, **k):
        with _turn:
            return call(*a, **k)

    return run


def _safe(call):
    call = _alone(call)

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

    @_alone
    def press(self):
        """What it does when it is clicked, without the mouse."""
        try:
            return bool(self.o.do_action(0))
        except GLib.Error:
            return False

    @_alone
    def address(self):
        """Of a web page."""
        try:
            return Atspi.Document.get_document_attribute_value(self.o, "DocURL") or ""
        except GLib.Error:
            return ""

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

    @_alone
    def box(self):
        try:
            e = self.o.get_component_iface().get_extents(_WINDOW)
        except (GLib.Error, AttributeError):
            return None
        return e.x, e.y, e.width, e.height

    @_alone
    def at(self, x, y):
        try:
            o = self.o.get_component_iface().get_accessible_at_point(int(x), int(y), _WINDOW)
        except GLib.Error:
            return None
        return o and Element(o)

    @_alone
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

    @_alone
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


class Entry(Element):
    """Of a menu that is not in the tree of the window. `place` is from the corner of the window, in points."""

    __slots__ = ("place",)
    floats = True

    def __init__(self, o, place):
        super().__init__(o)
        self.place = place

    @property
    def role(self):
        return "menu item" if (role := super().role) == "menu" else role  # GTK calls so an entry that opens another menu

    def count(self):
        return 0  # what it opens is another Popup

    def children(self):
        return ()

    def box(self):
        return self.place


def _is_showing(element):
    try:
        element.refresh()
        return "showing" in element.states()
    except Gone:
        return False


class Popup(Element, base.Popup):
    """The menu itself. What each entry says of its place is not used: when it is in several menus, it may be the one of another menu.

    A submenu hangs from the entry that opens it. In Qt it is another menu, and in GTK 3 and LibreOffice, only its entries."""

    __slots__ = ("size", "rows", "corner", "opener", "_edge", "_entries", "_submenus")

    def __init__(self, o, opener=None):
        super().__init__(o)
        entries = [(c, b[2], b[3]) for c in super().children() if (b := c.box()) and b[3] > 0]
        if self.role == "menu" and opener:
            # It is the entry, not the menu that it opens: its shape is not known, but it is drawn like the other one.
            self._edge = opener[0]._edge
            width = max((w for _, w, _ in entries), default=0) + 2 * self._edge
        else:
            _, _, width, height = self.box()
            self._edge = self._over_menu(width, height) + (height - sum(h for *_, h in entries)) / 2
        if not entries or not 0 <= self._edge <= 40 or max(h for *_, h in entries) < 12:
            raise Gone("a menu without a clear shape")  # LibreOffice also announces one that nobody sees, with rows of one point
        self.corner, self.opener, self.rows, self._entries, self._submenus, top = None, opener, [], [], {}, self._edge
        for c, _, h in entries:
            self._entries.append((c, top, h))
            c.name and self.rows.append((top, h))
            top += h
        self.size = width, top + self._edge

    def _over_menu(self, width, height):
        """The surface of a menu may have a shadow, the same on each side, and then an edge over the first row."""
        surface = self
        while (up := surface.parent()) and up.role not in ("application", "menu item"):
            surface = up
        _, _, w, h = surface.box()
        shadow = (w - width) / 2
        return (h - 2 * shadow - height) / 2

    @property
    def beside(self):
        if self.opener:
            menu, top, height = self.opener
            return menu.corner[0], menu.corner[1] + top, menu.size[0], height

    def children(self):
        x, y = self.corner
        return [Entry(c.o, (x, y + top, self.size[0], height)) for c, top, height in self._entries]

    def with_submenus(self):
        """And the ones that are open from it."""
        yield self
        for entry, top, height in self._entries:
            first = next(iter(entry.children()), None)
            if not first or not _is_showing(first):
                self._submenus.pop(top, None)
                continue
            if top not in self._submenus:
                try:
                    self._submenus[top] = Popup((first if first.role == "popup menu" else entry).o, (self, top, height))
                except Gone:
                    continue
            yield from self._submenus[top].with_submenus()


class Popups(base.Popups):
    """Many programs leave their context menus out of the tree, but they announce them. A program works more while somebody listens, so it is only
    for a moment."""

    EVENTS = "object:state-changed:showing", "object:state-changed:focused"  # GTK 3 only sends the second one
    WAIT = 3  # seconds that the hands and the program may take to open it

    def __init__(self):
        self._listener = Atspi.EventListener.new(self._heard)
        self._pid = None
        self._shown = []
        self._until = 0

    @_alone
    def start(self, node):
        if self._pid is None:
            for event in self.EVENTS:
                self._listener.register(event)
        self._pid, self._until = node.pid(), time.time() + self.WAIT

    @_alone
    def stop(self):
        if self._pid is not None:
            for event in self.EVENTS:
                self._listener.deregister(event)
        self._pid, self._shown = None, []

    def _heard(self, event):
        try:
            if event.detail1 and event.source.get_role_name() in ("popup menu", "menu") and event.source.get_process_id() == self._pid:
                again = [p for p in self._shown if p.o == event.source]
                if again and event.type.startswith(self.EVENTS[1]):
                    return  # the focus comes back to it with the pointer
                if (up := Element(event.source).parent()) and up.role != "menu item":  # a submenu is found from its entry
                    self._shown = [p for p in self._shown if p not in again]  # Qt opens the same menu in another place
                    self._shown.append(Popup(event.source))
        except (GLib.Error, Gone, TypeError):
            pass  # it closed, or it has no place on screen

    @_alone
    def open(self):
        if self._pid is None:
            return []
        end, context = time.time() + 0.1, GLib.MainContext.default()
        while time.time() < end and context.iteration(False):
            pass
        self._shown = [p for p in self._shown if _is_showing(p)]
        if not self._shown and time.time() > self._until:
            self.stop()
        return [menu for p in self._shown for menu in p.with_submenus()]


def programs():
    with _turn:
        desktop = Atspi.get_desktop(0)
    return Element(desktop).children()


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


def _tabs_and_pages(node, depth=0):
    """What a browser has around its pages, and the pages without what is in them."""
    if depth > 14:
        return
    try:
        role = node.role
        if role == "page tab" or role.startswith("document"):
            yield role, node
        else:
            for child in node.children():
                yield from _tabs_and_pages(child, depth + 1)
    except Gone:
        return


_SIZE = r"[\d.,]+\s?[KMG](?:B|o)"
_MEMORY = (
    re.compile(rf"Uso (?:elevado )?d[ea] mem[oó]ria (?:elevado )?(?:de|em) (.+): {_SIZE}"),  # es, pt-BR
    re.compile(rf"(.+?)\s?[-–:] [^-–:]{{3,40}}?\s?[-–:] {_SIZE}"),  # the others
)


def page_name(name):
    """Chromium adds to the name of a tab how much memory it uses, in the language of the system: «Google - Memory usage - 64.6 MB»."""
    return next((m[1] for form in _MEMORY if (m := form.fullmatch(name))), name)


def tabs(browser, win, focus):
    """Firefox says the address of the pages that it already loaded. A tab that nobody visited since it opened only has a title."""
    try:
        found = list(_tabs_and_pages(frame(win).node))
    except (Gone, NotPublished):
        return []
    urls = {page.name: page.address() for role, page in found if role != "page tab"}

    def show(tab):
        return lambda: tab.press() and bool(focus(win.id))

    names = [(page_name(tab.name), tab) for role, tab in found if role == "page tab"]
    return [Tab(browser, name, urls.get(name, ""), show(tab)) for name, tab in names]


def frame_by_title(title):
    for p in programs():
        for f in p.children():
            if f.name == title:
                return _frame(p, f)
    raise NotPublished(title)
