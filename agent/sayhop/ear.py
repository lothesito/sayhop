"""The microphone and the transcription (hearing/ear.mjs), read in the background: it speaks at any time while it is open."""

import json
import queue
import subprocess
import threading
import time
from typing import NamedTuple

import language
import providers
from platforms import here

from .settings import AGENT, HANDS

JUDGING = 3  # seconds


class Heard(NamedTuple):
    """A whole phrase, and when: in milliseconds."""

    text: str
    ended: float  # the voice
    ready: float  # the text
    why: str = ""  # what ended it: silencio, ruido or corte (hearing/ending.mjs)
    noise: int = 0  # of the room: the peak of a quiet moment


class Phrase:
    """What the ear tells about one phrase, from its first sound to its last word."""

    def __init__(self):
        self._said = queue.Queue()
        self.put, self.next = self._said.put, self._said.get
        self.dropped = False
        self._judging = None

    def judge(self, work):
        """`work()` may drop it. It runs in the background."""
        self._judging = threading.Thread(target=work, daemon=True)
        self._judging.start()

    def drop(self):
        self.dropped = True

    def wanted(self):
        """Is it an order? Waits until that is known, but not for ever: in doubt, it is."""
        if self._judging:
            self._judging.join(JUDGING)
        return not self.dropped


class Ear:
    def __init__(self, level, microphone, network=lambda there: None):
        """`level(volume)` moves the piece with the voice; `network(there)` says when the transcription cannot be reached, and when it is back."""
        settings = providers.hearing(language.code())
        self.level, self.network = level, network
        self.live = settings["api"] == "scribe"  # the words arrive while they are said, not only at each pause
        self.open = False
        self.heard = time.time()
        self._held = queue.Queue()  # the phrases said with the talk key down
        self._turn = threading.Lock()
        self.process = subprocess.Popen(
            ["node", str(AGENT / "hearing" / "ear.mjs")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self.tell(conf={**settings, "graba": here.recorder(HANDS, microphone)})
        self._wait()

    def _wait(self):
        """Until it is connected to the transcription: what is said before that would be lost."""
        for line in self.process.stdout:
            if (m := json.loads(line))["e"] == "listo":
                return
            if m["e"] == "red":
                self.network(m["hay"])
        raise ConnectionError("the ear did not start")

    def tell(self, **m):
        with self._turn:
            self.process.stdin.write(json.dumps(m) + "\n")
            self.process.stdin.flush()

    def settle(self, words):
        """It is already clear what to do with these words: a shorter silence ends the order."""
        self.tell(seguro=words)

    def use(self, microphone):
        self.tell(graba=here.recorder(HANDS, microphone))

    def speak(self):
        """The person chose another language."""
        self.tell(idioma=providers.hearing(language.code())["idioma"])

    def held(self):
        """The phrase that is being said with the talk key down."""
        while (phrase := self._held.get()).dropped:
            pass
        return phrase

    def set(self, on):
        self.open = on
        self.heard = time.time()
        self.tell(abierto=on)

    def start(self, on_words, on_end, wake):
        """on_words(text) at each pause; on_end(phrase, text, cut) when it ends, `cut` by the talk key; wake(phrase) when one starts, wake(«deaf») when the ear is gone."""
        threading.Thread(target=self._read, args=(on_words, on_end, wake), daemon=True).start()

    def _read(self, on_words, on_end, wake):
        phrase = None
        for line in self.process.stdout:
            m = json.loads(line)
            event = m["e"]
            if event == "nivel":
                self.level(m["v"])
            elif event == "red":
                self.network(m["hay"])
            elif event == "error" and m["m"].startswith("the microphone"):
                print("hearing:", m["m"], flush=True)
            elif event == "empieza":
                phrase = Phrase()
                phrase.put(m)
                wake(phrase) if m.get("abierto") else self._held.put(phrase)
            elif m.get("cancelado"):
                phrase.drop()  # a short tap of the key is not an order
            elif phrase and event not in ("listo", "abierto", "cerrado"):
                if m.get("texto") and event == "texto":
                    on_words(m["texto"])  # words that may still change are only to be shown
                if m.get("texto") and event == "final":
                    on_end(phrase, m["texto"], m.get("por") == "corte")
                phrase.put(m)
        wake("deaf")
        nothing = dict(e="final", texto="", t=0, fin_voz=0)
        phrase = phrase or Phrase()
        phrase.put(nothing)
        self._held.put(phrase := Phrase())
        phrase.put(nothing)

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass  # the service manager may stop them all at once
