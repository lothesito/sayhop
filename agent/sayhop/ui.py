"""A screen of ../ui in a process of its own: the piece or the window. It gets one JSON line per change and answers one line per click."""

import json
import os
import subprocess
import threading

from .settings import FONTS, PIECE


class Ui:
    def __init__(self, what):
        # a read end that never waits: if the screen waits for the next message, it stops drawing
        there, here_ = os.pipe()
        os.set_blocking(there, False)
        self.p = subprocess.Popen([PIECE, FONTS, what], stdin=there, stdout=subprocess.PIPE, text=True, bufsize=1)
        os.close(there)
        self.out = os.fdopen(here_, "w", buffering=1, encoding="utf-8")
        self.lock = threading.Lock()

    def send(self, **line):
        try:
            with self.lock:
                self.out.write(json.dumps(line) + "\n")
        except (OSError, ValueError):
            pass  # the person closed it

    def listen(self, each, end=lambda: None):
        def read():
            for line in self.p.stdout:
                each(line.strip())
            end()

        threading.Thread(target=read, daemon=True).start()

    def close(self):
        try:
            self.out.close()
        except OSError:
            pass
