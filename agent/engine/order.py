"""One order of the person inside a window: what was asked, what was done and how it ended."""

import time
from dataclasses import dataclass, field

from .gesture import CLICK

DONE = "listo"
STOPPED = "parado"
DENIED = "sin permiso"
IGNORED = "ignorado"
CUT = "espera el resto de la frase"
MISSING = "no está: "  # and what
ASK = "pregunta: "  # and the question


@dataclass
class Step:
    what: str
    failed: str = ""  # why, when it could not be done


@dataclass
class Order:
    phrase: str
    before: str = ""  # what the person asked in this window until now
    earlier: list = field(default_factory=list)  # what was done in this window for the phrases before this one
    gesture: str = CLICK  # the first one: see gesture.py
    spoken: str = ""  # the words of the person, when the phrase was written by a model
    notes: list = field(default_factory=list)  # what is done, in words for the models
    steps: list = field(default_factory=list)
    fired: set = field(default_factory=set)  # what already sent, paid or deleted: never twice
    written: dict = field(default_factory=dict)  # field → what the agent wrote there and nobody sent yet
    asked: str = ""  # the button that the person did not allow
    began: float = field(default_factory=time.time)
    first_click: float = 0  # when
    end: str = ""
    usd: float = 0
    errors: list = field(default_factory=list)

    def next(self, phrase, spoken=""):
        """The order that comes after this one in the same window: «no, the other one» makes sense."""
        before = " / ".join(p for p in (self.before, self.phrase) if p)
        return Order(phrase, before, self.told, spoken=spoken, written=self.written)

    def step(self, what):
        """A new one, about to be done."""
        self.steps.append(Step(what))
        return self.steps[-1]

    @property
    def told(self):
        """All that was done in this window, for the planner: «not that one» may be about any of it."""
        return self.earlier + self.notes

    @property
    def done(self):
        return sum(not s.failed for s in self.steps)
