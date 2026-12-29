"""Sayhop itself, started by a test that talks to it and reads what it says. It works on any system."""

import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from platforms import here

AGENT = Path(__file__).parents[2]
NOISE = ("WARN", "vkAcq")
TOO_LONG = "[timeout]"


class Agent:
    """The real program, with a microphone that only hears this test and a talk key that nobody presses."""

    def __init__(self, desk, sink):
        self.lines = queue.Queue()
        own = dict(
            SAYHOP_TEST="1",
            SAYHOP_CHOICES=str(desk.mine / "sayhop" / "choices.json"),
            SAYHOP_MIC=sink + ".monitor",
            XDG_CONFIG_HOME=desk.config,
            XDG_DATA_HOME=desk.data,  # not the shortcuts that the person made: only the programs of the system
            PATH=f"{desk.root}/bin:" + os.environ["PATH"],
        )
        command = [sys.executable, "-u", *(os.environ.get("APP") or "-m sayhop").split()]
        pipes = dict(stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.process = subprocess.Popen(command, cwd=AGENT, env=desk.system | own, text=True, bufsize=1, **pipes)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.process.stdout:
            self.lines.put(line.strip())
        self.lines.put(None)

    def key(self, how, *codes):
        self.process.stdin.write(json.dumps(dict(op="simular", s=how, codigos=codes)) + "\n")

    def tap(self, times=1, *codes):
        """The talk key, or the one with those codes."""
        for how in ("abajo", "arriba") * times:
            self.key(how, *codes)
            time.sleep(0.08)

    def until(self, *starts, seconds=60):
        """The first line that starts like one of those."""
        end = time.time() + seconds
        while time.time() < end:
            try:
                line = self.lines.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                raise SystemExit("the agent closed")
            if line and not any(noise in line for noise in NOISE):
                print("   ", line[:330], flush=True)
            if line.startswith(starts):
                return line
        return TOO_LONG

    def answer(self, yes):
        """A question that the test did not expect gets a no: left open, its end would pass for the one of the next order."""
        time.sleep(0.5)
        self.tap(2) if yes else self.tap(1, *here.stop_key)
        self.until("[ok]", "[stop]", seconds=60 if yes else 8)

    def quiet(self, seconds=3):
        """What is still to come is not the answer to the next order."""
        time.sleep(seconds)
        while not self.lines.empty():
            self.lines.get()

    def close(self):
        self.process.send_signal(signal.SIGTERM)
        self.process.wait(8)
