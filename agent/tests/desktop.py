"""Spoken orders on native programs, on your real desktop: simulated key, virtual microphone. The effect is checked from outside the agent.
Usage, on niri: python3 -m tests.desktop [kcalc kwrite dolphin blind]   blind = a program that publishes nothing, read only from its picture.
OPEN=1 leaves the microphone open for all the orders instead of holding the key for each one.
The voices are in voices/. After a new phrase: python3 -m tests.voices"""

import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import unquote

A = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [A]
from engine.hands import Hands
from platforms.base import Gone
from platforms.linux import atspi
from platforms.linux.niri import action
from platforms.linux.niri import query as niri
from platforms.linux.system import volume

from tests import voices

TMP = tempfile.mkdtemp(prefix="sayhop-desk-")
F, MOVES = TMP + "/prueba", TMP + "/mudanza"  # in the second one the files change places
[os.makedirs(f + "/" + d) for f in (F, MOVES) for d in ("Facturas", "Fotos")]
open(MOVES + "/informe.txt", "w").write("Ventas de mayo\n")
open(F + "/notas.txt", "w").write("Lista de prueba\n")
PIC = os.environ.get("PICS")
OPEN = os.environ.get("OPEN")
SINK = f"sayhop_test_{os.getpid()}"
MINE = TMP + "/mine"
os.makedirs(MINE)
os.makedirs(TMP + "/bin")
open(F + "/agenda.txt", "w").write("Lunes: reunión con Ana a las 9\nMartes: dentista a las 4 de la tarde\n")
open(TMP + "/bin/xdg-open", "w").write(
    f'#!/bin/sh\necho "$1" >>{TMP}/opened\nexec chromium --user-data-dir={TMP}/browser --no-first-run --ozone-platform=wayland --force-renderer-accessibility "$1"\n'
)
os.chmod(TMP + "/bin/xdg-open", 0o755)  # never your own browser
XDG = {f"XDG_{k}_HOME": f"{TMP}/{k.lower()}" for k in ("CONFIG", "DATA", "STATE", "CACHE")}
ENV = {k: v for k, v in os.environ.items() if k != "NO_AT_BRIDGE"} | XDG
LAST = [""]  # what the piece answered
os.makedirs(XDG["XDG_CONFIG_HOME"])
open(XDG["XDG_CONFIG_HOME"] + "/mimeapps.list", "w").write("[Default Applications]\nx-scheme-handler/https=chromium.desktop\n")


def said(*words):
    return all(w in LAST[0].lower() for w in words)


START = {x["id"] for x in niri("windows")}
mine = lambda app: sum(x["app_id"] == app and x["id"] not in START for x in niri("windows"))  # never counts or closes your own windows
title = lambda w: next((x["title"] or "" for x in niri("windows") if x["id"] == w["id"]), "")


def texts(w):
    """What the program itself says it shows."""
    L = []

    def go(o, n=0):
        try:
            v = o.text().strip()[-400:]  # a calculator pads its result with thousands of spaces
        except Gone:
            v = ""
        L.append(f"{o.name} {v}")
        for c in list(o.children())[:200] if n < 25 else ():
            go(c, n + 1)

    for a in atspi.programs():
        if a.pid() == w["pid"]:
            a.refresh()
            go(a)
    return " | ".join(L)


def moved(w):
    """The next workspace has the focus. Then it goes back to the test window."""
    a = next(x["workspace_id"] for x in niri("windows") if x["id"] == w["id"])
    ok = not next(x["is_focused"] for x in niri("workspaces") if x["id"] == a)
    action("focus-window", "--id", str(w["id"]))
    return ok


def page_in_front(w):
    """The browser has the focus, also when it was already open behind. Then it goes back to the test window."""
    ok = "chromium" in (focus_app() or "").lower()
    ok and action("focus-window", "--id", str(w["id"]))
    return ok


def opened(*words):
    """The last page has all of that in its address, and it is in front."""

    def check(w):
        try:
            url = unquote(open(TMP + "/opened").read().splitlines()[-1]).lower()
        except (OSError, IndexError):
            return False
        print("     opened:", url[:120], flush=True)
        return all(x in url for x in words) and page_in_front(w)

    return check


def pages():
    """How many addresses the usual browser was asked to open."""
    return len(open(TMP + "/opened").read().splitlines()) if os.path.exists(TMP + "/opened") else 0


