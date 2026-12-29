"""Does the whole program start and stop cleanly? Without keys: its providers are an address where nobody answers.   python3 -m tests.system.start"""

import json
import os
import queue
import signal
import subprocess
import sys
import tempfile
import threading
import time

NOBODY = {"default": {"url": "http://127.0.0.1:9/v1", "model": "none"}, "hear": {"model": "none"}}
READY = "[ok] Sayhop"


def main():
    with tempfile.NamedTemporaryFile("w", suffix=".json") as providers:
        json.dump(NOBODY, providers)
        providers.flush()
        lines = queue.Queue()
        p = subprocess.Popen(
            [sys.executable, "-u", "-m", "sayhop"],
            env={**os.environ, "SAYHOP_PROVIDERS": providers.name},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        threading.Thread(target=lambda: [lines.put(l.rstrip()) for l in p.stdout], daemon=True).start()
        end = time.time() + 30
        ready = False
        while time.time() < end and p.poll() is None and not ready:
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                continue
            print("    ", line)
            ready = line.startswith(READY)
        time.sleep(1.5)
        count = lambda: subprocess.run(["pgrep", "-P", str(p.pid)], capture_output=True, text=True).stdout.split()
        before = count()
        second = subprocess.run([sys.executable, "-m", "sayhop"], stdin=subprocess.DEVNULL, timeout=15).returncode
        time.sleep(1.5)
        children = count()
        alive = p.poll() is None
        shows = second == 0 and len(children) == (
            len(before) + 1 if os.environ.get("SAYHOP_TEST") else len(before)
        )  # outside a test the window is already there
        if alive:
            p.send_signal(signal.SIGTERM)
        try:
            code = p.wait(8)
        except subprocess.TimeoutExpired:
            p.kill()
            code = "it did not stop"
        time.sleep(0.5)
        left = [c for c in children if subprocess.run(["ps", "-p", c], capture_output=True).returncode == 0]
    for ok, what in (
        (ready, "says that it is ready"),
        (alive, "stays on"),
        (shows, "started again, it only shows its window"),
        (code == 0, f"stops when asked ({code})"),
        (children and not left, f"leaves nothing behind (it had {len(children)} helpers, {len(left)} left)"),
    ):
        print("ok  " if ok else "FAIL", what)
    while not lines.empty():
        print("    ", lines.get())
    return not (ready and alive and shows and code == 0 and children and not left)


if __name__ == "__main__":
    sys.exit(main())
