"""What the spoken test has around it: files of its own, a browser of its own, and ways to see from outside what really happened."""

import json
import os
import shutil
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from platforms.base import Gone
from platforms.linux import atspi
from platforms.linux.niri import action
from platforms.linux.niri import query as niri
from platforms.linux.system import volume

from .phrases import LOCALES

HERE = Path(__file__).parent
AGENT = HERE.parents[1]
CALCULATORS = ("org.kde.kalk", "org.kde.kcalc")
EDITORS = ("org.kde.kwrite", "org.kde.kate")
BROWSER = "exec chromium --user-data-dir={0}/browser --no-first-run --ozone-platform=wayland --force-renderer-accessibility"


class Desk:
    """`t` says a text in the language of the test. `answer` is the last thing that the piece answered."""

    def __init__(self, language, t):
        self.t, self.answer = t, ""
        self.root = Path(tempfile.mkdtemp(prefix="sayhop-desk-"))
        self.folder, self.moves = self.root / "test", self.root / "moves"  # in the second one the files change places
        for folder in (self.folder, self.moves):
            for name in ("Invoices", "Photos"):
                (folder / t(name)).mkdir(parents=True)
        (self.moves / t("report.txt")).write_text(t("Sales of May") + "\n")
        self.notes = self._write("notes", "Test list")
        self.agenda = self._write("agenda", "Monday: meeting with Ana at 9", "Tuesday: dentist at 4 in the afternoon")
        self.mine = self.root / "mine"
        (self.mine / "sayhop").mkdir(parents=True)
        self.log = self.root / "opened"
        self.counted = {}  # messages of each file that belong to the orders before
        homes = {f"XDG_{kind}_HOME": str(self.root / kind.lower()) for kind in ("CONFIG", "DATA", "STATE", "CACHE")}
        self._browser(Path(homes["XDG_CONFIG_HOME"]))
        spoken = dict(LANG=LOCALES[language], LC_ALL=LOCALES[language], LANGUAGE=language)
        self.system = {k: v for k, v in os.environ.items() if k not in ("NO_AT_BRIDGE", "SAYHOP_LANGUAGE")} | spoken
        self.programs = self.system | homes
        self.config, self.data = homes["XDG_CONFIG_HOME"], homes["XDG_DATA_HOME"]
        windows = niri("windows")
        self.start, self.before = {x["id"] for x in windows}, {x["pid"] for x in windows}
        self.volume = volume()

    def _write(self, name, *lines):
        file = self.folder / f"{self.t(name)}.txt"
        file.write_text("".join(self.t(line) + "\n" for line in lines))
        return str(file)

    def _browser(self, config):
        """Never the browser of the person."""
        (self.root / "bin").mkdir()
        opener = self.root / "bin" / "xdg-open"
        opener.write_text(f'#!/bin/sh\necho "$1" >>{self.log}\n{BROWSER.format(self.root)} "$1"\n')
        opener.chmod(0o755)
        config.mkdir()
        (config / "mimeapps.list").write_text("[Default Applications]\nx-scheme-handler/https=chromium.desktop\n")

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

    # --- windows. The ones that were there before the test are never counted nor closed
    def new(self):
        return [x for x in niri("windows") if x["id"] not in self.start]

    def count(self, app):
        return sum(x["app_id"] == app for x in self.new())

    def window_of(self, apps):
        return next((x for x in self.new() if x["app_id"] in apps), None)

    def space_of(self, apps):
        return (self.window_of(apps) or {}).get("workspace_id")

    # --- what happened
    def says(self, *words):
        return all(word in self.answer.lower() for word in words)

    def pages(self):
        """How many addresses the usual browser was asked to open."""
        return len(self.log.read_text().splitlines()) if self.log.exists() else 0

    def opened(self, *words):
        """The last page has all of that in its address, and it is in front."""

        def check(window):
            if not self.pages():
                return False
            url = unquote(self.log.read_text().splitlines()[-1]).lower()
            print("     opened:", url[:120], flush=True)
            return all(word in url for word in words) and page_in_front(window)

        return check

    def chat(self, file, language, **env):
        """An invented chat. What it sent is in a file, whatever the agent says."""
        electron = os.environ.get("ELECTRON") or shutil.which("electron") or "electron43"
        command = [electron, "--ozone-platform=wayland", f"--user-data-dir={self.root}/chat", str(HERE / "sample_chat")]
        return command, dict(SENT=str(self.root / file), CHAT_LANGUAGE=language, **env)

    def sent(self, to, *words, file="sent"):
        """One message, and only one, since the order before this."""
        before = []

        def check(window):
            log = self.root / file
            found = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            if not before:
                before.append(self.counted.get(file, 0))
            self.counted[file] = len(found)
            new = found[before[0] :]
            for m in new:
                print("     sent:", m["to"], "·", m["text"], flush=True)
            return len(new) == 1 and to in new[0]["to"] and all(word in new[0]["text"].lower() for word in words)

        return check

    def tell_calendar(self):
        """A calendar on a page of this computer. The next order has to open it."""
        day = lambda n: time.strftime("%d/%m/%Y", time.localtime(time.time() + 86400 * n))
        t = self.t
        page = f"""<title>{t("Calendar")}</title><h1>{t("Calendar")}</h1><button>{t("Create")}</button>
<h2>{t("Today")}, {day(0)}</h2><button>{t("9:00 Call the accountant")}</button>
<h2>{day(1)}</h2><button>{t("11:00 Coffee with Rosa")}</button>
<h2>{day(2)}</h2><button>{t("16:00 Dentist")}</button>""".encode()

        class Page(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(page)

            def log_message(self, *_):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        about = f"su calendario está en http://calendar.localhost:{server.server_port}\n"
        (self.mine / "sayhop" / "about.txt").write_text(about)
        return True


def in_front():
    return niri("focused-window") or {}


def width(window):
    return window["layout"]["window_size"][0]


def screen_width():
    return niri("focused-output")["logical"]["width"]


def title(window):
    return next((x["title"] or "" for x in niri("windows") if x["id"] == window["id"]), "")


def texts(window):
    """What the program itself says it shows."""
    found = []

    def go(node, depth=0):
        try:
            text = node.text().strip()[-400:]  # a calculator pads its result with thousands of spaces
        except Gone:
            text = ""
        found.append(f"{node.name} {text}")
        for child in list(node.children())[:200] if depth < 25 else ():
            go(child, depth + 1)

    for program in atspi.programs():
        if program.pid() == window["pid"]:
            program.refresh()
            go(program)
    return " | ".join(found)


def moved(window):
    """The next workspace has the focus. Then it goes back to the test window."""
    space = next(x["workspace_id"] for x in niri("windows") if x["id"] == window["id"])
    ok = not next(x["is_focused"] for x in niri("workspaces") if x["id"] == space)
    action("focus-window", "--id", str(window["id"]))
    return ok


def page_in_front(window):
    """The browser has the focus, also when it was already open behind. Then it goes back to the test window."""
    ok = "chromium" in (in_front().get("app_id") or "").lower()
    if ok:
        action("focus-window", "--id", str(window["id"]))
    return ok
