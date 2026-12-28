"""The voice agent on whatever window has the focus: reads it, acts on it and takes one order at a time.

The decision comes from the measured core (agente_voz → agente_jev → agente_arq → agente). This class only adds what a real desktop needs."""
import json
import queue
import re
import threading
import time

from PIL import ImageDraw

import agente_jev as J
import nube
from agente_voz import Voz
from cerebro import PARAR, plano
from platforms import here
from platforms.base import Gone

from .ahead import Ahead
from .arrange import Unclear
from .ear import Ear
from .judge import Judge
from .live import PIECE, Live
from .report import IGNORED, report
from .routes import Routes, opens_something
from .screen import Moved, Screen, Unreadable
from .settings import ASK_FOR, FORGET, PATIENCE, SAID, SURE
from .steps import Steps

SEARCH = re.compile(r"\b(busc\w*|search|encuentr\w*|pesquis\w*)\b")
NO_TEXT = "no acepta texto"  # what the hands say
UNTOUCHABLE = "no se puede tocar"  # what makes the core plan again
WARM = 3  # seconds before opening new connections


class Closed(Exception): "The window of the order is gone."


def is_stop(phrase): return bool(PARAR.match(plano(phrase).strip()))


def in_one_line(text): return re.sub(r"\s*\n\s*", " ", text.strip())
def addition(old, new):
    """The planner may write the whole document again with something more at the end. Only that is new."""
    return new[len(old):].strip() if old and new.startswith(old + " ") else ""


