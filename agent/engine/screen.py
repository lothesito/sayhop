"""The window that has the focus: its size, its place on the desktop and its picture. Nothing moves or resizes it."""

from language import say
from platforms import here

from .privacy import is_private


class Unreadable(Exception):
    "The window cannot be used; the text says why, for the person."


class Moved(Exception):
    "The focus went to another window while this one was being read."


class Closed(Exception):
    """The window of the order is gone; the text says so, for the person. `fine`: because it was closed."""

    def __init__(self, text, fine=False):
        super().__init__(text)
        self.fine = fine


class Screen:
    """`w` and `h` are the size of the window; `x` and `y`, its corner on the desktop."""

    def __init__(self):
        self.desktop = here.desktop
        self.out = self.win = None
        self.x = self.y = self.w = self.h = 0
        self.measure()

    def measure(self):
        """The free area takes half a second to measure, so only when the output changes."""
        out = self.desktop.output()
        if out != self.out:
            self.out = out
            self.scale = out.scale
            self.area = self.desktop.free_area(out)

    def take(self):
        """Works on the focused window from now on."""
        w = self.desktop.focused()
        if not w:
            raise Unreadable(say("There is no window in front"))
        self._refuse_private(w)
        self.win = w = self.desktop.settled(w)
        self._refuse_private(w)
        self._seen = self.desktop.layout(w)
        self.measure()
        self.w, self.h = w.size
        x, y = self.desktop.corner(w, self.area, self.out)
        self.x, self.y = x + self.out.x, y + self.out.y
        return w

    @staticmethod
    def _refuse_private(w):
        if is_private(w.app):
            raise Unreadable(say("I do not touch {}: it may show passwords or run commands", w.name))

    def stale(self, w):
        """Something moved it."""
        return self.desktop.layout(w) != self._seen

    def picture(self):
        return self.desktop.picture(self.win, (self.x, self.y, self.w, self.h))
