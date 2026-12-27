"""Asks Jev the short questions of the product and remembers the answers while an order lasts."""
import decision_meta as M
import nube

from . import questions as Q


class Judge:
    def __init__(self, paid, failed): self.paid, self.failed = paid, failed; self.known = {}  # paid(answer) adds up the cost; failed(what, error) keeps a note
    def reset(self): self.known = {}

    def ask(self, questions, role="decide", model=M.JEV, **state):
        j = M.pide(nube.conexion(role), dict(model=model, state=state, questions=questions)); self.paid(j); return j["answers"]

    def _yes(self, what, key, body):
        """How sure Jev is of a yes. Any failure counts as a no."""
        if (what, key) not in self.known:
            try: j = M.pide(nube.conexion("decide"), body); self.paid(j); self.known[what, key] = next(iter(j["answers"].values()))["noul"]
            except Exception as x: self.failed(what, x); return 0
        return self.known[what, key]

    def said(self, phrase, before, button, of, screen):
        """Did the person ask for this very button?"""
        return self._yes("said", (phrase, before, button, of, screen), Q.said_body(phrase, before, button, of, screen))
    def opens(self, phrase, item, program):
        return self._yes("open", (phrase, item), dict(model=M.JEV, state=dict(frase=phrase, item=item, programa=program), questions=dict(abrir=Q.OPEN)))
    def replaces(self, phrase):
        return self._yes("replace", phrase, dict(model=M.JEV, state=dict(frase=phrase), questions=dict(reemplaza=Q.REPLACE)))
    def site(self, phrase):
        a = self.ask(dict(sitio=Q.SITE), role="extract", model=M.EXT, frase=phrase); return (a["sitio"].get("value") or "").strip(" .,")