def chat(file, **env):
    """An invented chat. What it sent is in a file, whatever the agent says."""
    electron = os.environ.get("ELECTRON") or shutil.which("electron") or "electron43"
    command = [electron, "--ozone-platform=wayland", f"--user-data-dir={TMP}/chat", A + "/tests/sample_chat"]
    return command, dict(SENT=f"{TMP}/{file}", **env)


def sent(to, *words, times=1, file="sent"):
    def check(w):
        found = [json.loads(line) for line in open(f"{TMP}/{file}")] if os.path.exists(f"{TMP}/{file}") else []
        found and print("     sent:", found[-1]["to"], "·", found[-1]["text"], flush=True)
        return len(found) == times and to in found[-1]["to"] and all(x in found[-1]["text"].lower() for x in words)

    return check


SUM = "suma siete más ocho en la calculadora y anota el resultado en el editor de texto"
CASES = dict(
    # written is not sent
    chat=(
        *chat("sent"),
        [
            ("Mándale un hola a Rosa Medina.", sent("Rosa Medina", "ola")),
            ("Escríbele a cualquiera que ya llegué.", sent("", "llegu", times=2)),
        ],
    ),
    chat_enter=(*chat("sent2", NO_BUTTON="1"), [("Mándale un hola a Rosa Medina.", sent("Rosa Medina", "ola", file="sent2"))]),
    # the chat is open behind another window: the message goes there, and not to another program for messages
    behind=(
        *chat("sent3"),
        [
            ("Abre la calculadora.", lambda w: focus_app() in CALC),
            ("Mándale un hola a Rosa Medina.", sent("Rosa Medina", "ola", file="sent3")),
        ],
    ),
    # a page that is already open is not opened again, and a browser that the person names is the one that opens it
    tabs=(
        ["kclock"],
        {},
        [
            ("Abre Google.", page_in_front),
            ("Abre YouTube.", page_in_front),
            ("Abre Google.", lambda w: pages() == 2 and "Google" in title(niri("focused-window") or w) and page_in_front(w)),
        ],
    ),
    named=(
        ["kclock"],
        {},
        [
            ("Abre YouTube en Chromium.", lambda w: pages() == 0 and page_in_front(w)),
            (
                "No, ahí no, ábrelo en Chromium.",
                lambda w: pages() == 0 and mine("chromium") == 1 and page_in_front(w),
            ),  # it was already there
        ],
    ),
    kcalc=(
        ["kcalc"],
        {},
        [
            ("siete más ocho, dale igual", lambda w: "15" in texts(w)),
            ("borra todo y suma nueve más seis", lambda w: "15" in texts(w) or "9+6" in texts(w).replace(" ", "")),
        ],
    ),
    kwrite=(
        ["kwrite", F + "/notas.txt"],
        {},
        [("abre el menú archivo", None), ("nuevo", lambda w: "notas" not in title(w) or mine("org.kde.kwrite") == 2)],
    ),
    write=(
        ["kwrite", F + "/notas.txt"],
        {},
        [
            ("escribe comprar pan y leche", lambda w: "lista de prueba comprar pan y leche" in " ".join(texts(w).lower().split())),
            (
                "borra todo y escribe llamar al banco",
                lambda w: "llamar al banco" in texts(w).lower() and "lista de prueba" not in texts(w).lower(),
            ),
        ],
    ),
    dolphin=(["dolphin", "--new-window", F], {}, [("abre la carpeta Facturas", lambda w: title(w).startswith("Facturas"))]),
    right=(
        ["dolphin", "--new-window", F],
        {},
        [("haz clic derecho en la carpeta Facturas y dale a propiedades", lambda w: mine("org.kde.dolphin") == 2)],
    ),
    drag=(
        ["dolphin", "--new-window", MOVES],
        {},
        [
            (
                "arrastra informe a la carpeta Fotos",
                lambda w: os.listdir(MOVES + "/Fotos") == ["informe.txt"] and not os.path.exists(MOVES + "/informe.txt"),
            )
        ],
    ),
    dialog=(
        ["kwrite", F + "/notas.txt"],
        {},
        [
            ("abre el menú preferencias", None),
            ("configurar atajos de teclado", lambda w: mine("org.kde.kwrite") == 2),
            ("cierra esa ventanita", lambda w: mine("org.kde.kwrite") == 1 and bool(title(w))),
        ],
    ),
    menu=(
        ["kwrite", F + "/notas.txt"],
        {},
        [("abre el menú preferencias y dale a configurar atajos de teclado", lambda w: mine("org.kde.kwrite") == 2)],
    ),
    then=(
        ["kclock"],
        {},
        [
            (
                "abre la calculadora y suma siete más ocho",
                lambda w: (
                    niri("focused-window")["app_id"] in ("org.kde.kalk", "org.kde.kcalc")
                    and bool(re.search(r"\b15\b", texts(niri("focused-window"))))
                ),
            )
        ],
    ),
    # any window, not only the active one
    arrange=(
        ["kclock"],
        {},
        [
            ("abre la calculadora", lambda w: focus_app() in CALC),
            (
                "pon esta ventana a la mitad de la pantalla",
                lambda w: niri("focused-window")["layout"]["window_size"][0] < niri("focused-output")["logical"]["width"] * 0.52,
            ),
            ("manda la calculadora al siguiente espacio", lambda w: space_of(CALC) not in (None, space_of(("org.kde.kclock",)))),
            ("cierra el reloj", lambda w: not mine("org.kde.kclock")),
        ],
    ),
    # closing a terminal asks first: a third value says yes with the talk key
    private=(
        ["kitty", "--config=NONE", "-o", "confirm_os_window_close=0", "sleep", "90"],
        {},
        [("cierra la terminal", lambda w: not mine("kitty"), "yes")],
    ),
    # one order that crosses two programs
    across=(
        ["kwrite", F + "/notas.txt"],
        {},
        [
            (
                SUM,
                lambda w: bool(re.search(r"\b15\b", texts(w))) and "Lista de prueba" in texts(w),
            )
        ],
    ),
    # said while it works, with the microphone open: another order leaves that one, and talk with somebody else changes nothing
    change=(
        ["kclock"],
        {},
        [
            (SUM + " || Abre Google.", page_in_front),
            (
                SUM + " || abre el editor de texto y escribe que mañana hay reunión a las nueve",
                lambda w: "reuni" in texts(niri("focused-window")).lower() and not re.search(r"\b15\b", texts(niri("focused-window"))),
            ),
        ],
    ),
    talk=(["kwrite", F + "/notas.txt"], {}, [(SUM + " || Pásame la sal, porfa.", lambda w: bool(re.search(r"\b15\b", texts(w))))]),
    # the data is in one window and goes to another that is not open yet
    carry=(
        ["dolphin", "--new-window", F],
        {},
        [
            (
                "abre el editor de texto y anota cómo se llaman las carpetas que hay aquí",
                lambda w: (
                    (
                        e := next(
                            (x for x in niri("windows") if x["app_id"] in ("org.kde.kwrite", "org.kde.kate") and x["id"] not in START), None
                        )
                    )
                    is not None
                    and all(n in texts(e) for n in ("Facturas", "Fotos"))
                ),
            )
        ],
    ),
    hop=(
        ["kwrite", F + "/notas.txt"],
        {},
        [
            (
                "abre el reloj y ponlo en pantalla completa",
                lambda w: (
                    focus_app() == "org.kde.kclock"
                    and niri("focused-window")["layout"]["window_size"][0] >= niri("focused-output")["logical"]["width"] - 2
                ),
            )
        ],
    ),
    pair=(
        ["kclock"],
        {},
        [
            ("abre la calculadora y el editor de texto", lambda w: space_of(CALC) and space_of(("org.kde.kwrite", "org.kde.kate"))),
            ("cierra la calculadora y el reloj", lambda w: not space_of(CALC) and not mine("org.kde.kclock")),
        ],
    ),
    # it answers in words, from the window and from a page that has to be opened
    ask=(
        ["kwrite", F + "/agenda.txt"],
        {},
        [("¿a qué hora es el dentista?", lambda w: said("4") and "dentista a las 4 de la tarde" in texts(w))],
    ),
    calendar=(
        ["kclock"],
        {},
        [
            ("¿puedes revisar mi calendario?", lambda w: said("?") and tell_calendar()),
            ("¿qué tengo mañana?", lambda w: said("rosa", "11") and not said("contador")),
        ],
    ),
    where=(["kwrite", F + "/notas.txt"], {}, [("¿dónde está el botón de deshacer?", lambda w: said("deshacer"))]),
    search=(["kclock"], {}, [("¿cuál es la última versión de Blender?", lambda w: said("blender") and any(c.isdigit() for c in LAST[0]))]),
    # a window that never stays still and publishes nothing: the words and the next program do not wait for it
    busy=(
        [sys.executable, A + "/tests/sample_busy.py", "Chat"],
        dict(AT_SPI_BUS_ADDRESS="unix:path=/nonexistent", GTK_A11Y="none"),
        [("Necesito que revises, este, el reloj.", lambda w: focus_app() == "org.kde.kclock" and len(LAST[0]) > 5)],
    ),
    # the second one: the browser is behind, and the person repeats the verb because nothing happened yet
    web=(["kclock"], {}, [("Abre Google.", page_in_front), ("Abre YouTube. | Abre. | Abre.", page_in_front)]),
    google=(
        ["kclock"],
        {},
        [
            ("Busca en Google cómo comprar una moto.", opened("google.", "moto")),
            (
                "Le dije que abra el reloj y demoró demasiado. Eh, busca videos de cocina en YouTube.",
                opened("youtube.com/results", "cocina"),
            ),
            ("Abre YouTube.", opened("youtube.com")),
        ],
    ),
    thunar=(["thunar", F], {}, [("abre la carpeta Fotos", lambda w: title(w).startswith("Fotos"))]),
    calc=(
        ["soffice", f"-env:UserInstallation=file://{TMP}/lo", "--norestore", "--nologo", "--calc"],
        {},
        [("pon la letra en negrita", None), ("abre el menú insertar", None)],
    ),
    desk=(
        ["kclock"],
        {},
        [
            ("baja el volumen", lambda w: volume() < VOL - 0.05),
            ("sube el volumen", lambda w: volume() > VOL - 0.015),
            ("ve al espacio de trabajo de abajo", moved),
            ("cierra este programa", lambda w: not mine("org.kde.kclock")),
        ],
    ),
    # one click in a program that publishes nothing, and an order that does not need its window
    sight=(
        ["soffice", f"-env:UserInstallation=file://{TMP}/lo", "--norestore", "--nologo", "--calc"],
        dict(AT_SPI_BUS_ADDRESS="unix:path=/nonexistent", GTK_A11Y="none", QT_ACCESSIBILITY="0"),
        [("abre el menú insertar", None), ("pon la letra en negrita", None), ("Abre Google.", page_in_front)],
    ),
    blind=(["kcalc"], dict(AT_SPI_BUS_ADDRESS="unix:path=/nonexistent", QT_ACCESSIBILITY="0"), [("siete más ocho, dale igual", None)]),
)


