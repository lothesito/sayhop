"""An order that is more than one action in one program: it crosses programs, or the person wants to know something. The director says what comes next and this does it, one thing after another."""
import re
import time

from platforms import here

from . import director, memory, web
from .routes import address, opens_something
from .settings import FORGET, MANY, SAID, SETTLE, STEPS

LOADING = 1.2  # seconds more for a window that is still empty


def reading_time(text): return min(45, max(8, len(text) / 11))


class Steps:
    def __init__(self, session): self.s = session; self.first = self.last = None  # last: (what they said, what was answered, was it a question, when)

    # --- the conversation
    def wants(self, way):
        """Is this order for here? After an answer or a question, what is not clearly for another place goes on with it."""
        if way.many >= MANY or way.know >= MANY: return True
        return bool(self._recent()) and (self.last[2] or way.to == "aqui")
    def _recent(self): return self.last if self.last and time.time() - self.last[3] < FORGET else None
    def _before(self):
        if not (x := self._recent()): return ""
        return f"la persona dijo «{x[0]}» y tú " + ("preguntaste" if x[2] else "respondiste") + f" «{x[1]}»"
    def _told(self, text, question=False): self.last = (self.scene.phrase, text, question, time.time())

    # --- one thing after another
    def run(self, phrase, m, released, touched):
        """Returns what to tell the person."""
        s = self.s; s.ahead.ready()
        if touched(): return "stop", "Me detuve"
        s.ahead.stop(); s.pre = None; s.spoken = phrase; self.m, self.released = m, released  # the permission to send or pay comes only from the words of the person
        self.scene = self._scene(phrase); first, self.first = self.first, None
        for _ in range(STEPS):
            self._look(self.scene)
            try: what, text = first[1] if first and first[0] == self.scene else director.following(self.scene, s._paga)
            except director.NoAnswer: return "stop", "No pude pensar el paso que sigue", 5
            first = None
            if touched(): return "stop", "Me detuve"
            print("step:", what, text if what in ("paso", "busca") else f"({len(text)} letters)", flush=True)
            if end := getattr(self, "_" + what.replace("ñ", "n"))(text): return end
            if touched(): return "stop", "Me detuve"
        return "stop", "Eran demasiados pasos y me detuve", 5
    def prepare(self, phrase):
        """Thinks the first step while the person may still be talking. It counts only if the phrase ends there and nothing changed on screen."""
        s = self.s; self.first = None
        if not self.wants(s.routes.answer(phrase)): return
        scene = self._scene(phrase); self._look(scene)
        try: step = director.following(scene, s._paga)
        except director.NoAnswer: return
        self.first = scene, step
        if step[0] == "paso": s.routes.think(step[1])
    def _scene(self, phrase): return director.Scene(phrase, about=memory.read(), before=self._before())
    def _look(self, scene):
        s = self.s; now = s.desktop.focused(); name = s.routes.called
        scene.windows = sorted({name(w) for w in s.desktop.windows() if w.app}); scene.name = f"{name(now)} · {now.title[:80]}" if now else ""; scene.seen = s.texto if s.arbol else ""

    # --- what the director may say
    def _paso(self, text):
        s = self.s; s.bar("work", text); s.judge.reset(); before = s.desktop.focused(); way = s.routes.answer(text)
        if not s.arbol: s.read_now()
        state, said, *_ = s._one(way, text, {**self.m, "texto": text}, self.released) or ("ok", "")
        if state != "ok": return state, (f"Hice {len(self.scene.done)} de los pasos. " if self.scene.done else "") + said, 7
        self.scene.done.append(text)
        if opens_something(way.to): s._wait_window(before and (before.id, before.title), way.to == "web")
        time.sleep(SETTLE); s.read_now()
    def _espera(self, _): time.sleep(LOADING); self.s.read_now()
    def _busca(self, text):
        self.s.bar("work", f"Busco: {text}")
        if web.available(): self.scene.found += (web.search(text, self.s._paga) or f"no se pudo buscar «{text}»") + "\n"; self.scene.done.append(f"buscar en internet «{text}»"); return
        before = self.s.desktop.focused(); here.open_url(address(text)); self.scene.done.append(f"abrir en el navegador la búsqueda «{text}»"); self.s._wait_window(before and (before.id, before.title), True); self.s.read_now()
    def _recuerda(self, text):
        """Only what the person said: a page must not be able to write here."""
        said = f"{self.scene.before}. Ahora la persona dijo «{self.scene.phrase}»" if self.scene.before else self.scene.phrase
        if self.s.judge.told(said, text) >= SAID: memory.add(text); self.scene.about = memory.read()
        self.scene.done.append(f"recordar que {text}")
    def _senala(self, text):
        if (n := re.match(r"\[(\d+)\]\s*(.*)", text)) and self.s.point(int(n[1])): text = n[2] or "Es aquí"
        return self._responde(re.sub(r"\[\d+\]\s*", "", text))
    def _responde(self, text): self._told(text); return "answer", text, reading_time(text)
    def _pregunta(self, text): self._told(text, True); return "answer", text, reading_time(text)
    def _listo(self, _): n = len(self.scene.done); return "ok", f"Listo · {n} paso{'s' if n != 1 else ''}" if n else "Ya estaba así"
    def _nada(self, _): return "stop", "Eso no parecía un pedido", 2
