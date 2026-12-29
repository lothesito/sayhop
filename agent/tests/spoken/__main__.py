"""Spoken orders on native programs, on your real desktop: a simulated key and a virtual microphone. The effect is checked from outside the agent.

    python3 -m tests.spoken                               every case, in English
    python3 -m tests.spoken --language es kcalc kwrite    some of them, in Spanish
    python3 -m tests.spoken --open talk change            with the microphone open for all, instead of holding the key for each one

It needs niri, the programs of cases.py and the key. The programs and the agent start in the language of the test, as if it were the one of the system.
The voices are in ../sounds. After a new phrase: python3 -m tests.voices"""

import argparse
import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time

from engine.hands import Hands
from platforms import here
from platforms.linux.niri import action
from platforms.linux.niri import query as niri
from platforms.linux.system import volume

from tests import voices

from .cases import cases
from .desk import AGENT, Desk, texts
from .phrases import LOCALES, translator

PICTURES = os.environ.get("PICS")  # a folder for a picture after each order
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


class Test:
    def __init__(self, language, microphone_open):
        self.language, self.open = language, microphone_open
        self.desk = Desk(language, translator(language))
        self.cases = cases(self.desk, language)
        self.sink = f"sayhop_test_{os.getpid()}"
        self.programs = []

    def run(self, names):
        """How many orders went wrong."""
        before = (niri("focused-window") or {}).get("id")
        load = ["pactl", "load-module", "module-null-sink", "sink_name=" + self.sink]
        module = subprocess.run(load, capture_output=True, text=True).stdout.strip()
        self.agent = None
        try:
            self.agent = Agent(self.desk, self.sink)
            self.agent.until("[ok] Sayhop")
            if self.open:
                self.agent.tap()
                time.sleep(0.5)
            return sum(self._case(name) for name in names)
        finally:
            if self.agent:
                self.agent.close()
            self._clean(module)
            if before:
                action("focus-window", "--id", str(before))

    def _case(self, name):
        command, env, orders = self.cases[name]
        self.desk.log.unlink(missing_ok=True)  # each case counts its own pages
        window = self._open(command, env)
        print("==", name, window["app_id"], window["layout"]["window_size"])
        if command[0] == "dolphin":
            self._hide_disks(window)
        bad = sum(self._order(name, i, window, *order) for i, order in enumerate(orders))
        time.sleep(1.8)
        action("close-window", "--id", str(window["id"]))
        time.sleep(0.3)
        program = self.programs.pop()
        os.killpg(program.pid, signal.SIGKILL)
        program.wait(5)  # it may be asking to save the test file
        self._close_windows()  # a program that allows one copy would not open a window for the next case
        time.sleep(0.8)
        return bad

    def _open(self, command, env):
        old = {w["id"] for w in niri("windows")}
        silent = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.programs.append(subprocess.Popen(command, env=self.desk.programs | env, start_new_session=True, **silent))
        end = time.time() + 20
        while not (window := next((x for x in niri("windows") if x["id"] not in old), None)):
            if time.time() > end:
                raise SystemExit(f"{command[0]} did not open a window")
            time.sleep(0.1)
        time.sleep(1.2)
        action("focus-window", "--id", str(window["id"]))
        time.sleep(0.3)
        return window

    def _hide_disks(self, window):
        """The side panel of the file manager names the disks of the person."""
        hands = Hands(str(AGENT / "sayhop-hands"))
        hands(op="ventana", id=window["id"])
        hands(op="tecla", teclas=["f9"])
        time.sleep(0.5)
        hands.close()

    def _say(self, order):
        """Answers when its first words ended."""
        began = time.time()
        play = ["pacat", "--device=" + self.sink, "--raw", "--format=s16le", "--rate=24000", "--channels=1", "--latency-msec=20"]
        subprocess.run(play, input=voices.said(order, self.language))
        before, gap, last = order.rpartition(" || ")
        return began + len(voices.said(before + gap + last.split(" | ")[0], self.language)) / 48000

    def _order(self, name, i, window, order, check, *yes):
        """1 if it went wrong."""
        if " || " in order and not self.open:
            raise SystemExit("it needs the microphone open: --open")
        if niri("focused-window")["id"] in self.desk.start:
            raise SystemExit("another window has the focus")
        if not self.open:
            self.agent.key("abajo")
        time.sleep(0.1)
        ended = self._say(order)
        if not self.open:
            self.agent.key("arriba")
        self.desk.answer = ""
        line = self.agent.until("[ok]", "[stop]", "[ask]", "[answer]")
        self.desk.answer = line.removeprefix("[answer]") if line.startswith("[answer]") else ""
        print(f"     {time.time() - ended:.2f} s from the end of the first words to the result")
        if line.startswith("[ask]"):
            self.agent.answer(yes)
        if line == TOO_LONG:
            self.agent.tap(2, *here.stop_key)
            self.agent.quiet(4)
        time.sleep(0.4)
        if PICTURES:
            subprocess.run(["grim", "-s", "0.6", f"{PICTURES}/{name}-{i}.png"])
        good = line != TOO_LONG and self._good(check, window)
        if self.open and " | " in order:
            self.agent.quiet()  # an order may end before the person does, and then the rest is another one
        if good is False:
            shown = [text.strip()[:120] for text in texts(window).split(" | ") if len(text.strip()) > 14][:6]
            print("     windows:", [(x["app_id"], x["title"]) for x in self.desk.new()], shown)
        print("LOOK" if good is None else "GOOD" if good else "BAD ", name, "|", order, flush=True)
        return good is False

    def _good(self, check, window):
        if not check:
            return None
        end = time.time() + 2
        while not (good := bool(check(window))) and time.time() < end:
            time.sleep(0.2)  # a window takes a moment to close
        return good

    def _close_windows(self):
        """Also the ones that ask whether to save. The programs that were there before the test are not touched."""
        for x in self.desk.new():
            action("close-window", "--id", str(x["id"]))
        time.sleep(0.5)
        for x in self.desk.new():
            if x["pid"] and x["pid"] not in self.desk.before:
                os.kill(x["pid"], signal.SIGKILL)

    def _clean(self, module):
        self._close_windows()
        for program in self.programs:
            try:
                os.killpg(program.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for _ in range(20):  # little by little: some desktop panels undo a sudden rise to protect your ears
            if volume() > self.desk.volume - 0.005:
                break
            subprocess.run(["wpctl", "set-volume", "-l", str(self.desk.volume), "@DEFAULT_AUDIO_SINK@", "5%+"])
            time.sleep(0.4)
        subprocess.run(["pactl", "unload-module", module])
        self.desk.close()


def cut(*_):
    """Whoever stops the test still wants their desktop back."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    sys.exit("cut short")


def main():
    parser = argparse.ArgumentParser(prog="tests.spoken", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cases", nargs="*", metavar="case")
    parser.add_argument("--language", choices=LOCALES, default="en")
    parser.add_argument("--open", action="store_true")
    options = parser.parse_args()
    signal.signal(signal.SIGTERM, cut)
    test = Test(options.language, options.open)
    sys.exit(test.run(options.cases or list(test.cases)))


if __name__ == "__main__":
    main()
