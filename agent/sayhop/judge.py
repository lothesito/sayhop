"""Asks Jev the short questions of the product, and remembers the answers while an order lasts."""

import providers
from engine import models

from . import questions as Q
from .meanwhile import THEN
from .settings import ALLOWED, SAID
from .site import spoken

OPENS, REPLACES, WHOLE, SAME_PAGE, MEANWHILE = 0.5, 0.7, 0.5, 0.5, 0.6  # how sure it has to be


class Judge:
    def __init__(self, ledger):
        self.ledger = ledger
        self.known = {}

    def reset(self):
        self.known = {}

    def ask(self, questions, role="decide", model=models.JEV, **state):
        answer = providers.lines(role).ask(models.DECISIONS, dict(model=model, state=state, questions=questions))
        self.ledger.paid(answer)
        return answer["answers"]

    def _sure(self, name, question, **state):
        """How sure Jev is of a yes. Any failure counts as a no."""
        key = name, *state.values()
        if key not in self.known:
            try:
                self.known[key] = self.ask({name: question}, **state)[name]["noul"]
            except Exception as x:
                self.ledger.failed(name, x)
                return 0
        return self.known[key]

    def asked_for(self, phrase, before, button, of, screen, written=""):
        """Did the person ask for this very button? `written` is what the agent wrote and where: a good message to the wrong person was not asked for."""
        about = dict(escrito=written or "nada", boton=button, de=of, pantalla=screen)
        return self._sure("dicho", Q.SAID, frase=phrase, pidio_antes=before or "nada", **about) >= ALLOWED

    def opens(self, phrase, item, program):
        return self._sure("abrir", Q.OPEN, frase=phrase, item=item, programa=program) >= OPENS

    def replaces(self, phrase):
        return self._sure("reemplaza", Q.REPLACE, frase=phrase) >= REPLACES

    def whole(self, phrase, url):
        """Does opening that address do everything that the person asked for?"""
        return self._sure("todo", Q.WHOLE, frase=phrase, hecho="se abrió " + spoken(url)) >= WHOLE

    def follows(self, phrase, before):
        """How likely it is that the phrase needs what happened before to make sense."""
        return self._sure("sigue", Q.FOLLOWS, frase=phrase, antes=before)

    def tab(self, phrase, tabs):
        """The one of those tabs that the person wants, or None when it is better to open an address. Only with the titles it found the page 51 times of 51.
        With the address that another model wrote, 44: for a name that the ear wrote wrong, that address is wrong too."""
        options = {f"t{i}": Q.tab(t.title) for i, t in enumerate(tabs)}
        asked = dict(type="choice", instructions=Q.TAB, criteria={**options, "ninguna": Q.NEW_TAB})
        answer = self.ask(dict(pestana=asked), frase=phrase)["pestana"]
        chosen, sure = answer["choice"], answer["probabilities"].get(answer["choice"], 0)
        return None if chosen == "ninguna" or sure < SAME_PAGE else tabs[int(chosen[1:])]

    def meanwhile(self, phrase, doing):
        """What a phrase is that was heard while the computer was `doing` something. A doubt waits: that loses nothing."""
        answer = self.ask(dict(que=Q.MEANWHILE), frase=phrase, haciendo=doing)["que"]
        what = answer["choice"]
        return what if answer["probabilities"].get(what, 0) >= MEANWHILE else THEN

    def told(self, phrase, fact):
        return self._sure("dijo", Q.TOLD, frase=phrase, dato=fact) >= SAID

    def site(self, phrase):
        found = self.ask(dict(sitio=Q.SITE), role="extract", model=models.EXTRACT, frase=phrase)["sitio"]
        return (found.get("value") or "").strip(" .,")
