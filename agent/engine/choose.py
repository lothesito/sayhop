"""Jev as the one that calls the tools: it gets the window as data (kind, name, owner, state, value, action) and picks one element.

It does not write. What goes in a field comes from the phrase itself, through a model that only extracts."""

import re
import threading
import time
from typing import NamedTuple

import providers

from . import models
from .gesture import Gesture
from .words import bare

FRESH = 1.5  # seconds that what was read while the person talked is still good

# The reasons not to touch anything. The models know them by these names.
DONE, NOT_FOR_ME, CUT, MISSING, AMBIGUOUS, DO_NOT = "terminado", "no_es_para_mi", "falta_dato", "no_existe", "ambiguo", "no_hacer"
REASONS = {
    DONE: "Todo lo que pide la frase ya está hecho o ya está así en la pantalla: no falta ningún paso.",
    NOT_FOR_ME: "No le pide nada a la computadora: le habla a otra persona, cuenta, comenta, se queja o piensa en voz alta. Nombrar cosas de la pantalla no lo convierte en pedido.",
    CUT: "La frase se corta antes del dato principal: falta el nombre, el valor o el objeto, y sin eso no se sabe qué hacer.",
    MISSING: "Pide un nombre, una opción o una función concreta que no aparece en la pantalla, y ningún elemento de ella parece llevar a eso.",
    AMBIGUOUS: "Lo pedido puede ser dos o más elementos distintos de la pantalla igual de probables, y elegir mal importa.",
    DO_NOT: "Lo único que pide es NO hacer algo o esperar, o pone una condición que en la pantalla no se cumple.",
}
NEXT = "Eres las manos de una persona en su computadora y oyes todo lo que dice, también lo que no va para ti. ¿Cuál es la siguiente acción? Elige el elemento que hay que tocar o rellenar ahora: el del primer paso que falta. Salta lo que ya está como se pide. Si la persona se corrige, primero deshaz lo que hiciste por la frase anterior y ya no quiere, y después haz lo nuevo. Si no toca hacer nada, elige el motivo. Tocar algo que nadie pidió es peor que preguntar."
TOUCH = dict(
    type="noul",
    instructions="¿La persona le está pidiendo a la computadora, ahora mismo, una o varias acciones concretas que se pueden empezar en esta pantalla sin adivinar?",
    criteria={
        "true": "Sí: es un pedido para la computadora, se puede empezar aquí y se sabe cuál es el primer paso.",
        "false": "No: es charla, está incompleto, no existe, es ambiguo, pide esperar o pide no hacerlo.",
    },
)
FINISHED = dict(
    type="noul",
    instructions="Compara lo que pide la frase, parte por parte, con lo ya hecho y con la pantalla de ahora. ¿Ya se cumplió todo y no falta ninguna acción? Un número tiene que ser exactamente el pedido.",
    criteria={
        "true": "Sí: cada cosa pedida ya se hizo o la pantalla ya la muestra así. Si pidió abrir, entrar o ver algo, ya está abierto.",
        "false": "No: falta al menos una cosa pedida, un dato por escribir o una opción por elegir.",
    },
)


class Choice(NamedTuple):
    what: str | None  # «e12», one of REASONS, or None when Jev did not answer
    sure: float = 0
    finished: float | None = None  # how sure it is that nothing is missing; only after the first step

    @property
    def element(self):
        return int(self.what[1:]) if self.what and self.what not in REASONS else None


# --- the window as data


def as_data(text):
    """The text of the window → ({number: element}, loose texts)."""
    found, loose, section = {}, [], ""
    for line in text.split("\n"):
        if line.startswith("# "):
            section = line[2:].strip()
        marks = list(re.finditer(r"\[(\d+)\]\s*", line))
        outside = (line[: marks[0].start()] if marks else line).strip(" ·#")
        if outside and not marks:
            loose.append(outside[:160])
        for mark, end in zip(marks, [m.start() for m in marks[1:]] + [len(line)]):
            e = _element(line[mark.end() : end].strip(" ·"), line[mark.end() :])
            if outside and "contiene" not in e:
                e["junto_a"] = outside[:70]
            if section:
                e["seccion"] = section[:50]
            found[int(mark[1])] = e
    return found, loose


def _element(text, rest):
    if text.startswith("fila"):
        holds = re.sub(r"^fila[^:]*:\s*", "", text)[:140] or re.sub(r"\[\d+\]", "", rest)[:140]
        return dict(
            tipo="fila", accion="clic: abre o elige la fila", contiene=holds, **(dict(estado="marcada") if "(marcada)" in text[:16] else {})
        )
    if text.startswith("campo"):
        m = re.match(r"campo «(.*?)» (?:tiene escrito «(.*?)»|vacío)", text)
        return dict(tipo="campo", accion="escribir", nombre=m[1] if m else text[6:60], valor=(m[2] or "") if m else "")
    m = re.match(r"(?:(\S[^«]*?) )?«(.*?)»(?: de (.*?))?( \(marcado\))?( \(desactivado\))?(?: ·|$)", text)
    e = dict(tipo=(m[1] or "texto") if m else "botón", accion="clic", nombre=(m[2] if m else text)[:90])
    if m and m[3]:
        e["de"] = m[3][:60]
    for state in ("marcado", "desactivado"):
        if f"({state})" in text:
            e["estado"] = state
    return e


