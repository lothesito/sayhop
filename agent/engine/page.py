"""What the window in front shows: its text for the models, its elements and its picture. It follows the order into the windows that it opens."""

import re
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, NamedTuple

from language import say
from PIL import ImageDraw
from platforms import here

from . import changes
from .changes import NOTHING, PIECE
from .live import Live
from .screen import Closed, Moved, Unreadable
from .tree import FIELD, MENU, ROW
from .words import CLOSES, LOADING, plain

FORGET = 60  # seconds that «not that one» makes sense
LATE = 1.2  # seconds that a busy program, or a computer that saves battery, may take to answer
_camera = ThreadPoolExecutor(1)


class Key(NamedTuple):
    """How to know the same element when the window changed and the numbers moved."""

    role: str
    name: str  # a star is the same one full or empty
    owner: str
    turn: int = 0  # among the ones that are equal in all the rest

    @property
    def kind(self):
        return self[:3]


class Shot(NamedTuple):
    text: str
    image: Any
    menus: set  # the names of the entries of menus: many programs always show some


class Piece(NamedTuple):
    """Our own, on screen: it may be over the window."""

    box: Callable  # (screen) → where it is on the desktop
    aside: Callable  # makes it small, and says whether it could


def _kind(e):
    return e.role, re.sub(r"[☆★♡♥]", "*", e.name), "" if e.role == ROW else e.owner


