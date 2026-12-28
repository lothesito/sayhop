"""Asks Jev the short questions of the product and remembers the answers while an order lasts."""
import queue
import time
from http.client import HTTPException

import decision_meta as M
import nube

from . import questions as Q


IDLE = 20  # seconds that an unused connection is trusted


class Lines:
    """Open connections, ready for the next question: opening one takes longer than many answers."""
    def __init__(self, role): self.role = role; self.free = queue.LifoQueue()
    def open(self, n):
        """Has n of them ready."""
        for _ in range(n - sum(time.time() - t < IDLE / 2 for _, t in list(self.free.queue))): c = nube.conexion(self.role); c.warm(); self.free.put((c, time.time()))
    def _ready(self):
        while True:
            try: c, used = self.free.get_nowait()
            except queue.Empty: return None
            if time.time() - used < IDLE: return c
    def ask(self, body):
        if c := self._ready():
            try: return self._send(c, body)
            except (OSError, HTTPException): pass  # the provider closed it meanwhile
        return self._send(nube.conexion(self.role), body)
    def _send(self, c, body): j = M.pide(c, body); self.free.put((c, time.time())); return j


class Judge:
    def __init__(self, paid, failed): self.paid, self.failed = paid, failed; self.known = {}; self.lines = {r: Lines(r) for r in ("decide", "extract")}  # paid(answer) adds up the cost; failed(what, error) keeps a note
    def reset(self): self.known = {}

    def warm(self): [line.open(2) for line in self.lines.values()]  # a phrase may be heard in two parts, and each part asks

    def ask(self, questions, role="decide", model=M.JEV, **state):
        j = self.lines[role].ask(dict(model=model, state=state, questions=questions)); self.paid(j); return j["answers"]

    def _yes(self, what, key, body):
        """How sure Jev is of a yes. Any failure counts as a no."""
        if (what, key) not in self.known:
            try: j = self.lines["decide"].ask(body); self.paid(j); self.known[what, key] = next(iter(j["answers"].values()))["noul"]
            except Exception as x: self.failed(what, x); return 0
        return self.known[what, key]

    def said(self, phrase, before, button, of, screen):
        """Did the person ask for this very button?"""
        return self._yes("said", (phrase, before, button, of, screen), Q.said_body(phrase, before, button, of, screen))
    def opens(self, phrase, item, program):
        return self._yes("open", (phrase, item), dict(model=M.JEV, state=dict(frase=phrase, item=item, programa=program), questions=dict(abrir=Q.OPEN)))
    def replaces(self, phrase):
        return self._yes("replace", phrase, dict(model=M.JEV, state=dict(frase=phrase), questions=dict(reemplaza=Q.REPLACE)))
    def told(self, phrase, fact):
        return self._yes("told", (phrase, fact), dict(model=M.JEV, state=dict(frase=phrase, dato=fact), questions=dict(dijo=Q.TOLD)))
    def site(self, phrase):
        a = self.ask(dict(sitio=Q.SITE), role="extract", model=M.EXT, frase=phrase); return (a["sitio"].get("value") or "").strip(" .,")
