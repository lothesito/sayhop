"""The piece under the top bar of the desktop (../ui). It is a help: without it the agent still works."""
import json
import os
import subprocess
import threading
import time

from platforms import here

from . import taste
from .settings import FONTS, PIECE

LISTENING = ("listen", "hear")


class Bar:
    def __init__(self):
        # a read end that never waits: if the piece waits for the next message, it stops drawing
        there, here_ = os.pipe(); os.set_blocking(there, False)
        self.p = subprocess.Popen([PIECE, FONTS, taste.look()], stdin=there, stdout=subprocess.PIPE, text=True, bufsize=1); os.close(there)
        self.out = os.fdopen(here_, "w", buffering=1, encoding="utf-8")
        self.lock = threading.Lock(); self.last = ("idle", "", 0); self.size = (0, 0); self.mic = False
    def listen(self, press):
        """press(«talk» or «stop») when the person clicks it."""
        def read():
            for line in self.p.stdout:
                word = line.split()
                if word[0] == "size": self.size = (int(word[1]), int(word[2]))
                elif word[0] == "look": taste.keep(word[1])
                else: press(word[0])
        threading.Thread(target=read, daemon=True).start()
    def __call__(self, state, text="", sec=3):
        if state not in LISTENING and text: print(f"[{state}] {text}", flush=True)
        self.last = (state, text, sec if state in ("ok", "stop") else 0); self._send(*self.last)
    def level(self, v): self._send("level", level=v)
    def _send(self, state, text="", sec=0, level=0):
        try:
            with self.lock: self.out.write(json.dumps(dict(state=state, text=text, sec=sec, mic=self.mic, level=level)) + "\n")
        except (OSError, ValueError): pass
    def rest(self): self("listen" if self.mic else "idle")

    def box(self, screen):
        """Where it is on the desktop: the top centre of the free area."""
        (x, y, w, _), out, (width, height) = screen.area, screen.out, self.size; return x + out.x + (w - width) / 2, y + out.y, width, height
    def away(self, what):
        """Does something while the piece is out of the way."""
        self._send(""); time.sleep(.09)
        try: return what()
        finally: self._send(*self.last)
    def picture(self, screen):
        """The window without the piece, for the picture reader."""
        return self.away(screen.picture) if here.desktop.bar_in_pictures else screen.picture()
    def close(self):
        try: self.out.close()
        except OSError: pass
