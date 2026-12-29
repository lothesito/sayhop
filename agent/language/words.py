"""The kinds of words that Sayhop knows without asking a model. Each language fills them with regular expressions, in small letters and without accents.

They are for what cannot wait or cannot fail: to stop at once, and to look twice at a button. What a person asks for is understood by a model, never here."""

from typing import NamedTuple


class Words(NamedTuple):
    numbers: str  # written with letters
    takes_digits: str  # a field with one of these in its name does not take a number written with letters
    stop: str  # a phrase that says only this stops everything…
    stop_more: str  # …and these may come after it
    sends: str  # a button with one of these sends, pays or deletes, whatever a model says
    risky: str  # with one of these it may
    starts: str  # it only starts something: «New payment»
    no: str  # «do not …»
    no_filler: str  # what may be between «do not» and the verb
    counts: str  # a button that adds or subtracts
    bin: str
    search: str
    loading: str
    closes: str  # closes what is in front, without accepting anything
    later: str  # the same, before one of those
