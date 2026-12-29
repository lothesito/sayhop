"""The program that moves the mouse and writes (hands/). It takes one order per line and answers each one."""

import json
import queue
import subprocess
import threading
import time


class Hands:
    """`on_talk` hears each press of the talk key. `person` is set when the person takes over, and `when` says at what time.
    `halted` is that they want the whole order to stop, and not only the step that they interrupted."""

    def __init__(self, path, blind=False, talk=(), on_talk=None):
        self.on_talk = on_talk
        self.on_stop = self.on_keys = None
        self.person, self.halted = threading.Event(), threading.Event()
        self.when = 0
        self._answers = queue.Queue()
        options = (["-ciego"] if blind else []) + (["-hablar", "+".join(map(str, talk))] if talk else [])
        self.process = subprocess.Popen([path, *options], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        threading.Thread(target=self._listen, daemon=True).start()
        self._answers.get(timeout=5)  # it says when it is ready

    def _listen(self):
        for line in self.process.stdout:
            m = json.loads(line)
            event = m.get("ev")
            if event == "hablar":
                if m["si"]:
                    self._took_over()
                self.on_talk(m)
            elif event == "captura":
                if self.on_keys:
                    self.on_keys(m["codigos"])
            elif event == "persona":
                if not m.get("permiso"):
                    self._took_over()
                if m.get("alto") and self.on_stop:
                    self.on_stop()
            else:
                self._answers.put(m)

    def _took_over(self):
        self.when = time.time()
        self.person.set()

    def send(self, /, **m):
        """Without waiting for an answer."""
        self.process.stdin.write(json.dumps(m) + "\n")

    def __call__(self, /, **m):
        self.send(**m)
        return self._answers.get(timeout=40)

    def allowed(self, seconds):
        """Waits for the answer to a question: two taps of the talk key are a yes, and any other key is a no."""
        yes = bool(self(op="permiso", seg=seconds).get("si"))
        if yes:
            self.again()
        return yes

    def again(self):
        """Another step: what the person touched before it does not matter now."""
        self.person.clear()
        if self.halted.is_set():
            self.person.set()

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass  # the service manager may stop them all at once