def tell_calendar():
    """A calendar on a page of this computer, in a browser of its own. The next order has to open it."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    day = lambda n: time.strftime("%d/%m/%Y", time.localtime(time.time() + 86400 * n))
    page = f"<title>Calendario</title><h1>Calendario</h1><button>Crear</button><h2>Hoy, {day(0)}</h2><button>9:00 Llamar al contador</button><h2>{day(1)}</h2><button>11:00 Café con Rosa</button><h2>{day(2)}</h2><button>16:00 Dentista</button>".encode()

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
    os.makedirs(MINE + "/sayhop", exist_ok=True)
    open(MINE + "/sayhop/about.txt", "w").write(f"su calendario está en http://calendario.localhost:{server.server_port}\n")
    return True


VOL = volume()
CALC = ("org.kde.kalk", "org.kde.kcalc")


def focus_app():
    return (niri("focused-window") or {}).get("app_id")


def space_of(apps):
    return next((x["workspace_id"] for x in niri("windows") if x["app_id"] in apps and x["id"] not in START), None)


def main(names):
    before = (niri("focused-window") or {}).get("id")
    start = START
    mod = subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=" + SINK], capture_output=True, text=True).stdout.strip()
    app = None
    ps = []
    bad = 0
    L = queue.Queue()

    def cut(*_):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        sys.exit("cut short")

    signal.signal(signal.SIGTERM, cut)
    try:
        app = subprocess.Popen(
            [sys.executable, "-u", *(os.environ.get("APP") or "-m sayhop").split()],
            cwd=A,
            env={
                **os.environ,
                "SAYHOP_TEST": "1",
                "SAYHOP_CHOICES": MINE + "/sayhop/choices.json",
                "PATH": f"{TMP}/bin:" + os.environ["PATH"],
                "SAYHOP_MIC": SINK + ".monitor",
                "XDG_CONFIG_HOME": XDG["XDG_CONFIG_HOME"],
            },
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        threading.Thread(target=lambda: ([L.put(l.strip()) for l in app.stdout], L.put(None)), daemon=True).start()

        def until(*starts, t=30):
            end = time.time() + t
            while time.time() < end:
                try:
                    l = L.get(timeout=0.2)
                except queue.Empty:
                    continue
                if l is None:
                    raise SystemExit("the app closed")
                if l and "WARN" not in l and "vkAcq" not in l:
                    print("   ", l[:330], flush=True)
                if l.startswith(starts):
                    return l
            return "[timeout]"

        key = lambda s: app.stdin.write(json.dumps(dict(op="simular", s=s)) + "\n")
        until("[ok] Sayhop listo")
        if OPEN:
            key("abajo")
            time.sleep(0.1)
            key("arriba")
            time.sleep(0.5)
        for n in names:
            cmd, env, orders = CASES[n]
            if os.path.exists(TMP + "/opened"):
                os.remove(TMP + "/opened")  # each case counts its own pages
            old = {w["id"] for w in niri("windows")}
            p = subprocess.Popen(cmd, env=ENV | env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ps.append(p)
            w = None
            for _ in range(200):
                time.sleep(0.1)
                w = next((x for x in niri("windows") if x["id"] not in old), None)
                if w:
                    break
            time.sleep(1.2)
            action("focus-window", "--id", str(w["id"]))
            time.sleep(0.3)
            size = w["layout"]["window_size"]
            print("==", n, w["app_id"], size)
            if cmd[0] == "dolphin":  # hide the side panel: it names your disks
                m = Hands(A + "/sayhop-hands")
                m(op="ventana", id=w["id"])
                m(op="tecla", teclas=["f9"])
                time.sleep(0.5)
                m.close()
            for i, (f, check, *yes) in enumerate(orders):
                assert OPEN or " || " not in f, "it needs the microphone open"
                assert niri("focused-window")["id"] not in start, "another window has the focus"
                OPEN or key("abajo")
                time.sleep(0.1)
                began = time.time()
                subprocess.run(
                    ["pacat", "--device=" + SINK, "--raw", "--format=s16le", "--rate=24000", "--channels=1", "--latency-msec=20"],
                    input=voices.said(f),
                )
                before, gap, last = f.rpartition(" || ")
                first = began + len(voices.said(before + gap + last.split(" | ")[0])) / 48000
                OPEN or key("arriba")
                LAST[0] = ""
                l = until("[ok]", "[stop]", "[ask]", "[answer]")
                LAST[0] = l.removeprefix("[answer]") if l.startswith("[answer]") else ""
                print(f"     {time.time() - first:.2f} s from the end of the first words to the result")
                if yes and l.startswith("[ask]"):
                    time.sleep(0.5)
                    for s in ("abajo", "arriba") * 2:
                        key(s)
                        time.sleep(0.08)
                    l = until("[ok]", "[stop]")
                time.sleep(0.4)
                now = next((x["layout"]["window_size"] for x in niri("windows") if x["id"] == w["id"]), size)
                now != size and print("     the window changed size:", size, now)
                if PIC:
                    subprocess.run(["grim", "-s", "0.6", f"{PIC}/{n}-{i}.png"])
                good = check(w) if check else None
                t = time.time()
                while good is False and time.time() - t < 2:
                    time.sleep(0.2)
                    good = check(w)  # a window takes a moment to close
                if OPEN and " | " in f:  # the order may end before the person does, and then the rest is another one
                    time.sleep(3)
                    while not L.empty():
                        L.get()
                bad += good is False
                good is False and print(
                    "     windows:",
                    [(x["app_id"], x["title"]) for x in niri("windows") if x["id"] not in start],
                    [t.strip()[:120] for t in texts(w).split(" | ") if len(t.strip()) > 14][:6],
                )
                print("LOOK" if good is None else "GOOD" if good else "BAD ", n, "|", f, flush=True)
            time.sleep(1.8)
            action("close-window", "--id", str(w["id"]))
            time.sleep(0.3)
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(5)  # it may be asking to save the test file
            for x in niri("windows"):  # what the agent opened: a program that allows one copy would not open a window for the next case
                if x["id"] not in start:
                    action("close-window", "--id", str(x["id"]))
            time.sleep(0.8)
    finally:
        if app:
            app.send_signal(signal.SIGTERM)
            app.wait(8)
        for x in niri("windows"):
            if x["id"] not in start:
                action("close-window", "--id", str(x["id"]))  # also what the agent opened
        for p in ps:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for _ in range(20):  # little by little: some desktop panels undo a sudden rise to protect your ears
            if volume() > VOL - 0.005:
                break
            subprocess.run(["wpctl", "set-volume", "-l", str(VOL), "@DEFAULT_AUDIO_SINK@", "5%+"])
            time.sleep(0.4)
        subprocess.run(["pactl", "unload-module", mod])
        before and action("focus-window", "--id", str(before))
        shutil.rmtree(TMP, ignore_errors=True)
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or list(CASES)))
