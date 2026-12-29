"""Turns the end of an order into a few words for the person: (state of the piece, text, seconds)."""

from engine.order import ASK, CUT, DENIED, DONE, IGNORED, MISSING, STOPPED
from language import say


def not_an_order():
    return "stop", say("That did not sound like an order"), 2


def stopped():
    return "stop", say("I stopped")


SHORT = {
    IGNORED: not_an_order,
    DENIED: lambda: ("stop", say("I did not touch it")),
    STOPPED: stopped,
    CUT: lambda: ("stop", say("I missed the end of the phrase. Say it again"), 5),
}


def steps(n):
    if n == 1:
        return say("Done · 1 step")
    return say("Done · {} steps", n) if n else say("It was already like that")


def report(order):
    end = order.end
    if end == DONE:
        return "ok", steps(order.done)
    if end in SHORT:
        return SHORT[end]()
    if end.startswith(MISSING):
        return "stop", say("I do not see it here: ") + end.removeprefix(MISSING)[:140], 6
    if end.startswith(ASK):
        return "stop", end.removeprefix(ASK)[:140], 6
    return "stop", say("I could not: ") + say(end.removeprefix("error: "))[:120], 6  # the hands say it in English
