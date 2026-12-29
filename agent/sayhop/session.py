"""One order at a time, from the first word to what the person is told.

It decides where each order goes: another place of the desktop (routes), several programs (steps) or the window in front (the engine)."""

import json
import threading
import time

import providers
from engine.ledger import Ledger
from engine.looks import Looks
from engine.order import ASK, DENIED
from engine.page import Piece
from engine.patience import unless
from engine.screen import Closed, Screen, Unreadable
from engine.words import is_stop
from engine.worker import Worker
from language import say
from platforms import here

from .ahead import Ahead
from .arrange import Unclear
from .ear import Ear, Heard
from .judge import Judge
from .meanwhile import Meanwhile
from .report import not_an_order, report, stopped
from .routes import Routes, opens_something
from .settings import ASK_FOR, PATIENCE, SURE
from .steps import Steps

WARM = 3  # seconds before opening new connections
TO_SCROLL = 0.5  # how sure it has to be: scrolling loses nothing


class Session:
    def __init__(self, hands, bar, choices):
        providers.check_keys(providers.ESSENTIAL)
        self.hands, self.bar, self.choices = hands, bar, choices
        self.desktop = here.desktop
        self.ledger = Ledger()
        self.judge = Judge(self.ledger)
        self.routes = Routes(self.judge, lambda: self.steps.before())
        self.screen = hands.screen = Screen()
        self.worker = Worker(
            self.screen, hands, Looks(self.ledger), Piece(bar.box, self._aside), self.judge, self._allow_button, self.ledger
        )
        self.steps = Steps(self)
        self.ahead = Ahead(self._read, self._think)
        self.busy = self.asking = False
        self.meanwhile = Meanwhile(self.judge.meanwhile, self.leave)
        self.ear = Ear(bar.level, choices.microphone, self.network)
        self.ended = self.warmed = 0
        self.spoken = ""  # the words of the person, when the phrase has something that is not theirs
        self.why = ""  # why the window in front cannot be used
        self.reading = self.shown = None  # milliseconds: to read the window, and until the first words were on screen
        self.advised = set()  # programs that the person was told to open again

    @property
    def page(self):
        return self.worker.page

    # --- the ear and the person
    def listen(self, wake):
        self.ear.start(self._at_pause, self.heard_all, wake)

    def _at_pause(self, words):
        """With what was said until now. The phrase may go on."""
        if not self.busy:
            threading.Thread(target=self._early, args=(words,), daemon=True).start()
        elif is_stop(words):
            self.halt()
        elif self.asking:
            self.meanwhile.end()  # a new phrase answers the question: «no» for now, and the phrase says what to do
            self.hands.send(op="parar")
        else:
            self.meanwhile.think(words)

    def heard_all(self, phrase, words, cut):
        """A whole phrase. `cut` by the talk key: then it is an order for sure."""
        if not cut and not self.asking:
            self.meanwhile.ended(phrase, words)

    def _early(self, words):
        """Starts with what was heard so far. When it is clear, a shorter silence ends the order."""
        if self.routes.settled(words):
            self.ear.settle(words)

    def microphone(self, on):
        self.bar.mic = on
        self.ear.set(on)
        if not self.busy:
            self.bar.rest()

    def network(self, there):
        self.bar.offline = not there
        print("network:", "back" if there else "lost", flush=True)
        if not self.busy:
            self.bar.rest()

    def halt(self):
        """The person wants everything to stop."""
        self.meanwhile.forget()
        self._stop()

    def leave(self, words):
        """Stops this order because there is another one."""
        self.left = True
        self.bar("work", words)
        self._stop()

    def think(self, work):
        """What a model answers. Raises Stopped when the person stops the order: nobody waits for that answer."""
        return unless(self.hands.halted.is_set, work)

    def _stop(self):
        self.hands.halted.set()
        self.ahead.cancel()
        self.hands.person.set()
        self.hands.send(op="parar")

    def _allow_button(self, name):
        """Before a button that sends, pays or deletes something that the person did not ask for."""
        yes = self._allow(say("Do I press «{}»? Say «yes»", name[:40]))
        self.bar("work", self.worker.last.phrase)
        return yes

    def _allow_window(self, question):
        return self._allow(say("{} To say yes, tap the talk key twice", question))

    def _allow(self, question):
        """Without an answer it is a no."""
        self.asking = True
        self.bar("ask", question)
        try:
            return self.hands.allowed(ASK_FOR)
        finally:
            self.asking = False

    # --- the window in front
    def _aside(self):
        """While the person talks, the piece shows their words. Once it works, what is under it matters more."""
        if self.desktop.bar_in_pictures and self.busy:
            self.bar.aside()
        return self.busy or not self.desktop.bar_in_pictures

    def _read(self):
        """Reads the focused window. `why` says why it could not."""
        self.why, began = "", time.time()
        try:
            self.worker.open()
        except Unreadable as x:
            self.why = str(x)
        except Exception as x:
            print("read:", type(x).__name__, str(x)[:200], flush=True)
            self.why = say("I could not read this window")
        self.reading = round((time.time() - began) * 1000)

    def read_now(self):
        self.ahead.stop()
        self._read()

    def _think(self, words):
        """In the background: what the order needs if it ends with these words."""
        way = self.routes.answer(words)
        if self.page.tree and (self.steps.wants(way) or way.to == "aqui" and not self.page.blind):
            self._see_all()
        first = threading.Thread(target=self.steps.prepare, args=(words,), daemon=True)
        first.start()
        if self.page.tree:
            try:
                self.worker.prepare(words, here=way.to == "aqui")
            except Exception as x:
                self.worker.chooser.forget()
                print("prepare:", type(x).__name__, str(x)[:120], flush=True)
            if self.worker.names_element():
                self.ear.settle(words)
        first.join()

    def _see_all(self):
        try:
            self.page.see_all()
        except Exception as x:
            print("see:", type(x).__name__, str(x)[:120], flush=True)

    def wait_window(self, before, way):
        """After opening something. A page may open in the browser window that was already there."""
        return self.wait_page(before) if way.to == "web" else self._wait_change(before, lambda old, now: now[0] != old[0])

    def wait_page(self, before):
        return self._wait_change(before, lambda old, now: now != old)

    def _wait_change(self, before, changed):
        """Waits until something else has the focus and stops changing."""

        def look():
            w = self.desktop.focused()
            return w and (w.id, w.title)

        old, began, last = before and (before.id, before.title), time.time(), look()
        while time.time() - began < 10 and not self.hands.person.is_set():
            time.sleep(0.3)
            now = look()
            if now and now == last and (not old or changed(old, now)):
                time.sleep(0.5)
                return True
            last = now
        return False

    def _warm(self):
        """Providers drop idle connections. New ones are opened while the person talks, two for each role: a phrase may be heard in two parts."""
        if time.time() - self.warmed < WARM:
            return
        self.warmed = time.time()
        for role in ("decide", "extract", "plan"):
            threading.Thread(target=providers.lines(role).open, args=(2,), daemon=True).start()

    # --- one order
    def order(self, phrase):
        """`phrase` is what the ear is hearing with the microphone open, or None when the talk key is down."""
        try:
            self._order(phrase)
        finally:
            self.meanwhile.end()
            self.ahead.cancel()

    def _order(self, phrase):
        by_key = not phrase
        self.hands.halted.clear()
        self.hands.again()
        self.left, self.spoken, self.reading, self.shown = False, "", None, None
        self.bar("listen")
        self.judge.reset()
        self.routes.reset()
        self._warm()
        self.ahead.start()
        if by_key or not self.ear.live:
            self.ahead.go()
        heard = self._listen(phrase or self.ear.held())
        if not heard.text:
            return (
                self.bar("stop", say("I did not hear you. Try again"))
                if (by_key or self.unheard) and not self.bar.offline
                else self.bar.rest()
            )
        self.busy = True
        self.meanwhile.begin(heard.text, phrase)
        self.bar("work", heard.text)
        if is_stop(heard.text):
            return self.bar(*stopped())
        self.ahead.go(heard.text)
        way = self.routes.answer(heard.text)
        self._clock(heard)

        def touched():
            return self.hands.halted.is_set() or by_key and self.hands.when * 1000 > heard.ended  # a key pressed after the order

        told = stopped() if touched() else self.steps.run(heard, touched) if self.steps.wants(way) else self.do(way, heard.text, heard)
        if self.left:  # the piece already shows the new one
            return self.steps.finished(heard.text, ("stop", say("I left it unfinished: you asked for something else")))
        if not told or told == not_an_order() and not by_key:  # with the microphone open, most talk is not for the computer
            return self.bar.rest()
        self.ear.heard = time.time()
        self.steps.finished(heard.text, told)
        self.bar(*self.advise(told))

    def advise(self, told):
        """A program that was open before Sayhop may publish nothing, and then everything in it is slower. It is said once, and never beside an answer."""
        page = self.page
        if (
            told[0] != "ok"
            or not page.tree
            or not page.blind
            or page.tree.win.app in self.advised
            or not here.opened_too_early(page.tree.win)
        ):
            return told
        self.advised.add(page.tree.win.app)
        state, text, *_ = told
        return state, say("{}. If you restart {}, I will be faster next time", text, self.routes.named(page.tree.win)), 10

    def _listen(self, phrase):
        """Shows the words as they are said, until the order ends. Everything else is worked out meanwhile."""
        began, self.unheard = None, False
        while True:
            m = phrase.next()
            event, words = m["e"], m.get("texto")
            if event == "empieza":
                began = m["t"]
            elif event == "error":
                self.unheard = True
                print("hearing:", m["m"], flush=True)
            elif event == "final":
                return Heard(words.strip(), m["fin_voz"], m["t"], m.get("por", ""), m.get("ruido", 0))
            elif words:
                self.bar("hear", words)
                self.shown = self.shown or began and round(time.time() * 1000 - began)
                self.routes.early(words)
                self.ahead.go(words if event == "texto" else None)

    def _clock(self, heard):
        """Where the time went: from the start of the voice to its first words on screen, and from the end of the voice to knowing where the order goes."""
        print(
            json.dumps(
                dict(
                    ms=dict(
                        voice_to_words=self.shown,
                        reading=self.reading,
                        voice_to_text=round(heard.ready - heard.ended),
                        voice_to_route=round(time.time() * 1000 - heard.ended),
                    ),
                    ended_by=heard.why,
                    noise=heard.noise,
                )
            ),
            flush=True,
        )

    def do(self, way, phrase, heard):
        """What ends in one program. Returns what to tell the person."""
        if self._leaves(way):
            before, opens = self.desktop.focused(), opens_something(way.to)
            self.hands.again()
            try:
                done = self.routes.go(way, phrase, self.hands, self.page.tree and self.screen, self._allow_window)
            except Unclear as x:
                return "stop", str(x), 5
            if done and not (opens and way.more >= 0.5):
                return "ok", done
            if done:
                return self._go_on(way, phrase, heard, before, done)
            if not opens and (way.to in self.routes.actions or self.routes.arrange.handles(way.to)):
                return "stop", say("I could not do it"), 5
        self.ahead.ready()
        if self.hands.halted.is_set():
            return stopped()
        self.ahead.stop()
        if self.why:
            return "stop", self.why, 6
        return self._act(phrase, heard)

    def _go_on(self, way, phrase, heard, before, done):
        """The program is open, and there is something to do in it."""
        self.bar("work", f"{done}. {say('I am going on…')}")
        if not self.wait_window(before, way):
            return stopped() if self.hands.person.is_set() else ("stop", say("{}, but I did not see its window", done))
        self.spoken = self.spoken or phrase  # the note below is not theirs: with it, sending looked like something nobody asked for
        phrase = f"{phrase} ({done[0].lower() + done[1:]}: eso ya está hecho, falta lo demás)"
        self.routes.think(phrase)
        self.read_now()
        way = self.routes.answer(phrase)
        if not opens_something(way.to) and self._leaves(way):  # «open it and make it full screen», «open it and play something»
            return self.do(way, phrase, heard)
        if self.hands.halted.is_set():
            return stopped()
        return ("stop", self.why, 6) if self.why else self._act(phrase, heard)

    def _leaves(self, way):
        """Does the order go somewhere else than this window?"""
        route = way.to
        if route == "aqui" or way.sure < self._enough(route) or self.routes.arrange.lacks(route, way.about):
            return False
        may_be_a_button = opens_something(route) and route[0] != "v" or route in self.routes.actions and route != "cerrar_aviso"
        if not may_be_a_button:
            return True
        # the route does not see the screen: in a page with a «YouTube» button, the button wins
        self.ahead.ready(PATIENCE)
        return not (self.page.tree and self.worker.names_element())

    def _enough(self, route):
        """How sure Jev has to be to leave this window."""
        if opens_something(route) and not self.desktop.focused():
            return 0  # there is nowhere to stay, and opening something loses nothing
        return TO_SCROLL if route in ("bajar", "subir") else SURE

    def _act(self, phrase, heard):
        """Does what the phrase asks inside the window and tells how it went."""
        try:
            order = self.worker.do(phrase, self.spoken)
        except Closed as x:
            return "ok" if x.fine else "stop", str(x)
        if order.end == DENIED:
            order.phrase += f" (el agente preguntó: ¿toco «{order.asked}»?)"  # so that «sí, dale» makes sense in the next order
        elif order.end.startswith(ASK):
            order.phrase += f" (el agente preguntó: {order.end.removeprefix(ASK)})"
        since = lambda t: round(t * 1000 - heard.ended)
        ms = dict(
            release_to_text=round(heard.ready - heard.ended),
            release_to_click=since(order.first_click) if order.first_click else None,
            release_to_result=since(time.time()),
        )
        print(
            json.dumps(
                dict(end=order.end, ms=ms, steps=len(order.steps), usd=round(order.usd, 5), errors=[str(e)[:80] for e in order.errors]),
                ensure_ascii=False,
            ),
            flush=True,
        )
        return report(order)

    def point(self, id):
        """Puts the mouse on an element, without a click."""
        e = self.page.els.get(id)
        return bool(e and e.box) and self.worker.touch.point(e)

    def tick(self):
        """Once a second while nothing happens."""
        if not self.ahead.working and self.page.left():
            self.page.close()
        if self.ear.open and time.time() - self.ear.heard > self.choices.mute:
            self.microphone(False)
            self.bar("stop", say("I closed the microphone: you have not asked for anything in a while"), 5)
