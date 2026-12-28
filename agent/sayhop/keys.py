"""The talk key and the piece on screen. Holding the key is one order; a tap opens or closes the microphone."""

import queue
import threading
import time

from .settings import HOLD


class Keys:
    def __init__(self):
        self.orders = queue.Queue()
        self.agent = self.timer = None
        self.held = self.own = False

    def __call__(self, m):
        a = self.agent
        if not a:
            return
        if m["si"]:
            self.held = False
            self.at = time.time()
            self.idle = not a.busy
            self.own = not a.ear.open
            if self.own:
                a.ear.tell(mic=True)
            self.timer = threading.Timer(HOLD, self._long)
            self.timer.start()
        elif self.timer:
            self.timer.cancel()
            self.timer = None
            if self.own:
                a.ear.tell(**({"fin": True} if self.held else {"cancela": True}))
            elif self.held:
                a.ear.tell(corta=True)
            if not self.held and self.idle and not a.asking and a.hands.when < self.at:
                a.microphone(not a.ear.open)  # not when it was a shortcut, a «stop» or an answer

    def _long(self):
        self.held = True
        self.agent.hands.send(op="parar")  # a pending permission is a «no»: there is a new order
        if self.own:
            self.orders.put("key")

    def press(self, what):
        """«talk» or «stop», from the piece or from Esc twice."""
        a = self.agent
        if not a:
            return
        if what == "talk":
            a.microphone(True)
        elif a.busy or time.time() - a.ended < 1.2:
            a.halt()  # the first of the two Esc may have stopped it already
        else:
            a.microphone(False)
