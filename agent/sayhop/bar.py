"""The piece under the top bar of the desktop (../ui). It is a help: without it the agent still works. What it says, the window says too."""

import time

from language import say

from .settings import TEST
from .ui import Ui

LISTENING = ("listen", "hear")
SMALL = 60  # wide: bigger than the pointer alone, smaller than any words


class Bar(Ui):
    offline = False  # nobody can hear the person

    def __init__(self):
        super().__init__("piece")
        self.last = ("idle", "", 0)
        self.size = (0, 0)
        self.mic = self.covered = False
        self.window = None

    def listen(self, each):
        """each(line) for what the person clicks."""

        def line(l):
            if l.startswith("size "):
                self.size = tuple(map(int, l.split()[1:]))
            else:
                each(l)

        super().listen(line)

    def __call__(self, state, text="", sec=3):
        if state not in LISTENING and text:
            print(
                f"[{state}] " + (f"({len(text)} letters)" if state == "answer" and not TEST else text), flush=True
            )  # an answer may be private: the log does not keep it
        if state == "listen" and self.offline:
            self.last = "stop", say("No internet: I cannot hear you. I keep trying"), 0
        else:
            self.last = (state, text, sec if state in ("ok", "stop", "answer") else 0)
        self.again()

    def again(self):
        self.tell(**self._words(*self.last))

    def level(self, v):
        self.tell(**self._words("level", level=v))

    def tell(self, **line):
        self.send(**line)
        if window := self.window:
            window.send(**line)

    def _words(self, state, text="", sec=0, level=0):
        return dict(words=dict(state=state, text=text, sec=sec, mic=self.mic, level=level, covered=self.covered))

    def watch(self, desktop):
        """Over a full screen window the piece only shows while it listens, works or has something to say."""
        for _ in desktop.changes():
            if (now := desktop.full_screen()) != self.covered:
                self.covered = now
                self.level(0)

    def rest(self):
        self("listen" if self.mic else "idle")

    def box(self, screen):
        """Where it is on the desktop: the top centre of the free area."""
        (x, y, w, _), out, (width, height) = screen.area, screen.out, self.size
        return x + out.x + (w - width) / 2, y + out.y, width, height

    def away(self, what):
        """Does something while the piece is out of the way."""
        self.send(**self._words(""))
        time.sleep(0.09)
        try:
            return what()
        finally:
            self.send(**self._words(*self.last))

    def aside(self):
        """Gets small, and stays so until it has something else to say."""
        self.send(**self._words("aside"))
        t = time.time()
        while self.size[0] > SMALL and time.time() - t < 0.4:
            time.sleep(0.01)
        time.sleep(0.04)  # what is on screen is one frame behind
