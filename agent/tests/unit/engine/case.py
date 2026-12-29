"""A window that only exists here (window.py), for the tests of the engine."""

import unittest
from unittest import mock

from engine.ledger import Ledger
from engine.looks import Looks
from engine.page import Piece
from engine.screen import Screen
from engine.worker import Worker
from platforms import here

from .window import Control, Screenful, Script


def button(name, x=10, y=100, **more):
    return Control("button", name, (x, y, 100, 30), **more)


def field(name, text="", y=200):
    return Control("entry", name, (10, y, 300, 26), text=text)


def says(label):
    return lambda control: setattr(label, "name", f"{control.name}: listo")


class Case(unittest.TestCase):
    """A window with some controls, and a label at the bottom where the buttons say that they were touched."""

    def window(self, *controls, **script):
        """`picks`, `plans`, `risky` and `fields`: see Script. `asked_for` is what the judge says of a risky button; `yes`, the person."""
        self.answers = {k: script.pop(k, False) for k in ("asked_for", "yes")}
        self.label = Control("label", "", (10, 560, 300, 24))
        middle = Control("static", "Ventana de prueba", (300, 330, 300, 24))  # without a text in its middle, the engine reads the picture
        self.desk = Screenful(*controls, middle, self.label)
        self.script = Script(**script)
        self.asks = []
        for control in controls:
            control.does = control.does or says(self.label)
        for patch in (
            mock.patch.object(here, "desktop", self.desk),
            mock.patch.object(here, "frame", self.desk.frame),
            mock.patch.object(here, "popups", lambda: self.desk),
            mock.patch("providers.lines", self.script),
            mock.patch("builtins.print"),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        hands = mock.Mock(side_effect=self.desk.hands, person=self.desk.person)
        self.judged = []
        asked_for = lambda *a: self.judged.append(a) or self.answers["asked_for"]
        judge = mock.Mock(asked_for=asked_for, opens=lambda *a: True, replaces=lambda *a: False)
        ledger = Ledger()
        self.worker = Worker(
            Screen(),
            hands,
            Looks(ledger),
            Piece(lambda screen: (0, 0, 0, 0), lambda: True),
            judge,
            lambda name: self.asks.append(name) or self.answers["yes"],
            ledger,
        )

    def do(self, phrase):
        self.worker.open()
        self.order = self.worker.do(phrase)
        return self.order.end

    @property
    def did(self):
        return self.desk.did
