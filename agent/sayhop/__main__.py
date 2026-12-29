"""Click the pointer under the top bar, or tap the talk key, and talk. The microphone stays open until you do it again.
Or hold the talk key for a single order. Any key stops what it is doing.

It asks only before sending, paying or deleting something you did not say. Answer «sí» or tap the talk key twice.
Nothing is heard, read or sent while the microphone is closed."""

import fcntl
import json
import os
import queue
import signal
import sys
import tempfile
import threading
import time

from engine.screen import Unreadable
from language import say
from platforms import here

from .bar import Bar
from .choices import Choices
from .hands import Hands
from .keys import Keys
from .panel import Panel
from .session import Session
from .settings import HANDS, TEST


def only_one():
    """Keeps a second Sayhop from starting: it asks the first one to show its window, and ends. The lock lasts while the returned file is open."""
    signal.signal(signal.SIGUSR1, signal.SIG_IGN)
    lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), "sayhop.lock"), "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.seek(0)
        first = lock.read().strip()
        if first.isdigit():
            os.kill(int(first), signal.SIGUSR1)
        sys.exit(0 if first else say("Sayhop is already open."))
    lock.truncate(0)
    lock.write(str(os.getpid()))
    lock.flush()
    return lock


def stop_cleanly(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    raise SystemExit  # a second signal must not cut the cleanup


def simulated_keys(hands):
    [hands.send(**json.loads(line)) for line in sys.stdin]


def wait_permissions(bar):
    """The first time, macOS asks the person. Nothing works before that, so the piece says what is missing until it is given."""
    told, missing = None, here.missing_permissions(HANDS, ask=True)
    while missing:
        if missing != told:
            bar("ask", say("Allow {} in the settings of the system", missing[0]), 0)
            told = missing
        time.sleep(2)
        missing = here.missing_permissions(HANDS)


def serve(session, keys, hands):
    """Takes orders until somebody turns it off."""
    while True:
        try:
            what = keys.orders.get(timeout=1)
        except queue.Empty:
            if hands.process.poll() is not None:
                sys.exit(say("The control of the mouse and the keyboard closed."))
            session.tick()
            continue
        if what == "deaf":
            sys.exit(say("The ear closed."))
        phrase = None if what == "key" else what
        if phrase and not phrase.wanted():
            continue
        try:
            session.order(phrase)
        except Unreadable as x:
            session.bar("stop", str(x), 6)
        except Exception as x:
            print("order:", type(x).__name__, str(x)[:200], flush=True)
            session.bar("stop", say("Something failed. Try again"), 5)
        finally:
            session.busy = session.asking = False
            session.ended = time.time()


def main():
    lock = only_one()
    before = here.accessibility()
    here.accessibility(True)
    choices = Choices.load()
    bar = Bar()
    keys = Keys()
    hands = session = None
    signal.signal(signal.SIGTERM, stop_cleanly)
    try:
        wait_permissions(bar)
        hands = Hands(bar, keys, choices.talk)
        session = Session(hands, bar, choices)
        session.listen(keys.orders.put)
        keys.agent = session
        hands.on_stop = lambda: keys.press("stop")
        panel = Panel(choices, hands, session, bar, keys.press)
        hands.on_keys = panel.caught
        panel.apply()
        panel.show()
        bar.listen(panel)
        signal.signal(signal.SIGUSR1, lambda *_: threading.Thread(target=panel.open, daemon=True).start())
        bar("ok", say("Sayhop is ready · click the arrow and talk"), 6)
        threading.Thread(target=bar.watch, args=(here.desktop,), daemon=True).start()
        if not TEST:
            panel.open()
        if TEST:
            threading.Thread(target=simulated_keys, args=(hands,), daemon=True).start()
        serve(session, keys, hands)
    except KeyboardInterrupt:
        pass
    finally:
        here.accessibility(before)
        if session:
            session.ear.close()
        if hands:
            hands.close()
        if bar.window:
            bar.window.close()
        bar.close()
        lock.close()


if __name__ == "__main__":
    main()
