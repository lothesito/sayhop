"""The piece on screen, and the mouse around it."""

import threading
import unittest
from types import SimpleNamespace
from unittest import mock

from engine import hands as engine_hands
from platforms.base import Desktop, Output, Window
from sayhop.bar import Bar
from sayhop.hands import Hands


class FullScreen(unittest.TestCase):
    """Our own piece goes away under a window that takes the whole monitor."""

    def test_only_a_window_as_big_as_the_monitor(self):
        for size, full in (((1920, 1200), True), ((1920, 1160), False), ((960, 1200), False), (None, False)):
            d = mock.Mock(focused=lambda: size and Window(1, "a", "a", "", 1, size), output=lambda: Output("eDP-1", 0, 0, 1920, 1200))
            self.assertEqual(Desktop.full_screen(d), full, size)

    def test_the_piece_is_told_once_per_change(self):
        bar = Bar.__new__(Bar)
        bar.last = ("idle", "", 0)
        bar.mic = bar.covered = False
        bar.window = None
        sent = []
        bar.send = lambda **l: sent.append(l["words"]["covered"])
        full = iter([False, True, True, False])
        bar.watch(mock.Mock(changes=lambda: range(4), full_screen=lambda: next(full)))
        self.assertEqual(sent, [True, False])


class OnTheDesktop(unittest.TestCase):
    """The engine speaks of places in the window; the hands move over the whole desktop, where our piece may be in the way."""

    def ask(self, **order):
        hands = Hands.__new__(Hands)
        hands._turn = threading.Lock()
        hands.screen = SimpleNamespace(x=100, y=20, w=800, h=600)
        self.moved_away = []
        hands.bar = SimpleNamespace(box=lambda s: (480, 20, 60, 30), away=lambda what: self.moved_away.append(1) or what())
        with mock.patch.object(engine_hands.Hands, "__call__", lambda hands, **m: m):
            return hands(**order)

    def test_both_ends_of_a_drag(self):
        sent = self.ask(op="arrastrar", x=10, y=200, hasta=[300, 400])
        self.assertEqual((sent["x"], sent["y"], sent["hasta"], self.moved_away), (110, 220, [400, 420], []))

    def test_our_piece_goes_away_from_either_end(self):
        for start, end in (((400, 10), (10, 300)), ((10, 300), (400, 10))):
            self.ask(op="arrastrar", x=start[0], y=start[1], hasta=list(end))
            self.assertEqual(self.moved_away, [1], (start, end))


if __name__ == "__main__":
    unittest.main()
