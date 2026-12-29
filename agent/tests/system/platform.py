"""Does this system do what platforms/base.py promises? Opens a small window, reads it, uses the mouse and the keyboard and checks the effect.
No models and no microphone. It moves the real pointer: do not touch anything for half a minute.   python3 -m tests.system.platform [folder for pictures] [only these steps]"""

import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace

from engine.hands import Hands
from engine.live import Live
from engine.screen import Screen
from PIL import Image
from platforms import here

os.environ["SAYHOP_CHOICES"] = os.path.join(tempfile.mkdtemp(), "choices.json")  # not what the person chose
from sayhop import questions as Q
from sayhop.bar import Bar
from sayhop.choices import Choices
from sayhop.panel import Panel
from sayhop.settings import HANDS

MAC = here.name == "mac"
SAMPLE = os.path.join(os.path.dirname(__file__), "sample_cocoa.py" if MAC else "sample_gtk.py")
desktop = here.desktop


def wait(what, sec=8):
    """The first true value of what(), or its last value when the time is over."""
    end = time.time() + sec
    while not (v := what()) and time.time() < end:
        time.sleep(0.05)
    return v


class Reader(Live):
    def _from_picture(self, L):
        return []


class Test:
    def __init__(self):
        self.failed = []
        self.talks = []
        self.apps = []
        self.hands = Hands(HANDS, blind=not MAC, talk=here.talk_key, on_talk=self.talks.append)
        self.screen = None

    def check(self, what, ok, note=""):
        print("ok  " if ok else "FAIL", what, note, flush=True)
        ok or self.failed.append(what)
        return ok

    def open(self, title):
        self.apps.append(subprocess.Popen([sys.executable, SAMPLE, title]))
        w = wait(lambda: (w := desktop.focused()) and w.title == title and w, 20)
        if not self.check(f"the new window «{title}» has the focus", w, "" if w else f"focused: {desktop.focused()}"):
            raise SystemExit(1)
        return w

    def enter(self):
        self.screen = self.screen or Screen()
        w = self.screen.take()
        self.hands(op="ventana", id=w.id)
        self.tree = Reader(w, self.screen, None, None, None, here.popups())

    def find(self, name):
        return next((e for e in self.tree.read()[1].values() if e.name == name), None)

    def shows(self, text):
        return wait(lambda: text in self.tree.read()[0], 2)

    def click(self, name, **m):
        e = wait(lambda: self.find(name), 3)
        if not e:
            return self.check(f"finds «{name}»", False, "\n" + self.tree.read()[0])
        x, y, w, h = self.tree.bring(e)
        x += min(w, 60) / 2
        y += h / 2
        if not self.tree.reachable(e, x, y):
            return self.check(f"«{name}» can be touched", False, str((x, y, w, h)))
        r = self.hands(**{"op": "clic", **m}, x=x + self.screen.x, y=y + self.screen.y)
        return r if r["ok"] else self.check(f"touches «{name}»", False, str(r))

    # --- the promises
    def reading(self):
        w = self.screen.win
        self.check(
            "size and place of the window",
            w.size[0] >= 420 and w.size[1] >= 320,
            f"{w.size} at {self.screen.x, self.screen.y} on {self.screen.out}",
        )
        wait(lambda: self.find("Contar"), 5)
        print(self.tree.text)
        roles = {n: (e := self.find(n)) and e.role for n in ("Contar", "Acepto", "Nombre")}
        self.check("role of each element", roles == {"Contar": "botón", "Acepto": "casilla", "Nombre": "campo"}, str(roles))
        off = {n: (e := self.find(n)) and e.disabled for n in ("Contar", "Apagado")}
        self.check("which buttons can be used", off == {"Contar": False, "Apagado": True}, str(off))
        T = []
        for _ in range(15):
            t = time.perf_counter()
            self.tree.read()
            T.append(1000 * (time.perf_counter() - t))
        print(f"     reading: median {statistics.median(T):.1f} ms, worst {max(T):.1f} ms of {len(T)}")

    def picture(self, folder):
        t = time.perf_counter()
        im = self.screen.picture()
        ms = 1000 * (time.perf_counter() - t)
        k = im.width / self.screen.w
        self.check(
            "picture of the window",
            len(im.getcolors(1 << 24)) > 20 and abs(im.height / im.width - self.screen.h / self.screen.w) < 0.02,
            f"{im.size}, {k:.2f} pixels per point, {ms:.0f} ms",
        )
        folder and im.save(f"{folder}/window.png")

    def mouse(self):
        r = self.click("Contar")
        self.check("one click", self.shows("Cuenta: 1"), str(r))
        self.click("Contar", n=2)
        self.check("double click", self.shows("Cuenta: 3"))
        self.click("Acepto")
        self.check("the check box is marked", wait(lambda: self.find("Acepto").checked, 2))

    def gestures(self):
        """The right button, and a drag from one control to another."""
        self.click("Ficha" if MAC else "Contar", boton="derecho")
        self.check("right click", self.shows("Clic derecho"))
        x, y, w, h = self.tree.bring(self.find("Caja"))
        r = self.click("Ficha", op="arrastrar", hasta=[self.screen.x + x + w / 2, self.screen.y + y + h / 2])
        self.check("drags one thing to another", self.shows("Ficha en Caja"), str(r))

    def travel(self):
        """The pointer goes like a hand. Another program, which does not know where we left it, has to find it there."""
        near, far = (self.screen.x + 30, self.screen.y + 60), (self.screen.x + self.screen.w - 40, self.screen.y + self.screen.h - 40)
        go = lambda hands, to, **m: hands(op="mover", x=to[0], y=to[1], **m)
        go(self.hands, near)
        r = go(self.hands, far)
        print(f"     from corner to corner: {r['ms']:.0f} ms")
        self.check("it takes a moment to go far", r["ok"] and 150 < r["ms"] < 700, str(r))
        other = Hands(HANDS, blind=True)
        other(op="ventana", id=self.screen.win.id)
        r = go(other, near)
        other.close()
        other.process.wait(5)
        at = r.get("desde") or (0, 0)
        self.check("finds where the pointer is", abs(at[0] - far[0]) < 1.5 and abs(at[1] - far[1]) < 1.5, f"{r} instead of {far}")
        r = go(self.hands, far, salta=True)
        self.check("or goes at once", r["ms"] < 150, str(r))

    def typing(self):
        text = "Peña, ¿qué tal? 100 % ñandú 🙂"
        field = lambda: self.find("Nombre").value
        r = self.click("Nombre", op="texto", s=text, limpiar=True)
        self.check("writes any symbol", wait(lambda: field() == text, 2), f"{field()!r} {r}")
        self.click("Nombre", op="texto", s="otro", limpiar=True)
        self.check("replaces the text", wait(lambda: field() == "otro", 2), repr(field()))
        self.click("Nombre", op="texto", s=" más", fin=True)
        self.check("adds at the end", wait(lambda: field() == "otro más", 2), repr(field()))
        self.hands(op="tecla", teclas=["backspace"])
        self.check("presses a key", wait(lambda: field() == "otro má", 2), repr(field()))

    def menus(self, folder):
        self.click("Prueba")
        self.check("the menu bar opens", wait(lambda: self.find("Reiniciar"), 3))
        self.click("Reiniciar")
        self.check("an entry of the menu works", self.shows("Cuenta: 0"))
        e = next((e for e in self.tree.read()[1].values() if e.role == "lista"), None)
        self.check("the pop-up list is there", e, "" if e else self.tree.text)
        if e:
            self.click(e.name)
            opened = wait(lambda: self.find("Verde"), 3)
            folder and self.shot(f"{folder}/list.png")
            self.check("the list opens", opened, "" if opened else self.tree.text)
            self.click("Verde")
            self.check("chooses from the list", self.shows("«Color: Verde»"))

    def key(self, code):
        """A key of the person. On macOS it is a real one; on Linux the hands of the tests do not listen to the keyboard and it is simulated inside them."""
        codes = code if isinstance(code, tuple) else (code,)
        if not MAC:
            return self.hands.send(op="simular", codigos=codes)
        import Quartz as Q

        control = 0x40001 if 59 in codes else 0  # Control of the left side
        for c, down in [*((c, True) for c in codes), *((c, False) for c in reversed(codes))]:
            e = Q.CGEventCreateKeyboardEvent(None, c, down)
            Q.CGEventSetFlags(e, 0 if c == 59 and not down else control)
            Q.CGEventPost(Q.kCGHIDEventTap, e)
            time.sleep(0.1)

    def person(self):
        """What the person presses stops the agent. The keys come from outside the hands."""
        self.hands.person.clear()
        self.click("Contar")
        time.sleep(0.2)
        self.check("our own click is not the person", not self.hands.person.is_set())
        self.key(123)
        self.check("a key of the person is noticed", self.hands.person.wait(2))
        self.key(here.talk_key)
        self.check("the talk key goes down and up", wait(lambda: [t["si"] for t in self.talks] == [True, False], 2), str(self.talks))

    def focus(self):
        """The hands refuse to touch a window that is not the chosen one."""
        second = self.open("Sayhop sample 2")
        r = self.hands(op="tecla", teclas=["a"])
        self.check("refuses another window", not r["ok"], str(r))
        self.check("opener of the same program: none", desktop.opener(second) is None)
        self.check(
            "gives the focus back", desktop.focus(self.first.id) and wait(lambda: (w := desktop.focused()) and w.id == self.first.id, 3)
        )
        self.check("closes a window", desktop.close(second.id) and wait(lambda: not desktop.find(second.id), 4))

    def arrange(self):
        """What is done to a window that is not the active one."""
        other = self.open("Sayhop sample 3")
        do = desktop.window_actions()
        out = self.screen.out
        free = desktop.free_area(out)
        width = lambda: (w := desktop.find(other.id)) and w.size[0] or 0
        self.check("names of the actions", not set(do) - set(Q.WINDOW), " ".join(do))
        desktop.focus(self.first.id)
        time.sleep(0.5)

        def act(what, name, ok):
            done = do[name](desktop.find(other.id))
            self.check(what, done and wait(ok, 4), f"{done} {desktop.find(other.id)}")
            time.sleep(0.8)

        act("half of the screen", "mitad", lambda: abs(width() - free[2] / 2) < 40)
        before = width()
        act("a little wider", "mas_ancha", lambda: width() > before + 50)
        before = width()
        act("a little narrower", "mas_angosta", lambda: width() < before - 50)
        act("full screen", "pantalla_completa", lambda: width() >= out.width - 2)
        time.sleep(1.5)
        act("out of full screen", "pantalla_completa", lambda: 0 < width() < out.width - 2)
        time.sleep(1)
        if desktop.spaces():
            here_now = next(s.number for s in desktop.spaces() if s.focused)
            there = here_now + 1
            where = lambda: next((s.number for s in desktop.spaces() if other.id in s.windows), None)
            self.check(
                "sends a window to another workspace",
                desktop.send_to_space(other, there) and wait(lambda: where() == there, 3),
                str(desktop.spaces()),
            )
            now = lambda: next((s.number for s in desktop.spaces() if s.focused), None)
            self.check("goes to a workspace by its number", desktop.go_to_space(there) and wait(lambda: now() == there, 3))
            desktop.go_to_space(here_now)
        self.check(
            "closes a window that is not the active one",
            desktop.focus(self.first.id) and desktop.close(other.id) and wait(lambda: not desktop.find(other.id), 4),
        )
        desktop.focus(self.first.id)
        wait(lambda: (w := desktop.focused()) and w.id == self.first.id, 3)
        time.sleep(0.5)

    def piece(self, folder):
        bar = Bar()
        pressed = []
        ear = SimpleNamespace(open=False, tell=lambda **m: pressed.append(m))
        panel = Panel(Choices.load(), self.hands, SimpleNamespace(ear=ear), bar, pressed.append)
        self.hands.on_keys = panel.caught
        panel.show()
        bar.listen(panel)
        before = desktop.focused().id
        count = len(desktop.windows())
        try:
            wait(lambda: bar.size[0], 8)
            bar("work", "Abriendo la calculadora")
            self.check("the piece makes room for the words", wait(lambda: bar.size[0] > 200, 4), str(bar.size))
            time.sleep(0.6)
            self.check("the piece draws the words on its pill", *self.drawn(bar))
            bar("ok", "Listo", 0.5)
            self.check("a message goes away by itself", wait(lambda: 0 < bar.size[0] < 60, 3), str(bar.size))
            bar("ask", "¿Toco «Pagar»? Di «sí»", 0)
            self.check("a question shows at once", wait(lambda: bar.size[0] > 200, 1), str(bar.size))
            self.check("the piece does not take the focus", (w := desktop.focused()) and w.id == before, str(w))
            self.check(
                "the piece is not a window of the person",
                len(desktop.windows()) == count,
                str([(w.name, w.title) for w in desktop.windows()]),
            )
            folder and self.shot(f"{folder}/desktop.png")
            bar(
                "answer",
                "Mañana lunes 28 tienes un café con Rosa a las 11:00 y, por la tarde, el dentista a las 4. El martes no tienes nada anotado.",
                9,
            )
            self.check("an answer opens a card with all its words", wait(lambda: bar.size[0] == 428 and bar.size[1] > 90, 3), str(bar.size))
            time.sleep(0.6)
            folder and self.shot(f"{folder}/answer.png")
            self.dropdown(bar, folder)
            self.window(bar, panel, pressed, folder)
        finally:
            bar.close()
            self.check("the piece closes with the agent", bar.p.wait(5) == 0)

    def covered(self, folder):
        """Under a full screen window the piece at rest goes away, does not take clicks, and comes back when it has something to say."""
        bar = Bar()
        clicked = []
        bar.listen(clicked.append)
        full = desktop.window_actions()["pantalla_completa"]
        out = desktop.output()
        dark = lambda: self.dark_in_the_middle(out, folder)
        try:
            threading.Thread(target=bar.watch, args=(desktop,), daemon=True).start()
            wait(lambda: bar.size[0], 8)
            bar.rest()
            time.sleep(0.6)
            self.check("the piece shows over a normal window", dark() and not bar.covered)
            full(desktop.focused())
            t = time.time()
            self.check("notices the full screen window", wait(lambda: bar.covered, 5), f"{time.time() - t:.2f} s")
            time.sleep(1)
            self.check("the piece goes away", not dark())
            self.hands(op="clic", x=out.x + out.width / 2, y=out.y + self.screen.area[1] + 12)
            time.sleep(0.4)
            self.check("and takes no clicks", not clicked, str(clicked))
            bar("work", "Abriendo la calculadora")
            self.check("it comes back to say something", wait(dark, 3))
            bar.rest()
            self.check("and goes away again", wait(lambda: not dark(), 3))
            full(desktop.focused())
            self.check("out of full screen it is there", wait(lambda: not bar.covered and dark(), 6))
            time.sleep(0.8)
        finally:
            bar.close()
            bar.p.wait(5)
            self.screen.take()

    def dark_in_the_middle(self, out, folder):
        """The ground of the piece, somewhere between the top of the monitor and the place under the bars. The samples are light."""
        path = os.path.join(folder or tempfile.gettempdir(), "covered.png")
        self.shot(path)
        im = Image.open(path).convert("L")
        k = im.width / out.width
        middle, low = out.width / 2, int(self.screen.area[1]) + 25
        return sum(im.getpixel((int((middle + a) * k), int(b * k))) < 70 for a in range(-20, 21) for b in range(low)) > 0.4 * 41 * 13

    def dropdown(self, bar, folder):
        """With the mouse: the pointer, the button that appears under it, a new key, an animation, and the cross."""
        other = next(c for c, name in here.shortcut_keys.items() if name == "F8")
        saved = Choices.load
        letter = next(c for c in range(1, 50) if c not in here.shortcut_keys and c not in (*here.stop_key, *here.modifiers))

        def click(x, y):
            out = self.screen.out
            self.hands(op="clic", x=out.x + out.width / 2 + x, y=bar.box(self.screen)[1] + y)

        bar.rest()
        wait(lambda: 0 < bar.size[0] < 60, 3)
        click(0, 14)
        self.check("the button of the panel appears under the pointer", wait(lambda: bar.size == (46, 56), 3), str(bar.size))
        click(0, 42)
        self.check("the panel unfolds", wait(lambda: bar.size[0] > 400, 3), str(bar.size))
        time.sleep(1.2)
        folder and self.shot(f"{folder}/dropdown.png")
        click(150, 100)
        time.sleep(0.4)
        self.key(letter)
        time.sleep(0.3)
        folder and self.shot(f"{folder}/catching.png")
        self.check("a key that writes is refused", saved().talk == here.talk_key)
        self.key(other)
        self.check("the new talk key is kept", wait(lambda: saved().talk == (other,), 2), str(saved()))
        self.talks.clear()
        self.key(other)
        self.check("the new talk key works at once", wait(lambda: [t["si"] for t in self.talks] == [True, False], 2), str(self.talks))
        click(-94, 400)
        self.check("the animation is kept for the next time", wait(lambda: saved().look == "trail", 2), saved().look)
        time.sleep(0.3)
        folder and self.shot(f"{folder}/chosen.png")
        click(171, 32)
        self.check("the panel folds to the pointer", wait(lambda: bar.size == (46, 28), 3), str(bar.size))
        time.sleep(0.6)
        folder and self.shot(f"{folder}/folded.png")

    def window(self, bar, panel, pressed, folder):
        """The window opens once, does the same as the panel, and closing it leaves the rest on."""
        panel.open()
        w = wait(lambda: (w := desktop.focused()) and w.pid == bar.window.p.pid and w, 8)
        if not self.check("the window opens with the focus", w, "" if w else str(desktop.focused())):
            return
        panel.open()
        time.sleep(1)
        self.check("it opens only once", sum(x.pid == w.pid for x in desktop.windows()) == 1)
        screen = Screen()
        screen.take()
        self.hands(op="ventana", id=w.id)

        def click(x, y):
            self.hands(op="clic", x=screen.x + x, y=screen.y + y)
            time.sleep(0.5)

        folder and self.shot(f"{folder}/sentence.png")
        click(screen.w - 133, 37)
        self.check("its shape is kept for the next time", wait(lambda: Choices.load().shape == "index", 2), Choices.load().shape)
        # the same sums as ui/window_index.blood. A word is so high that the language does not matter
        top = 100 + max(0, (screen.h - 620) * 0.32)
        word = 1.06 * min(82, (screen.w - 464) / 4.6)
        right = screen.w - 360  # where the choices of a page start
        click(80, top + word * 1.5)
        click(right + 30, top + 23)
        self.key(here.talk_key)
        self.check("a key can be changed in the window too", wait(lambda: Choices.load().talk == here.talk_key, 2), str(Choices.load()))
        time.sleep(0.3)
        folder and self.shot(f"{folder}/keys.png")
        click(80, top + word * 2.5)
        time.sleep(0.6)
        folder and self.shot(f"{folder}/motion.png")
        click(right + 240, top + 240)
        self.check("and the animation", wait(lambda: Choices.load().look == "swarm", 2), Choices.load().look)
        click(screen.w - 97, 37)
        time.sleep(0.6)
        folder and self.shot(f"{folder}/world.png")
        pressed.clear()
        click(screen.w / 2, screen.h * 0.4)
        self.check("a click on the animation opens the microphone", wait(lambda: "talk" in pressed, 2), str(pressed))
        click(screen.w - 169, 37)
        pressed.clear()
        click(70, screen.h - 58)
        self.check("and so does the button", wait(lambda: "talk" in pressed, 2), str(pressed))
        self.check("the window closes", desktop.close(w.id) and wait(lambda: bar.window is None, 4))
        self.check("the piece stays", bar.p.poll() is None)
        desktop.focus(self.first.id)
        self.screen.take()
        self.hands(op="ventana", id=self.first.id)

    def drawn(self, bar):
        """Between the pointer and the button there are light letters on a dark pill. The light of the animation stays lower."""
        fd, path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        self.shot(path)
        im = Image.open(path).convert("L")
        os.unlink(path)
        out = self.screen.out
        k = im.width / out.width
        x, y, w, _ = bar.box(self.screen)
        x -= out.x
        y -= out.y
        middle = [im.getpixel((int((x + a) * k), int((y + b) * k))) for a in range(48, int(w) - 62) for b in range(14, 29)]
        light = sum(v > 170 for v in middle) / len(middle)
        dark = sum(v < 60 for v in middle) / len(middle)
        return 0.03 < light < 0.5 and dark > 0.5, f"{light:.0%} light, {dark:.0%} dark"

    def shot(self, path):
        subprocess.run(["screencapture", "-x", path] if MAC else ["grim", path])

    def microphone(self):
        """A second of sound is 48000 bytes. A computer without a microphone is not a failure."""
        p = subprocess.Popen(here.recorder(HANDS, os.environ.get("SAYHOP_MIC", "")), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        time.sleep(2)
        early = p.poll()
        p.terminate()
        sound, why = p.communicate()
        self.check(
            "the microphone gives sound at the right pace",
            early is not None or 48000 < len(sound) < 120000,
            f"{len(sound)} bytes in 2 s {why.decode().strip()}",
        )

    def system(self):
        self.check("actions of the system", len(here.actions()) >= 9, " ".join(here.actions()))
        P = here.programs()
        self.check("installed programs", MAC and len(P) > 10 or not MAC, str(len(P)))

    def run(self, folder=None, *only):
        try:
            self.first = self.open("Sayhop sample")
            time.sleep(0.5)
            self.enter()
            steps = (
                self.reading,
                self.picture,
                self.mouse,
                self.gestures,
                self.typing,
                *((self.menus, self.person) if MAC else ()),
                self.focus,
                self.arrange,
                self.piece,
                self.covered,
                self.microphone,
                self.system,
                self.travel,
            )  # travel starts other hands, and Wayland lets only one program write
            for step in [s for s in steps if not only or s.__name__ in only]:
                try:
                    step(*([folder] if step in (self.picture, self.menus, self.piece, self.covered) else []))
                except Exception as x:
                    self.check(step.__name__, False, f"{type(x).__name__}: {x}")
        finally:
            self.hands.close()
            for p in self.apps:
                p.terminate()
        print("all good" if not self.failed else f"{len(self.failed)} failed: {self.failed}")
        return bool(self.failed)


if __name__ == "__main__":
    sys.exit(Test().run(*sys.argv[1:]))