class Page:
    def __init__(self, screen, hands, looks, piece, paid):
        self.screen, self.hands, self.looks, self.piece, self.paid = screen, hands, looks, piece, paid
        self.desktop = screen.desktop
        self.tree = None  # without a window that can be read there is none
        self.text, self.els, self.image = "", {}, None
        self.at = (0, 0)  # the last place that was touched
        self.popups = here.popups()
        self.whole = False  # an order needs everything that the window shows, also what only its picture says
        self._known = set()  # ids of the windows that were open before
        self._used = None, 0  # id of the last window, and when

    # --- the window
    def open(self):
        """Works on the window that has the focus. Says whether the person was here a moment ago: then a menu may still be open."""
        old, self.tree, self.whole = self.tree, None, False
        w = self._enter()
        same = w.id == self._used[0] and time.time() - self._used[1] <= FORGET
        self.tree = self._live(w)
        if same and old:
            self.tree.keep(old)
        self._known = {x.id for x in self.desktop.windows()}
        return same

    def close(self):
        self.tree = None

    def used(self):
        self._used = self.tree.win.id, time.time()
        if not self.popups.open():
            self.popups.stop()

    def left(self):
        """The person went to another window, or long ago stopped asking for things in this one."""
        if self.tree is None:
            return False
        w = self.desktop.focused()
        return time.time() - self._used[1] > FORGET or not w or w.id != self.tree.win.id

    def _enter(self):
        w = self.screen.take()
        self.hands(op="ventana", id=w.id)  # the hands only act on this window
        return w

    def _live(self, w):
        tree = Live(w, self.screen, self.picture, self.piece.aside, self.paid, self.popups)
        tree.whole = self.whole
        return tree

    @property
    def blind(self):
        """The program publishes nothing."""
        return bool(self.tree) and not self.tree.published()

    def follow(self):
        """An action may open a dialog, which is another window. Only a new window or one of the same program is followed: never the one that was behind.

        Says whether it went to another window."""
        if self.tree is None:
            raise Unreadable(say("I cannot read this window"))
        w, old = self.desktop.focused(), self.tree.win
        if w and w.id == old.id:
            if self.screen.stale(w):
                self.screen.take()  # another window opened or closed beside it
            return False
        windows = self.desktop.windows()
        alive = any(x.id == old.id for x in windows)
        if not w or not (w.pid == old.pid or alive and w.id not in self._known):
            if not alive and any(x.id == self.tree.parent for x in windows):
                self.desktop.focus(self.tree.parent)  # back to where the person was, not to whatever window is next
            raise (
                Closed(say("Another window came to the front, and I stopped"))
                if alive
                else Closed(say("Done, the window closed"), fine=True)
            )
        publishes = self.tree.published()
        w = self._enter()
        self._known |= {x.id for x in windows}
        self.tree = self._live(w)
        self.tree.parent = old.id if alive else None
        if publishes:
            self._wait_buttons()
        self.used()
        return True

    def _wait_buttons(self):
        """A new dialog takes a moment to publish its buttons."""
        began, n = time.time(), 0
        while time.time() - began < 1.5:
            try:
                before, n = n, len(self.tree.read()[1])
                if n and n == before and self.tree.full:
                    return
            except Unreadable:
                pass
            time.sleep(0.1)

    def picture(self):
        """Our own piece is not part of the window: it comes out in black. It may grow while the picture is taken."""
        before = self.piece.box(self.screen)
        image = self.screen.picture()
        if self.desktop.bar_in_pictures:
            x, y, w, h = max(before, self.piece.box(self.screen), key=lambda b: b[2])
            x, y, h = x - self.screen.x, y - self.screen.y, max(h, before[3])
            if -w < x < self.screen.w and -h < y < self.screen.h:
                k = image.width / self.screen.w
                image.info[PIECE] = (x, y, w, h)
                ImageDraw.Draw(image).rectangle([int(v * k) for v in (x, y, x + w, y + h)], fill=0)
        return image

    # --- reading
    def read(self, picture=True):
        """Without a picture it is faster, and what only the picture says is missing."""
        for last in (False, False, True):
            self.follow()
            try:
                shot = _camera.submit(self.picture) if picture else None
                self.text, self.els = self.tree.read()
                break
            except Moved:
                if last:
                    raise Closed(say("The window in front changed several times, and I stopped")) from None
        if shot:
            self._look(self.picture() if shot.exception() else shot.result())
        return self.text

    def see_all(self):
        """Also what only the picture says. It takes seconds, and the picture goes to a model."""
        if not self.whole:
            self.whole = self.tree.whole = True
            self.tree.full or self.read()

    def point_out(self, x, y, name):
        """The element for a place of the picture."""
        self.tree.point_out(x, y, name)
        self.read(picture=False)
        return next(iter(self.els.values()))

    def _look(self, image):
        self.image = image
        self.text = self.looks.complete(self.text, self.els, image, self.screen.w, self.screen.h)

    def settle(self, most=6.0):
        """Waits until the window stops changing and ends loading."""
        began, before = time.time(), self.read(picture=False)
        while time.time() - began < most and not self.hands.person.is_set():
            time.sleep(0.04)
            now = self.read(picture=False)
            if now == before and not LOADING.search(plain(now)):
                break
            before = now
        self._look(self.picture())

    def wait_for_menu(self, before):
        """The one of a right click. What it was on is marked at once, so a change is not enough."""
        return self._wait_until(lambda: self.opened_menu(before))

    def _wait_until(self, happened):
        """Reads the window until then, or for as long as it makes sense."""
        began = time.time()
        while not (there := happened()) and time.time() - began < LATE and not self.hands.person.is_set():
            time.sleep(0.05)
            self.read(picture=False)
        there and self.settle()
        return there

    def look_at_change(self):
        return self.tree.look_at_change() and bool(self.read())

    def expect_menu(self):
        """A right click, a drop or an entry that opens another menu."""
        self.tree.pointer = self.at, self.image
        self.popups.start(self.tree.root())

    def opened_menu(self, before):
        """Is there a menu that was not there before?"""
        return bool(self._menus() - before.menus)

    def look_under_piece(self):
        return self.tree.look_under_piece() and bool(self.read())

    # --- the elements
    def key(self, e):
        kind = _kind(e)
        return Key(*kind, [x.id for x in self.els.values() if _kind(x) == kind].index(e.id))

    def find(self, key):
        same = [e for e in self.els.values() if _kind(e) == key.kind]
        return same[0] if len(same) == 1 else next((e for e in same if self.key(e) == key), None)

    def again(self, key, old):
        """The same element after a change. If its row says something else now, by its name and its place."""
        if e := self.find(key):
            return e
        same = [
            e
            for e in self.els.values()
            if e.role == old.role and e.name == old.name and e.box and old.box and max(abs(a - b) for a, b in zip(e.box, old.box)) < 8
        ]
        return same[0] if len(same) == 1 else None

    def beside(self, old):
        """The nearest one with the same name: after a click the whole row may move a little."""
        near = [
            e
            for e in self.els.values()
            if e.role == old.role
            and e.name == old.name
            and e.box
            and old.box
            and abs(e.box[0] - old.box[0]) < 60
            and abs(e.box[1] - old.box[1]) < 60
        ]
        return min(near, key=lambda e: abs(e.box[1] - old.box[1]), default=None)

    def closers(self, e):
        """The buttons that close what may be over this element, without accepting anything."""
        return [x for x in self.els.values() if x.role != ROW and x.id != e.id and CLOSES.fullmatch(plain(x.name))]

    def label(self, e):
        """What a field is called: its name, or the text over it."""
        if e.name:
            return e.name
        lines = self.text.split("\n")
        i = next(i for i, line in enumerate(lines) if f"[{e.id}]" in line)
        return lines[i - 1][:40] if i else ""

    def _menus(self):
        return {e.name for e in self.els.values() if e.role == MENU}

    def title(self):
        return next((line[2:60] for line in self.text.split("\n") if line.startswith("# ")), "")

    # --- what changed
    def now(self):
        return Shot(self.text, self.image, self._menus())

    def change(self, before, last):
        """In words, what changed since `before`. `last` is what was touched, as it was."""
        if self.text != before.text:
            return changes.in_text(before.text, self.text)
        self.hands(op="scroll", x=self.screen.w - 3, y=self.screen.h / 2, dy=0)  # the pointer changes the colour of what is under it
        time.sleep(0.12)
        self.image = self.picture()
        if changes.in_colour(before.image, self.image):
            if last.role == ROW:
                told = "solo cambió de color: quizá no hizo nada más; si no se ve lo que pediste, mira si algo tapa la pantalla"
            elif last.role == FIELD:
                return "cambió de color, quedó hecho"
            else:
                self.looks.switched(last.role, last.name, last.owner, last.checked)
                self._look(self.image)
                return "quedó desmarcado" if last.checked else "quedó marcado"
        else:
            told = NOTHING
        if self.tree.answered(before.image, self.image, *self.at):
            return "cambió algo pequeño en la ventana: el clic funcionó"
        if told == NOTHING and self._wait_until(lambda: self.text != before.text):  # before anybody touches it again
            return changes.in_text(before.text, self.text)
        return told
