"""What the person can choose, in the panel of the pointer or in the window. Both show the same, because both only repeat what is decided here."""

import os
import signal
import threading

import language
from language import say
from platforms import here

from . import shortcut
from .choices import LOOKS, SHAPES
from .ui import Ui

NAMES = dict(talk=lambda: say("Talk"), stop=lambda: say("Stop everything"))


class Panel:
    def __init__(self, choices, hands, session, bar, press):
        self.choices, self.hands, self.session, self.bar, self.press = choices, hands, session, bar, press
        self.lock = threading.Lock()
        self.catching = self.note = ""
        self.microphones = [("", "")]
        self.does = dict(
            look=self.look,
            shape=self.shape,
            catch=self.catch,
            mic=self.microphone,
            mute=self.mute,
            language=self.speak,
            open=lambda _: self.open(),
            quit=lambda _: os.kill(os.getpid(), signal.SIGTERM),
        )

    def __call__(self, line):
        """One line from a screen."""
        what, _, value = line.partition(" ")
        if what in self.does:
            self.does[what](value)
        else:
            self.press(what)

    # --- what it shows
    def facts(self):
        mine = self.choices
        ids = [i for i, _ in self.microphones]
        return dict(
            look=mine.look,
            shape=mine.shape,
            talk=shortcut.name(mine.talk),
            stop=shortcut.name(mine.stop),
            catching=self.catching,
            note=self.note,
            mics=[n or say("System default") for _, n in self.microphones],
            mic=ids.index(mine.microphone) if mine.microphone in ids else 0,
            mute=round(mine.mute),
            language=language.code(),
            chosen=mine.language,
        )

    def show(self):
        self.bar.tell(facts=self.facts())

    # --- what it does
    def look(self, word):
        if word in LOOKS:
            self.choices.keep(look=word)
            self.show()

    def shape(self, word):
        """How the window shows all this."""
        if word in SHAPES:
            self.choices.keep(shape=word)
            self.show()

    def mute(self, seconds):
        self.choices.keep(mute=int(seconds))
        self.show()

    def microphone(self, i):
        id = self.microphones[int(i)][0]
        self.choices.keep(microphone=id)
        self.session.ear.use(id)
        self.listen_again()
        self.show()

    def speak(self, code):
        """Two letters, or «system»."""
        self.choices.keep(language="" if code == "system" else code)
        self.session.ear.speak()
        self.listen_again()
        self.show()

    def listen_again(self):
        """What changes in the ear changes the next time that it opens."""
        if self.session.ear.open:
            self.session.microphone(False)
            self.session.microphone(True)

    def catch(self, which):
        """`which`: the shortcut that waits for its keys, or «none»."""
        self.catching = which if which in NAMES else ""
        self.note = ""
        self.hands.send(op="capturar", si=bool(self.catching))
        self.show()

    def caught(self, codes):
        which = self.catching
        codes = shortcut.clean(codes)
        if not which:
            return
        other = "stop" if which == "talk" else "talk"
        if set(codes) & set(here.mouse_buttons) or which == "talk" and codes == here.stop_key:
            return self.catch("none")
        if why := shortcut.problem(codes):
            self.note = why
        elif codes == getattr(self.choices, other):
            self.note = say("That shortcut is already the one of «{}»", NAMES[other]())
        else:
            self.choices.keep(**{which: codes})
            self.catching = self.note = ""
            self.apply()
            return self.show()
        self.hands.send(op="capturar", si=True)
        self.show()

    def apply(self):
        self.hands.send(op="atajos", hablar=self.choices.talk, alto=self.choices.stop)

    # --- the window
    def open(self):
        with self.lock:
            if self.bar.window:
                return self.raise_()
            self.microphones = [("", ""), *here.microphones()]
            window = self.bar.window = Ui("window")
        window.listen(self, lambda: self._closed(window))
        self.show()
        self.bar.again()

    def raise_(self):
        if (d := here.desktop) and (w := next((w for w in d.windows() if w.pid == self.bar.window.p.pid), None)):
            d.focus(w.id)

    def _closed(self, window):
        window.p.wait()
        if self.bar.window is window:
            self.bar.window = None
        if self.catching:
            self.catch("none")
