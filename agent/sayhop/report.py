"""Turns the end of an order into a few words for the person: (state of the piece, text, seconds)."""

from engine.order import ASK, CUT, DENIED, DONE, IGNORED, MISSING, STOPPED

NOT_AN_ORDER = "stop", "Eso no parecía un pedido", 2
SHORT = {
    IGNORED: NOT_AN_ORDER,
    DENIED: ("stop", "No lo toqué"),
    STOPPED: ("stop", "Me detuve"),
    CUT: ("stop", "Me faltó el final de la frase. Dímela de nuevo", 5),
}


def steps(n):
    return f"Listo · {n} paso{'s' if n != 1 else ''}" if n else "Ya estaba así"


def report(order):
    end = order.end
    if end == DONE:
        return "ok", steps(order.done)
    if end in SHORT:
        return SHORT[end]
    for start, words in ((MISSING, "No veo aquí: "), (ASK, "")):
        if end.startswith(start):
            return "stop", words + end.removeprefix(start)[:140], 6
    return "stop", "No pude: " + end[:120], 6