def question(text, phrase, before, done, earlier):
    """`before` is what the person asked before; `earlier`, what was done for it."""
    elements, loose = as_data(text)
    options = {f"e{n}": e for n, e in elements.items()}
    state = dict(frase=phrase, pidio_antes=before or "nada", ya_hecho=done or "nada")
    if earlier:
        state["hiciste_por_la_frase_anterior"] = earlier  # for «no, not that one» or «take me out of there»
    state["pantalla"] = dict(textos=loose, elementos=[dict(id=k, **v) for k, v in options.items()])
    questions = dict(
        accion=dict(type="choice", instructions=NEXT, criteria={**options, **REASONS}),
        tocar=TOUCH,
        **(dict(cumplido=FINISHED) if done else {}),
    )
    return dict(model=models.JEV, state=state, questions=questions)


def read(answers):
    action = answers["accion"]
    what, sure = action["choice"], action["probabilities"].get(action["choice"], 0)
    return Choice(
        what,
        sure if what in REASONS else min(sure, answers["tocar"]["noul"]),
        answers["cumplido"]["noul"] if "cumplido" in answers else None,
    )


# --- asking


def with_other_quotes(phrase):
    """The transcription writes straight quotes. The model that copies a text out of the phrase left a bar where they were."""
    return re.sub(r'"([^"]*)"', r"«\1»", phrase).replace('"', "")


def dictation(phrase, fields):
    """The question for the text of each field. `fields` is {id: name}."""
    ask = "Texto exacto que la persona quiere poner en el campo «{}». Si se corrige, lo último que dijo. Nulo si no lo dijo."
    questions = {i: dict(type="extract_text", instructions=ask.format(name)) for i, name in fields.items()}
    return dict(model=models.EXTRACT, state=dict(frase=with_other_quotes(phrase)), questions=questions)


class Dictated:
    """What the person wants to write in each field of the window. It is asked in the background."""

    def __init__(self, phrase, els, ledger):
        self.fields = {(e.name, e.owner) for e in els.values() if e.editable}
        self._found = {}
        self._job = None
        if self.fields:
            fields = {f"c{i}": (e.name, e.owner) for i, e in els.items() if e.editable}
            self._job = threading.Thread(target=self._ask, args=(phrase, fields, ledger), daemon=True)
            self._job.start()

    def covers(self, els):
        return {(e.name, e.owner) for e in els.values() if e.editable} <= self.fields

    def text_for(self, e):
        """Empty when the person did not say it clearly."""
        if self._job:
            self._job.join(3)
        value, missing = self._found.get((e.name, e.owner), (None, 1))
        return (value or "").strip(' .,;:«»"“”') if missing <= 0.4 else ""

    def _ask(self, phrase, fields, ledger):
        body = dictation(phrase, {i: name or owner for i, (name, owner) in list(fields.items())[:20]})
        for _ in range(2):
            try:
                answer = providers.lines("extract").ask(models.DECISIONS, body)
                ledger.paid(answer)
                for i, field in fields.items():
                    a = answer["answers"].get(i) or {}
                    self._found[field] = a.get("value"), a.get("p_null", 0) or 0
                return
            except Exception as x:
                ledger.failed("text", x)


class Guess(NamedTuple):
    """The first choice, worked out before the person ends the phrase."""

    phrase: str
    text: str
    choice: Choice
    dictated: Dictated
    gesture: Gesture
    when: float


class Chooser:
    def __init__(self, ledger):
        self.ledger = ledger
        self.guess = None

    def forget(self):
        self.guess = None

    def prepare(self, order, page):
        """With the words heard so far. It is good only if the phrase ends there and the window is still the same."""
        dictated = Dictated(order.phrase, page.els, self.ledger)
        gesture = Gesture(order, self.ledger)
        self.guess = Guess(bare(order.phrase), page.text, self._ask(order, page.text, []), dictated, gesture, time.time())

    def is_fresh(self, phrase):
        g = self.guess
        return bool(g) and g.phrase == bare(phrase) and time.time() - g.when < FRESH

    def _guessed(self, order, page):
        g = self.guess
        return g if g and (g.phrase, g.text) == (bare(order.phrase), page.text) else None

    def choose(self, order, page, done):
        """What to touch now, or why nothing."""
        guess = None if done else self._guessed(order, page)
        return guess.choice if guess else self._ask(order, page.text, done)

    def dictated(self, order, page):
        guess = self._guessed(order, page)
        return guess.dictated if guess else Dictated(order.phrase, page.els, self.ledger)

    def gesture(self, order, page):
        guess = self._guessed(order, page)
        return guess.gesture if guess else Gesture(order, self.ledger)

    def _ask(self, order, text, done):
        body = question(text, order.phrase, order.before, done, order.earlier)
        for _ in range(2):
            try:
                answer = providers.lines("decide").ask(models.DECISIONS, body)
                self.ledger.paid(answer)
                return read(answer["answers"])
            except Exception as x:
                self.ledger.failed("choose", x)
        return Choice(None)