class Session(Voz):
    def __init__(self, hands, bar, choices):
        self.bar = bar; self.choices = choices; self.grabadora = choices.microphone; self.desktop = here.desktop; self.screen = hands.screen = Screen(); self.judge = Judge(self._paga, self._failed); self.routes = Routes(self.judge); self.steps = Steps(self); self.ahead = Ahead(self._read, self._think)
        self.ear = None; self.busy = self.asking = self.halted = False; self.ended = self.warmed = 0
        self.last = (None, 0)  # window and time of the last order
        self.why = None  # why the window in front cannot be used
        self.now = None  # the element that it touches, or the last one
        self.known = set(); self.fired = set(); self.asked = self.wrote = self.clears = self.spoken = None
        super().__init__(hands, self._ask, espera_permiso=ASK_FOR)
        self.ear = Ear(self.oido, bar.level, live=nube.oido()["api"] == "scribe")
    def _failed(self, what, x): self.errores.append((what, str(x)[:120]))

    # --- the ear and the person
    def _di(self, **m): self.ear.tell(**m) if self.ear else super()._di(**m)
    def _oye(self): return self.ear.next() if self.ear else super()._oye()
    def listen(self, wake): self.ear.start(self._while_busy, wake)
    def _while_busy(self, words):
        if not self.busy: threading.Thread(target=self._early, args=(words,), daemon=True).start(); return
        if is_stop(words): self.halt()
        elif self.asking: self.m.enviar(op="parar")  # a new phrase answers the question: «no» for now, and the phrase says what to do
    def _early(self, words):
        """Starts with what was heard so far. When it is clear, a shorter silence ends the order."""
        if self.routes.settled(words): self.ear.tell(seguro=words)
    def microphone(self, on):
        self.bar.mic = on; self.ear.set(on)
        if not self.busy: self.bar.rest()
    def halt(self): self.halted = True; self.ahead.cancel(); self.m.persona.set(); self.m.enviar(op="parar")
    def _ask(self, text):
        what = re.search(r"«(.*)»", text); self.asking = True; self.asked = what[1] if what else text; self.bar("ask", f"¿Toco «{self.asked[:40]}»? Di «sí»")

    # --- reading
    def _live(self, win): return Live(win, self.screen, self._foto, self._aside)
    def _aside(self):
        """While the person talks, the piece shows their words. Once it works, what is under it matters more."""
        if self.desktop.bar_in_pictures and self.busy: self.bar.aside()
        return self.busy or not self.desktop.bar_in_pictures
    def _listar(self, *a, **k):
        if self.arbol is None: raise Unreadable("No puedo leer esta ventana")
        for last in (False, False, True):
            self._follow()
            try: return super()._listar(*a, **k)
            except Moved:
                if last: raise Closed("La ventana activa cambió varias veces y me detuve")
    def _follow(self):
        """An action may open a dialog, which is another window. Only a new window or one of the same program is followed: never the one that was behind."""
        w, old = self.desktop.focused(), self.arbol.win
        if w and w.id == old.id:
            if self.screen.stale(w): self.screen.take()  # another window opened or closed beside it
            return
        W = self.desktop.windows(); alive = any(x.id == old.id for x in W)
        if not w or not (w.pid == old.pid or alive and w.id not in self.known):
            if not alive and any(x.id == self.arbol.parent for x in W): self.desktop.focus(self.arbol.parent)  # back to where the person was, not to whatever window is next
            raise Closed("Listo, la ventana se cerró" if not alive else "Cambió la ventana activa y me detuve")
        publishes = self.arbol.published(); w = self._enter(); self.known |= {x.id for x in W}; self.arbol = self._live(w); self.arbol.parent = old.id if alive else None
        if publishes: self._wait_buttons()
        self.last = (w.id, time.time())
    def _enter(self): w = self.screen.take(); self.m(op="ventana", id=w.id); return w  # the hands only act on this window
    def _wait_buttons(self):
        """A new dialog takes a moment to publish its buttons."""
        t = time.time(); n = 0
        while time.time() - t < 1.5:
            try:
                self.arbol.leer(); n, before = len(self.arbol.els), n
                if n and n == before and self.arbol.full: return
            except Unreadable: pass
            time.sleep(.1)
    def _foto(self):
        before = self.bar.box(self.screen); im = self.screen.picture()
        if self.desktop.bar_in_pictures:  # our own piece is not part of the window, and it may have grown meanwhile
            x, y, w, h = max(before, self.bar.box(self.screen), key=lambda b: b[2]); h = max(h, before[3]); k = im.width / self.screen.w; x -= self.screen.x; y -= self.screen.y
            if y + h > 0 and x + w > 0 and x < self.screen.w and y < self.screen.h: im.info[PIECE] = (x, y, w, h); ImageDraw.Draw(im).rectangle([int(v * k) for v in (x, y, x + w, y + h)], fill=0)
        return im
    def leer_antes(self): self._listar(); self._antes_de_hablar()  # the risk of each button arrives while the person talks
    def _think(self, words):
        """In the background: what the order needs if it ends with these words."""
        first = threading.Thread(target=self.steps.prepare, args=(words,), daemon=True); first.start(); self._precalcula(words)
        if self._names_element(): self.ear.tell(seguro=words)
        first.join()
    def _precalcula(self, f):
        if self.arbol is None: return
        try: super()._precalcula(f)
        except Exception as x: self.pre = None; print("precompute:", type(x).__name__, str(x)[:120], flush=True)
    def _elige(self, done):
        """Before saying that something is not here, reads what changed on screen without being published."""
        r = super()._elige(done)
        for hidden, read in ((lambda: self.arbol.unseen, lambda: self.arbol.read_unseen()), (lambda: self.arbol.covered, lambda: self.arbol.look_again())):
            if hidden() and (r[0] in ("no_existe", "ambiguo") or r[1] < .6): read(); self._listar(); r = super()._elige(done)
        return r

    # --- acting
    def _cambio(self, a, b, before=None):
        d = super()._cambio(a, b, before); nothing = d.startswith(("no cambió", "solo cambió"))
        return "cambió algo pequeño en la ventana: el clic funcionó" if nothing and before and self.arbol.answered(before, self.foto, *self.centro) else d
    def riesgoso(self, e): return e.rol == "fila" and len(e.nombre) < 60 and bool(J.CLARO.search(plano(e.nombre))) or super().riesgoso(e)
    def _clic(self, reg, R, t0, op, texto, x, y, delicado):
        e = self.now; key = (e.rol, e.nombre, e.fila); risky = delicado
        if risky:
            if key in self.fired: return "listo"  # one order never sends or pays twice
            q = self._quien(e)
            if self.judge.said(self.spoken or self.tarea, self.previa, q["boton"], q["de"], q["pantalla"]) >= SAID: delicado = False; reg["said"] = True
        if op["op"] == "clic" and e.rol == "ítem" and not self.arbol.popup and self.judge.opens(self.tarea, e.nombre, self.arbol.win.name) >= .5: op = {**op, "n": 2}
        f = super()._clic(reg, R, t0, op, texto, x, y, delicado)
        if self.asking: self.asking = False; self.bar("work", self.tarea)
        if risky and not f: self.fired.add(key)
        return f
    def _tocar(self, reg, R, t0, op, e, delicado):
        op = {**op, **self._way(self.now, e)}; self.now = e; self.arbol.touched = e.o; self.clears = None; writes = op["op"] == "texto"
        if writes: op = self._keep_text(op, e)
        f = super()._tocar(reg, R, t0, op, e, delicado)
        if f and NO_TEXT in f: return self._not_a_field(e)
        if not f and self.clears and self._still_there(op, e): f = super()._tocar(reg, R, t0, op, e, delicado); reg["again"] = True
        if not f and writes and SEARCH.search(plano(e.nombre)) and SEARCH.search(plano(self.tarea)): self.m(op="tecla", teclas=["enter"]); reg["enter"] = True
        return f
    def _way(self, last, e):
        """How the pointer goes there when a menu is open: it must not cross the entry next to it, which would open another menu."""
        if self.arbol.popup: return dict(salta=True)  # read from a picture: only the words have a place, not the menu
        return dict(menu=[e.caja[0], e.caja[0] + e.caja[2]]) if last and last.rol == e.rol == "menú" and e.caja else {}
    def _not_a_field(self, e):
        """The display of a calculator looks like a field. The planner gets another chance, now without it."""
        self.arbol.forget_field(e); self.notas.append(f"«{e.nombre}» no acepta texto: no es un campo, usa los botones"); return UNTOUCHABLE
    def _still_there(self, op, e):
        """The text may arrive before the selection: then the old text is still there, and writing again fixes it."""
        time.sleep(.15)
        try: return self.clears in e.o.text() and self.clears not in op["s"]
        except Gone: return False
    def _keep_text(self, op, e):
        """A document keeps what it has: the new text goes at the cursor or at the end, unless the person asked to replace it.
        Never a new line: in a chat that key sends the message."""
        op = {**op, "s": in_one_line(op["s"])}
        try: states, text, caret = e.o.states(), e.o.text(), e.o.caret()
        except Gone: return op
        old = text.strip(); added = addition(in_one_line(old), op["s"]) if "multi_line" in states else ""
        if "multi_line" not in states or not old or old == self.wrote: self.wrote = op["s"].strip(); return op
        if not added and self.judge.replaces(self.tarea) >= .7: self.wrote = op["s"].strip(); self.clears = old; return op
        at_cursor = not added and "focused" in states and 0 < caret <= len(text); last = text[caret - 1] if at_cursor else text[-1]
        return {**op, "limpiar": False, "aqui": at_cursor, "fin": not at_cursor, "s": ("" if last.isspace() else " ") + (added or op["s"])}

    def point(self, i):
        """Puts the mouse on an element, without a click."""
        e = self.els.get(i); return bool(e and e.caja) and self.m(op="mover", x=e.caja[0] + e.caja[2] / 2, y=e.caja[1] + e.caja[3] / 2)["ok"]

    # --- one order, from the key press to the result
    def _read(self):
        """Reads the focused window. `why` says why it could not."""
        old, self.arbol, self.pre, self.why, began = self.arbol, None, None, None, time.time()
        try:
            w = self._enter(); self.puntero = self.centro = (self.screen.w - 3, self.screen.h / 2); same = w.id == self.last[0] and time.time() - self.last[1] <= FORGET
            if not same: self.tarea = None  # «not that one» only makes sense right after, in the same window
            self.arbol = self._live(w)
            if same and old: self.arbol.keep(old)
            self.known = {x.id for x in self.desktop.windows()}; self.leer_antes(); self.last = (w.id, time.time())
        except Unreadable as x: self.arbol = None; self.why = str(x)
        except Exception as x: self.arbol = None; print("read:", type(x).__name__, str(x)[:200], flush=True); self.why = "No pude leer esta ventana"
        self.reading = round((time.time() - began) * 1000)
    def read_now(self): self.ahead.stop(); self._read()
    def _warm(self):
        """Providers drop idle connections. New ones are opened while the person talks."""
        if time.time() - self.warmed < WARM: return
        self.warmed = time.time(); self.judge.warm()
        for _ in range(self.pool.qsize()):
            c = nube.conexion("plan")
            try: c.connect(); self.pool.get_nowait(); self.pool.put(c)
            except (OSError, queue.Empty): return
    def _wait_window(self, old, web):
        """After opening something: waits until it has the focus and stops changing."""
        def see(): w = self.desktop.focused(); return w and (w.id, w.title)
        t = time.time(); a = see()
        while time.time() - t < 10 and not self.m.persona.is_set():
            time.sleep(.3); b = see()
            if b and b == a and (b != old if web else not old or b[0] != old[0]): time.sleep(.5); return True
            a = b
        return False
    def _names_element(self):
        """The route does not see the screen. If this window has a clear match, as in a page with a «YouTube» button, the button wins."""
        pre = self.pre
        if self.arbol is None or not pre or not pre[2]: return False
        el, sure = pre[2][:2]; return bool(el and el in self.els_ids() and sure >= .7)
    def _leaves(self, way):
        """Does the order go somewhere else than this window?"""
        route = way.to
        if route == "aqui" or way.sure < (.5 if route in ("bajar", "subir") else SURE): return False
        if self.routes.arrange.lacks(route, way.about): return False
        may_be_a_button = opens_something(route) and route[0] != "v" or route in self.routes.actions and route != "cerrar_aviso"
        if not may_be_a_button: return True
        self.ahead.ready(PATIENCE); return not self._names_element()
    def _allow(self, question):
        """A question that is not about a button. Without an answer it is a no."""
        self.asking = True; self.bar("ask", question + " Di que sí tocando dos veces la tecla de hablar", 0)
        try: return bool(self.m(op="permiso", seg=ASK_FOR).get("si"))
        finally: self.asking = False; self.m.persona.clear()

    def order(self, by_key):
        try: self._order(by_key)
        finally: self.ahead.cancel()
    def _order(self, by_key):
        self.halted = False; self.spoken = None; self.reading = self.shown = None; self.bar("listen"); self.judge.reset(); self.routes.reset(); threading.Thread(target=self._warm, daemon=True).start(); self.ahead.start()
        if by_key or not self.ear.live: self.ahead.go()
        m = self._listen(); f = m["texto"].strip(); released = m["fin_voz"]
        if not f: return self.bar("stop", "No te oí. Intenta otra vez") if by_key else self.bar.rest()
        self.busy = True; self.bar("work", f)
        if is_stop(f): return self.bar("stop", "Me detuve")
        self.ahead.go(f); way = self.routes.answer(f); self._clock(m); touched = lambda: self.halted or by_key and self.m.cuando * 1000 > released  # a key pressed after the order
        if touched(): return self.bar("stop", "Me detuve")
        said = self.steps.run(f, m, released, touched) if self.steps.wants(way) else self._one(way, f, m, released)
        if said and said[1] == IGNORED[1] and not by_key: said = None  # with the microphone open, most talk is not for the computer
        if not said: return self.bar.rest()
        self.ear.heard = time.time(); self.bar(*said)
    def _listen(self):
        """Shows the words as they are said, until the order ends. Everything else is worked out meanwhile."""
        began = None
        while True:
            m = self._oye(); e, words = m["e"], m.get("texto")
            if e == "empieza": began = m["t"]
            elif e == "error": print("hearing:", m["m"], flush=True)
            elif e == "final": return m
            elif words:
                self.bar("hear", words); self.shown = self.shown or began and round(time.time() * 1000 - began); self.ahead.go(words if e == "texto" else None)

    def _clock(self, m):
        """Where the time went: from the start of the voice to its first words on screen, and from the end of the voice to knowing where the order goes."""
        end = m["fin_voz"]; print(json.dumps(dict(ms=dict(voice_to_words=self.shown, reading=self.reading, voice_to_text=round(m["t"] - end), voice_to_route=round(time.time() * 1000 - end)))), flush=True)
    def _one(self, way, f, m, released):
        """An order that ends in one program. Returns what to tell the person."""
        if self._leaves(way):
            before = self.desktop.focused(); self.m.persona.clear()
            try: done = self.routes.go(way, f, self.m, self.arbol and self.screen, self._allow)
            except Unclear as x: return "stop", str(x), 5
            opens = opens_something(way.to)
            if not done and (way.to in self.routes.actions or self.routes.arrange.handles(way.to)): return "stop", "No pude hacerlo", 5
            if done and not (way.more >= .5 and opens): return "ok", done
            if done:
                self.bar("work", done + ". Sigo…")
                if not self._wait_window(before and (before.id, before.title), way.to == "web"): return "stop", "Me detuve" if self.m.persona.is_set() else done + ", pero no vi su ventana"
                f = f"{f} ({done[0].lower() + done[1:]}: eso ya está hecho, falta lo demás)"; self.routes.think(f); self.read_now(); m = {**m, "texto": f}; way = self.routes.answer(f)
                if self.routes.arrange.handles(way.to) and self._leaves(way): return self._one(way, f, m, released)  # «open it and make it full screen»
        self.ahead.ready()
        if self.halted: return "stop", "Me detuve"
        self.ahead.stop()
        if self.why: return "stop", self.why, 6
        return self._act(m, released)

    def _act(self, m, released):
        """Does what the phrase asks inside the window and tells how it went."""
        self.fired, self.asked = set(), None; t = time.time() * 1000
        try: r = self._obedece(m)
        except Closed as x: return "ok" if str(x).startswith("Listo") else "stop", str(x)
        if r["fin"] == "sin permiso" and self.asked: self.tarea += f" (el agente preguntó: ¿toco «{self.asked}»?)"  # so that «sí, dale» makes sense in the next order
        self.last = (self.last[0], time.time()); first = r["primer_ms"]
        ms = dict(release_to_text=round(m["t"] - released), release_to_click=first is not None and round(t + first - released), release_to_result=round(time.time() * 1000 - released))
        print(json.dumps(dict(end=r["fin"], ms=ms, steps=len(r["pasos"]), usd=round(r["usd"], 5), errors=[str(e)[:80] for e in r["errores"]]), ensure_ascii=False), flush=True)
        return report(r)
    def tick(self):
        """Once a second while nothing happens."""
        if self.arbol and not self.ahead.working and (time.time() - self.last[1] > FORGET or (w := self.desktop.focused()) is None or w.id != self.arbol.win.id): self.arbol = None
        if self.ear.open and time.time() - self.ear.heard > self.choices.mute: self.microphone(False); self.bar("stop", "Cerré el micrófono: hace rato que no me pides nada", 5)
