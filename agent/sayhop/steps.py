"""An order that is more than one action in one program: it crosses programs, or the person wants to know something. The director says what comes next and this does it, one thing after another."""

import collections
import re
import time
from typing import NamedTuple

from engine.page import FORGET
from engine.patience import Stopped
from language import say
from platforms import here

from . import director, memory, web
from .report import not_an_order, steps, stopped
from .routes import opens_something
from .settings import MANY, SETTLE, STEPS
from .site import address

TALK = 3  # exchanges that are remembered
LOADING = 1.2  # seconds more for a window that is still empty


class Told(NamedTuple):
    """What the person said, and what they were told."""

    phrase: str
    answer: str
    asked: bool  # it was a question
    when: float

    def __str__(self):
        return f"la persona dijo «{self.phrase}» y tú {'preguntaste' if self.asked else 'respondiste'} «{self.answer}»"


class Finished(NamedTuple):
    """An order that ended without an answer or a question."""

    phrase: str
    did: str
    end: str
    when: float

    def __str__(self):
        return f"la persona pidió «{self.phrase}»{self.did and f', tú hiciste: {self.did}'}, y terminó así: «{self.end}»"


def reading_time(text):
    return min(45, max(8, len(text) / 11))


class Steps:
    def __init__(self, session):
        self.s = session
        self.first = None  # (scene, step) that was worked out before the person ended
        self.talk = collections.deque(maxlen=TALK)  # Told and Finished
        self.scene = None

    # --- the conversation
    def wants(self, way):
        """Is this order for here? After an answer or a question, what is not clearly for another place goes on with it."""
        if way.many >= MANY or way.know >= MANY:
            return True
        last = self.talk and self._recent()
        if last and isinstance(last[-1], Told) and (last[-1].asked or way.to == "aqui"):
            return True
        if way.to in self.s.routes.actions:  # the volume, or the dialog that is open: nothing from before is missing
            return False
        return way.follows >= MANY and not (way.to == "aqui" and self.s.worker.last)  # the engine knows what it did in this same window

    def _recent(self):
        return [t for t in self.talk if time.time() - t.when < FORGET]

    def before(self):
        """What was said and done just before, for whoever has to understand «no, in the other one»."""
        return "; después ".join(map(str, self._recent()))

    def _tell(self, text, asked=False):
        self.talk.append(Told(self.scene.phrase, text, asked, time.time()))
        return "answer", text, reading_time(text)

    def finished(self, phrase, told):
        """Keeps how an order ended: the next phrase may correct it."""
        if told[0] != "answer":
            did = "; ".join(self.scene.done) if self.scene and self.scene.phrase == phrase else ""
            self.talk.append(Finished(phrase, did, told[1], time.time()))

    # --- one thing after another
    def run(self, heard, touched):
        """Returns what to tell the person. `touched()` says whether they want it to stop."""
        try:
            return self._run(heard, touched)
        except Stopped:
            return stopped()

    def _run(self, heard, touched):
        s, phrase = self.s, heard.text
        s.ahead.ready()
        if touched():
            return stopped()
        s.ahead.stop()
        s.worker.chooser.forget()
        s.spoken = phrase  # the permission to send or pay comes only from the words of the person
        self.heard, self.scene = heard, self._scene(phrase)
        ready, self.first = self.first, None
        for _ in range(STEPS):
            s.page.tree and s.page.see_all()
            self._look(self.scene)
            try:
                what, text = ready[1] if ready and ready[0] == self.scene else self._next(self.scene)
            except director.NoAnswer:
                return "stop", say("I could not think of the next step"), 5
            ready = None
            if touched():
                return stopped()
            print("step:", what, text if what in ("paso", "busca") else f"({len(text)} letters)", flush=True)
            if end := self.DO[what](self, text):
                return end
            if touched():
                return stopped()
        return "stop", say("It took too many steps, and I stopped"), 5

    def prepare(self, phrase):
        """Thinks the first step while the person may still be talking. It counts only if the phrase ends there and nothing changed on screen."""
        s, self.first = self.s, None
        if not self.wants(s.routes.answer(phrase)):
            return
        scene = self._scene(phrase)
        self._look(scene)
        try:
            self.first = scene, self._next(scene)
        except (director.NoAnswer, Stopped):
            return
        what, text = self.first[1]
        if what == "paso":
            s.routes.think(text)

    def _next(self, scene):
        return self.s.think(lambda: director.following(scene, self.s.ledger.paid))

    def _scene(self, phrase):
        return director.Scene(phrase, about=memory.read(), before=self.before())

    def _look(self, scene):
        s, called = self.s, self.s.routes.called
        now = s.desktop.focused()
        scene.windows = sorted({called(w) for w in s.desktop.windows() if w.app})
        scene.name = f"{called(now)} · {now.title[:80]}" if now else ""
        scene.seen = s.page.text if s.page.tree else ""

    # --- what the director may say
    def _step(self, text):
        s, scene = self.s, self.scene
        s.bar("work", text)
        s.judge.reset()
        before, way = s.desktop.focused(), s.routes.answer(text)
        if not s.page.tree:
            s.read_now()
        state, said, *_ = s.do(way, text, self.heard) or ("ok", "")
        if state != "ok":
            return state, (say("I did {} of the steps. ", len(scene.done)) if scene.done else "") + said, 7
        scene.done.append(text)
        if opens_something(way.to):
            s.wait_window(before, way)
        time.sleep(SETTLE)
        s.read_now()

    def _wait(self, _):
        time.sleep(LOADING)
        self.s.read_now()

    def _search(self, text):
        s, scene = self.s, self.scene
        s.bar("work", say("Looking up: {}", text))
        if web.available():
            scene.found += (s.think(lambda: web.search(text, s.ledger.paid)) or f"no se pudo buscar «{text}»") + "\n"
            scene.done.append(f"buscar en internet «{text}»")
            return
        before = s.desktop.focused()
        here.open_url(address(text))
        scene.done.append(f"abrir en el navegador la búsqueda «{text}»")
        s.wait_page(before)
        s.read_now()

    def _remember(self, text):
        """Only what the person said: a page must not be able to write here."""
        scene = self.scene
        said = f"{scene.before}. Ahora la persona dijo «{scene.phrase}»" if scene.before else scene.phrase
        if self.s.judge.told(said, text):
            memory.add(text)
            scene.about = memory.read()
        scene.done.append(f"recordar que {text}")

    def _point(self, text):
        if (m := re.match(r"\[(\d+)\]\s*(.*)", text)) and self.s.point(int(m[1])):
            text = m[2] or say("It is here")
        text = re.sub(r"\[\d+\]\s*", "", text)
        return self._tell(text[:1].upper() + text[1:])

    def _answer(self, text):
        return self._tell(text)

    def _ask(self, text):
        return self._tell(text, asked=True)

    def _ready(self, _):
        return "ok", steps(len(self.scene.done))

    def _nothing(self, _):
        return not_an_order()

    DO = dict(
        paso=_step,
        espera=_wait,
        busca=_search,
        recuerda=_remember,
        señala=_point,
        responde=_answer,
        pregunta=_ask,
        listo=_ready,
        nada=_nothing,
    )
