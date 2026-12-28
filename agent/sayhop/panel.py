"""What the person can choose, in the panel of the pointer or in the window. Both show the same, because both only repeat what is decided here."""
import os
import signal
import threading

from platforms import here

from .choices import LOOKS
from .settings import HANDS
from .ui import Ui

NAMES = dict(talk="Hablar", stop="Parar todo")


class Panel:
    def __init__(self, choices, hands, session, bar, press):
        self.choices, self.hands, self.session, self.bar, self.press = choices, hands, session, bar, press
        self.lock = threading.Lock(); self.catching = self.note = ""; self.microphones = [("", "")]
        self.does = dict(look=self.look, catch=self.catch, mic=self.microphone, mute=self.mute, open=lambda _: self.open(), quit=lambda _: os.kill(os.getpid(), signal.SIGTERM))
    def __call__(self, line):
        """One line from a screen."""
        what, _, value = line.partition(" ")
        if what in self.does: self.does[what](value)
        else: self.press(what)

    # --- what it shows
    def facts(self):
        mine = self.choices; name = lambda code: here.shortcut_keys.get(code, f"Tecla {code}"); ids = [i for i, _ in self.microphones]
        return dict(look=mine.look, talk=name(mine.talk), stop=name(mine.stop), catching=self.catching, note=self.note,
                    mics=[n or "El del sistema" for _, n in self.microphones], mic=ids.index(mine.microphone) if mine.microphone in ids else 0, mute=round(mine.mute))
    def show(self): self.bar.tell(facts=self.facts())

    # --- what it does
    def look(self, word):
        if word in LOOKS: self.choices.keep(look=word); self.show()
    def mute(self, seconds): self.choices.keep(mute=int(seconds)); self.show()
    def microphone(self, i):
        id = self.microphones[int(i)][0]; self.choices.keep(microphone=id); self.session.ear.tell(graba=here.recorder(HANDS, id))
        if self.session.ear.open: self.session.microphone(False); self.session.microphone(True)
        self.show()

    def catch(self, which):
        """`which`: the shortcut that waits for a key, or «none»."""
        self.catching = which if which in NAMES else ""; self.note = ""; self.hands.enviar(op="capturar", si=bool(self.catching)); self.show()
    def caught(self, code):
        which = self.catching
        if not which: return
        other = "stop" if which == "talk" else "talk"
        if code in here.mouse_buttons or which == "talk" and code == here.stop_key: return self.catch("none")
        if code not in here.shortcut_keys: self.note = "Esa tecla escribe. Prueba con F8 o Ctrl derecho" if here.name == "linux" else "Esa tecla escribe. Prueba con F8 o Comando derecho"
        elif code == getattr(self.choices, other): self.note = f"Esa tecla ya es la de «{NAMES[other]}»"
        else:
            self.choices.keep(**{which: code}); self.catching = self.note = ""; self.apply(); return self.show()
        self.hands.enviar(op="capturar", si=True); self.show()
    def apply(self): self.hands.enviar(op="atajos", hablar=self.choices.talk, alto=self.choices.stop)

    # --- the window
    def open(self):
        with self.lock:
            if self.bar.window: return self.raise_()
            self.microphones = [("", ""), *here.microphones()]; window = self.bar.window = Ui("window")
        window.listen(self, lambda: self._closed(window)); self.show(); self.bar.again()
    def raise_(self):
        if (d := here.desktop) and (w := next((w for w in d.windows() if w.pid == self.bar.window.p.pid), None)): d.focus(w.id)
    def _closed(self, window):
        window.p.wait()
        if self.bar.window is window: self.bar.window = None
        if self.catching: self.catch("none")
