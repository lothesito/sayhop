"""The microphone and the transcription (hearing/ear.mjs), read in the background: it speaks at any time while it is open."""

import json
import queue
import subprocess
import threading
import time
from typing import NamedTuple

import providers
from platforms import here

from .settings import AGENT, HANDS


class Heard(NamedTuple):
    """A whole phrase, and when: in milliseconds."""

    text: str
    ended: float  # the voice
    ready: float  # the text
    why: str = ""  # what ended it: silencio, ruido or corte (hearing/ending.mjs)
    noise: int = 0  # of the room: the peak of a quiet moment


class Ear:
    def __init__(self, level, microphone, network=lambda there: None):
        """`level(volume)` moves the piece with the voice; `network(there)` says when the transcription cannot be reached, and when it is back."""
        settings = providers.hearing()
        self.level, self.network = level, network
        self.live = settings["api"] == "scribe"  # the words arrive while they are said, not only at each pause
        self.open = False
        self.heard = time.time()
        self._said = queue.Queue()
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

    def next(self):
        return self._said.get()

    def set(self, on):
        self.open = on
        self.heard = time.time()
        self.tell(abierto=on)

    def start(self, on_words, wake):
        """on_words(text) at each pause; wake(«open») when a new order starts, wake(«deaf») when the ear is gone."""
        threading.Thread(target=self._read, args=(on_words, wake), daemon=True).start()

    def _read(self, on_words, wake):
        for line in self.process.stdout:
            m = json.loads(line)
            event = m["e"]
            if event == "nivel":
                self.level(m["v"])
            elif event == "red":
                self.network(m["hay"])
            elif event == "error" and m["m"].startswith("no pude abrir"):
                print("hearing:", m["m"], flush=True)
            elif event not in ("listo", "abierto", "cerrado") and not m.get("cancelado"):  # a short tap of the key is not an order
                if m.get("texto") and event != "oye":
                    on_words(m["texto"])  # words that may still change are only to be shown
                self._said.put(m)
                if m.get("abierto"):
                    wake("open")
        wake("deaf")
        self._said.put(dict(e="final", texto="", t=0, fin_voz=0))

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass  # the service manager may stop them all at once
