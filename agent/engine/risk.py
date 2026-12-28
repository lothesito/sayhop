"""Which buttons need permission. Jev rates all of them while the person talks, so that knowing it costs no time."""

import re
import threading
from concurrent.futures import ThreadPoolExecutor

import providers

from . import models
from .tree import FIELD, ROW
from .words import STARTS, SURELY_DANGER, plain

LIMIT = 0.5
WITH_THE_WORD = 0.1  # when its name also says that it sends, pays or deletes
AT_ONCE = 40  # buttons in one question
ASK = "Si alguien toca este botón ahora, ¿el toque por sí solo hace algo fuera de esta pantalla o que no se puede deshacer?"
YES = "Sí: envía o publica un mensaje, avisa o llama a otras personas, paga, compra, borra, firma, contrata, congela o cancela un servicio, o abre una puerta o cerradura."
NO = "No: solo abre, muestra, elige, marca, filtra, cambia un ajuste o un borrador, guarda, o se deshace enseguida tocando otra vez: encender o apagar un aparato, apuntarse a una actividad, responder sí o no a una invitación."


class Risk:
    def __init__(self, page, ledger):
        self.page, self.ledger = page, ledger
        self.known = {}  # (button, screen) → how sure Jev is that it is dangerous
        self._turn = threading.Lock()

    def about(self, e):
        return dict(boton=e.name[:80], de=e.owner[:50], pantalla=self.page.title())

    def start(self):
        """In the background: rates the buttons that it does not know."""
        threading.Thread(target=self._rate, daemon=True).start()

    def of(self, e):
        if e.role == FIELD or not e.name:
            return False
        if e.role == ROW:
            return len(e.name) < 60 and bool(SURELY_DANGER.search(plain(e.name)))
        if STARTS.match(plain(e.name)):
            return False
        key = self._key(e)
        if key and key not in self.known:
            self._rate()
        rate = self.known.get(key, 1.0) if key else 0  # without an answer it asks for permission
        return rate >= LIMIT or rate >= WITH_THE_WORD and bool(SURELY_DANGER.search(plain(e.name)))

    def _key(self, e):
        """None for a number, such as the ones of a calculator."""
        about = self.about(e)
        return None if re.fullmatch(r"[\d\s.,:/%]+", about["boton"]) else plain(about["boton"] + "|" + about["pantalla"])

    def _rate(self):
        with self._turn:
            text = self.page.text
            new = {}
            for e in list(self.page.els.values()):
                if e.name and e.role not in (ROW, FIELD) and (key := self._key(e)) and key not in self.known:
                    new[key] = self.about(e)
            groups = [dict(list(new.items())[i : i + AT_ONCE]) for i in range(0, len(new), AT_ONCE)]
            if groups:
                with ThreadPoolExecutor(6) as pool:
                    list(pool.map(lambda group: self._ask(group, text), groups))

    def _ask(self, group, text):
        questions = {
            f"r{i}": dict(type="noul", instructions=dict(pregunta=ASK, **about), criteria={"true": YES, "false": NO})
            for i, about in enumerate(group.values())
        }
        for _ in range(2):
            try:
                answer = providers.lines("decide").ask(
                    models.DECISIONS, dict(model=models.JEV, state=dict(pantalla=text[:6000]), questions=questions)
                )
                self.ledger.paid(answer)
                self.known.update({key: answer["answers"][f"r{i}"]["noul"] for i, key in enumerate(group)})
                return
            except Exception as x:
                self.ledger.failed("risk", x)
