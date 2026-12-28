"""Reads the elements of a real window. What the program does not publish is read from its picture.

Everything here is measured from the corner of the window."""

import time

from platforms import here
from platforms.base import Gone, Node, NotPublished

from . import eyes, popup
from .changes import difference, in_small, without_piece
from .screen import Moved
from .tree import BUTTON, FIELD, WEB, Line, Tree

BIG_LIST = 40  # children: from here on, only the ones near the screen are read
HUGE_TABLE = 5000  # a spreadsheet publishes every possible cell
NEW = 0.8  # seconds that a window takes to draw itself: until then, a change is not a change


class Blank(Node):
    """Root of a window that publishes nothing."""

    role = "blank"

    def states(self):
        return ("showing",)


class Spot(Node):
    """Something found in the picture: only its place is known."""

    def __init__(self, x, y):
        self.place = (x - 10, y - 10, 20, 20)


def fits(box, area):
    """The box is inside the area. Of one that is bigger than the area, it is enough that it starts there and fills it."""
    x, y, w, h = box
    left, top, right, bottom = area
    return x >= left and y >= top and x + min(w, right - left - 20) <= right + 1 and y + min(h, bottom - top - 10) <= bottom + 1


class Live(Tree):
    parent = None  # the window that opened this one

    def __init__(self, win, screen, picture, aside, paid, popups):
        """`picture` takes the window, with our own piece in black. `aside` makes that piece small, and says whether it could.
        `popups` are the menus that the program leaves out of the tree of the window."""
        super().__init__(1.0)
        self.win, self.screen, self.picture, self.aside, self.paid, self.popups = win, screen, picture, aside, paid, popups
        self.whole = False  # its picture goes to a model only when an order needs it
        self.maybe_menu = False  # a click in the picture changed something, and nobody read what
        self.pointer = (0, 0), None  # where a menu may open, and the picture before that
        self.born = time.time()
        self.full = False  # it publishes something besides its bars
        self.lazy = False  # it builds its tree only after somebody asks
        self.touched = None  # the node of the last click
        # what is read from the picture
        self.spots = []
        self.parts = {}  # what was read in each part of it
        self.popup = False  # a menu or a dialog that the tree does not mention is open
        self.covered = False  # our own piece was over the window when it was read
        self.seen = self.base = self.unseen = (
            None  # pictures: the last one, the one before the pop-up, and the one before a change that nobody has read
        )
        self.published_before = None  # the tree of the last picture

    # --- the tree
    def root(self):
        if self.start is None:
            try:
                frame = here.frame(here.desktop.find(self.win.id) or self.win)
            except NotPublished:
                self.start = Blank()
                return self.start
            self.lazy = frame.lazy
            self.scale = self.screen.scale if frame.pixels else 1.0
            self.start = self._page(frame.node) or (self._wake(frame.node) if frame.lazy else None) or frame.node
        return self.start

    def _page(self, node, depth=0):
        """The visible web page inside the frame, if there is one. Browsers keep the hidden tabs too."""
        role = node.role
        if role == WEB:
            return node if "showing" in node.states() else None
        if depth >= 25 or role.startswith("document") or node.count() > 500:  # a spreadsheet has billions of children
            return None
        return next((page for child in node.children() if (page := self._page(child, depth + 1))), None)

    def _wake(self, node):
        """A lazy program only starts when it is asked for details."""
        for _ in range(30):
            for n in (node, *node.children()):
                n.attributes()
                self.box(n)
            time.sleep(0.05)
            node.refresh()
            if page := self._page(node):
                return page

    def read(self):
        """The page may have changed since the last read, and a lazy program shows an empty page while it builds the tree."""
        try:
            if self.start:
                self.start.refresh(deep=False)
                if "showing" not in self.start.states():
                    self.start = None
        except Gone:
            self.start = None
        began, found = time.time(), super().read()
        while self.lazy and not found[1] and time.time() - began < 2.5:
            time.sleep(0.05)
            self.start = None
            found = super().read()
        return found

    def published(self):
        return not isinstance(self.start, Blank)

    def box(self, node):
        if isinstance(node, Spot):
            return node.place
        return node.box() if node.floats else super().box(node)  # what floats is always in points

    def covering(self, e, x, y):
        return None if isinstance(e.node, Spot) or e.node.floats or not self.published() else super().covering(e, x, y)

    def in_area(self, box):
        """Is it in what the window shows? In a browser that is the page: a row scrolled up hides behind the toolbar."""
        w, h, root = self.screen.w, self.screen.h, self.root()
        page = root.role == WEB and self.box(root)
        if page and page[2] > 0 and page[3] > 0:
            return fits(box, (max(0, page[0]), max(0, page[1]), min(w, page[0] + page[2]), min(h, page[1] + page[3])))
        return fits(box, (0, 0, w, h))

    def reachable(self, e, x, y):
        """Only inside the window, except what the system draws outside it."""
        return e.node.floats or 0 <= x <= self.screen.w and 0 <= y <= self.screen.h

    def children(self, node):
        """Native programs also publish what they hide. In long lists, only what is on screen or at most one screen away: reading 1500 rows takes seconds."""
        n = node.count()
        if n > HUGE_TABLE:
            return node.cells()
        found = node.children()
        if self.start.role != WEB:
            found = [c for c in found if "showing" in c.states()]
        return found if n <= BIG_LIST else (c for c in found if self._near(c))

    def _near(self, node):
        b, h = self.box(node), self.screen.h
        return not b or b[3] <= 0 or b[1] < 2 * h and b[1] + b[3] > -h

    def see(self, node):
        if node is not self.start:
            return super().see(node)
        lines = super().see(node) if self.published() else []
        self.full = self._has_middle(lines)
        if menus := self.popups.open():
            self.seen, self.popup, self.spots = None, False, []  # the picture has nothing to add while one is open
            for menu in menus:
                menu.corner = menu.corner or self._corner(menu)
            return lines + [line for menu in menus for entry in menu.children() for line in super(Live, self).see(entry)]
        return lines + self._from_picture(lines)

    def _corner(self, menu):
        """On the window. A submenu is beside the entry that opened it."""
        (x, y), before = self.pointer
        window, out, left = (self.screen.w, self.screen.h), self.screen.out, None
        room = out.x + out.width - self.screen.x, out.y + out.height - self.screen.y
        if menu.beside:
            left, y, width, _ = menu.beside
            x, y = left + width, y - menu.rows[0][0]
        marks = []

        def changed(*box):
            if not marks:
                time.sleep(0.15)  # it may still be appearing
                marks.append(before and self._moved(self.picture(), before)[2])
            return bool(marks[0]) and self._covers(marks[0], box, 0)

        return popup.corner(menu.size, menu.rows, (x, y), window, room, changed, left)

    def _has_middle(self, lines):
        """Does the program publish something besides its bars?"""
        w, h = self.screen.w, self.screen.h
        return any(
            b and b[2] > 0 and b[0] + b[2] > 0.2 * w and b[0] < 0.97 * w and 0.12 * h < b[1] + b[3] / 2 < 0.93 * h for _, b, _ in lines
        )

    # --- the picture
    def _moved(self, a, b):
        return difference(*without_piece(a, b, self.screen.w), self.screen.w, self.screen.h)

    def _from_picture(self, lines):
        """What the tree does not say is read from the picture: nothing published, an empty middle, or a change that the tree does not show."""
        if not self.whole and not self._has_middle(lines):
            return self._spots_as_lines()
        tree = [[p if isinstance(p, str) else (p.name, p.value, p.checked) for p in line.parts] for line in lines]
        image = self.picture()
        moved, looked = self._watch(image, tree), False
        if self.popup:
            self.unseen = None
            looked = not self.spots or moved > 0.004
        elif self._has_middle(lines):
            self.spots = []
        else:
            looked = not self.spots or moved > 0.0005
        if looked:
            image = self._look(self.popup)
        self.seen, self.published_before = image if looked or time.time() - self.born > NEW else None, tree
        return self._spots_as_lines()

    def _watch(self, image, tree):
        """Notices a menu or a dialog that the tree does not mention. Returns how much of the picture changed."""
        moved, box, marks = self._moved(image, self.seen)
        same = tree == self.published_before
        changed = box and same and moved > 0.004
        if self.popup:
            self.popup = same and self._moved(image, self.base)[0] > 0.004  # back to how it was: the menu closed
        elif changed and time.time() - self.born > 1 and (moved > 0.08 or self._hides_controls(marks)):
            self.popup, self.base, self.spots = True, self.seen, []
        elif changed:
            self.unseen = self.unseen or self.seen
        elif not same:
            self.unseen = None
        return moved

    def _hides_controls(self, marks):
        return any(
            e.box and e.name and e.box[2] < 0.6 * self.screen.w and e.node != self.touched and self._covers(marks, e.box)
            for e in self.els.values()
        )

    def _covers(self, marks, box, share=0.25):
        k, j = 480 / self.screen.w, 300 / self.screen.h
        part = marks.crop((int(box[0] * k), int(box[1] * j), int((box[0] + box[2]) * k) + 1, int((box[1] + box[3]) * j) + 1))
        return sum(part.histogram()[1:]) > share * part.width * part.height

    def _spots_as_lines(self):
        """The finds of the picture, as lines of the tree, without what the tree already has with its state."""
        known = [(e.box, e.name) for e in self.els.values() if e.box and e.name and e.box[2] < 0.6 * self.screen.w]
        out = []
        for role, name, x, y in self.spots:
            if any(b[0] <= x <= b[0] + b[2] and b[1] <= y <= b[1] + b[3] and (not self.popup or n == name) for b, n in known):
                continue
            e = self.new(Spot(x, y), role, name, editable=role == FIELD)
            if out and abs(out[-1].box[1] + 10 - y) < 9:
                out[-1].parts.append(e)
            else:
                out.append(Line([e], e.box, False))
        return out

    def _look(self, popup=False):
        """Waits until the picture is still and reads it: all of it, or the menu or dialog that just appeared. Returns the picture it read."""
        self.covered = not self.aside()
        image, began, still = self.picture(), time.time(), False
        while not still and time.time() - began < 1.2:
            time.sleep(0.05)
            now = self.picture()
            still, image = self._moved(image, now)[0] < 0.0002, now  # a text cursor blinks
        if (here.desktop.focused() or self.win).id != self.win.id:
            raise Moved  # what appeared is a window, with its own buttons to read
        self.spots = eyes.look(
            image, self.screen.w, self.screen.h, self.paid, self._moved(image, self.base)[1] if popup else None, self.parts
        )
        return image

    def answered(self, before, after, x, y):
        """A click on (x, y) wrote something small in another place, such as a digit on the display of a calculator."""
        return not self.published() and in_small(*without_piece(before, after, self.screen.w), self.screen.w, x, y)

    def point_out(self, x, y, name):
        """The only thing that is known of the picture."""
        self.spots, self.seen = [(BUTTON, name, x, y)], None

    def forget_spots(self):
        self.spots, self.seen = [], None

    def forget_field(self, e):
        self.spots = [s for s in self.spots if s[:2] != (FIELD, e.name)]

    # --- what was not read yet. Each one says whether there was something; the next `read` shows it
    def look_at_change(self):
        """Something changed on screen that the tree does not say, and it was too small to be a menu."""
        if not self.unseen:
            return False
        self.popup, self.base, self.unseen, self.spots = True, self.unseen, None, []
        return True

    def look_under_piece(self):
        """Our own piece was over the window while the person talked."""
        if not self.covered:
            return False
        self.seen = self._look(self.popup)
        return True

    def keep(self, old):
        """The same window, one order later: a menu may still be open."""
        for what in ("seen", "published_before", "spots", "popup", "base", "parts", "unseen", "maybe_menu"):
            setattr(self, what, getattr(old, what))
        old.full and self.look_at_change()  # there is time to read it while the person talks
