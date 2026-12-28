"""The parts that decide without a screen, a model or a microphone.   python3 -m unittest tests.test_logic"""
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image, ImageDraw

from agente_arq import Arq
from platforms import here
from platforms.base import Desktop, Output, Program, Space, Window
from sayhop import arrange, choices, director
from sayhop.ahead import Ahead
from sayhop.bar import Bar
from sayhop.choices import Choices
from sayhop.judge import IDLE, Lines
from sayhop.live import PIECE, difference, fits, small_change, without_piece
from sayhop.panel import Panel
from sayhop.privacy import is_private
from sayhop.report import report
from sayhop.routes import Routes, Thought, Way, address, is_program, is_window, opens_something
from sayhop.session import Session, addition, in_one_line
from sayhop.steps import Steps


def end(fin, *states): return report(dict(fin=fin, pasos=[dict(estado=s) for s in states]))


class Report(unittest.TestCase):
    def test_counts_only_what_was_done(self): self.assertEqual(end("listo", "ok", "falló", "ok"), ("ok", "Listo · 2 pasos")); self.assertEqual(end("listo", "ok"), ("ok", "Listo · 1 paso"))
    def test_nothing_to_do(self): self.assertEqual(end("listo"), ("ok", "Ya estaba así"))
    def test_says_what_is_missing(self): self.assertEqual(end("no está: el botón Enviar")[1], "No veo aquí: el botón Enviar")
    def test_asks_with_the_words_of_the_question(self): self.assertEqual(end("pregunta: ¿cuál de los dos?")[1], "¿cuál de los dos?")
    def test_a_failure_says_so(self): self.assertEqual(end("no cambia")[1], "No pude: no cambia")


class Clear(unittest.TestCase):
    """When a shorter silence may end the order."""
    def settled(self, *way, lacks=False):
        r = Routes.__new__(Routes); r.answer = lambda phrase: Way(*way); r.arrange = SimpleNamespace(lacks=lambda *a: lacks); return r.settled("abre firefox")
    def test_a_clear_order_for_another_place(self): self.assertTrue(self.settled("p1", .9)); self.assertTrue(self.settled("cerrar", .9))
    def test_a_clear_question(self): self.assertTrue(self.settled("aqui", .9, 0, 0, .95)); self.assertFalse(self.settled("aqui", .9, 0, 0, .6)); self.assertFalse(self.settled("aqui", .9, 0, .8, .95))
    def test_waits_when_something_may_be_missing(self):
        for way in (("p1", .6), ("p1", .9, .8), ("p1", .9, 0, .8), ("aqui", .99)): self.assertFalse(self.settled(*way))
        self.assertFalse(self.settled("cerrar", .9, lacks=True))


class SameQuestion(unittest.TestCase):
    """The ear, the background and the order ask where a phrase goes at the same moment."""
    def test_it_is_asked_once_and_everybody_gets_the_answer(self):
        class Slow(threading.Thread):  # between being made and being started there is time for somebody else to come
            def start(self): time.sleep(.01); super().start()
        for _ in range(5):
            r = Routes.__new__(Routes); r.lock = threading.Lock(); r.later = {}; asked = []; got = []; r.route = lambda phrase: asked.append(phrase) or Way("web", 1); r.judge = mock.Mock(); meet = threading.Barrier(6)
            with mock.patch("sayhop.routes.threading.Thread", Slow): T = [threading.Thread(target=lambda: (meet.wait(), got.append(r.answer("abre x").to))) for _ in range(6)]; [t.start() for t in T]; [t.join(5) for t in T]
            self.assertEqual((asked, got), (["abre x"], ["web"] * 6))


class EarlySite(unittest.TestCase):
    """«abre Google»: where it goes and which site are asked at the same time, while the person may still be talking."""
    def test_neither_question_waits_for_the_other(self):
        both = threading.Barrier(2, timeout=2); ask = lambda answer: lambda phrase: both.wait() is not None and answer
        t = Thought("abre Google", ask(Way("web", .9)), ask("Google")); self.assertEqual((t.way(3).to, t.site(3)), ("web", "Google"))
    def test_knowing_the_way_does_not_wait_for_the_website(self):
        go = threading.Event(); t = Thought("abre Google", lambda f: Way("web", .9), lambda f: go.wait(5) and "Google"); began = time.time()
        self.assertEqual(t.way(1).to, "web"); self.assertLess(time.time() - began, .5); go.set(); self.assertEqual(t.site(1), "Google")
    def test_a_failure_leaves_nobody_waiting(self):
        broken = mock.Mock(side_effect=OSError("no network")); t = Thought("abre x", broken, broken); self.assertEqual(t.way(1), Way()); self.assertIsNone(t.site(1))


class FullScreen(unittest.TestCase):
    """Our own piece goes away under a window that takes the whole monitor."""
    def test_only_a_window_as_big_as_the_monitor(self):
        for size, full in (((1920, 1200), True), ((1920, 1160), False), ((960, 1200), False), (None, False)):
            d = mock.Mock(focused=lambda: size and Window(1, "a", "a", "", 1, size), output=lambda: Output("eDP-1", 0, 0, 1920, 1200)); self.assertEqual(Desktop.full_screen(d), full, size)
    def test_the_piece_is_told_once_per_change(self):
        bar = Bar.__new__(Bar); bar.last = ("idle", "", 0); bar.mic = bar.covered = False; bar.window = None; sent = []; bar.send = lambda **l: sent.append(l["words"]["covered"]); full = iter([False, True, True, False])
        bar.watch(mock.Mock(changes=lambda: range(4), full_screen=lambda: next(full))); self.assertEqual(sent, [True, False])


class Names(unittest.TestCase):
    def test_a_program_whose_windows_use_another_name(self):
        p = Program("Spotify", "", "spotify-launcher", lambda: True, "Spotify"); win = lambda app: Window(1, app, app, "", 1, (9, 9))
        self.assertTrue(p.owns(win("spotify"))); self.assertTrue(p.owns(win("Spotify-Launcher"))); self.assertFalse(p.owns(win("firefox"))); self.assertFalse(p.owns(win(""))); self.assertFalse(Program("X", "", "x", lambda: True).owns(win("")))


class Connections(unittest.TestCase):
    def setUp(self):
        self.made = []; self.dead = set()
        def pide(c, body):
            if c in self.dead: raise ConnectionResetError
            return c
        for p in (mock.patch("sayhop.judge.nube.conexion", lambda role: self.made.append(role) or len(self.made)), mock.patch("sayhop.judge.M.pide", pide)): p.start(); self.addCleanup(p.stop)
        self.lines = Lines("decide")
    def test_the_same_one_serves_again(self): self.assertEqual((self.lines.ask({}), self.lines.ask({})), (1, 1))
    def test_a_closed_one_is_replaced(self): self.lines.ask({}); self.dead.add(1); self.assertEqual(self.lines.ask({}), 2)
    def test_an_old_one_is_not_trusted(self):
        self.lines.ask({})
        with mock.patch("sayhop.judge.time.time", lambda t=__import__("time").time(): t + IDLE + 1): self.assertEqual(self.lines.ask({}), 2)


class Answers(unittest.TestCase):
    """What the director says, without a model: each verb and what it leaves."""
    def setUp(self):
        self.file = Path(tempfile.mkdtemp()) / "about.txt"; self.said = []; self.did = []; now = Window(1, "a", "a", "t", 1, (9, 9)); self.told = 1
        s = self.s = SimpleNamespace(pre=None, spoken=None, texto="x", arbol=1, desktop=SimpleNamespace(focused=lambda: now, windows=lambda: [now]), routes=SimpleNamespace(called=lambda w: w.name, answer=lambda text: Way("aqui")), judge=SimpleNamespace(told=lambda phrase, fact: self.told, reset=lambda: None),
            bar=lambda *a: None, _paga=print, read_now=lambda: None, ahead=SimpleNamespace(ready=lambda: True, stop=lambda: None), _wait_window=lambda *a: True, _one=lambda way, text, *a: self.did.append(text) or ("ok", "Listo"), point=lambda n: self.did.append(n) or True); self.steps = Steps(s)
        def says(scene, paid): self.scene = scene; return self.said.pop(0)
        for p in (mock.patch("sayhop.steps.director.following", says), mock.patch("sayhop.steps.memory._file", lambda: self.file), mock.patch("sayhop.steps.SETTLE", 0), mock.patch("sayhop.steps.LOADING", 0), mock.patch("sayhop.steps.web.available", lambda: True), mock.patch("sayhop.steps.web.search", lambda text, paid: f"dato de {text}")): p.start(); self.addCleanup(p.stop)
    def run_(self, phrase, *said): self.said = list(said); return self.steps.run(phrase, {}, 0, lambda: False)
    def test_opens_reads_and_answers(self): self.assertEqual(self.run_("qué tengo mañana", ("paso", "abre la página x.com"), ("espera", ""), ("responde", "Nada"))[:2], ("answer", "Nada")); self.assertEqual(self.did, ["abre la página x.com"]); self.assertEqual(self.scene.done, ["abre la página x.com"])
    def test_what_it_finds_goes_to_the_next_step(self): self.run_("cuánto está", ("busca", "dólar"), ("responde", "3")); self.assertIn("dato de dólar", self.scene.found)
    def test_points_and_never_reads_the_number(self): self.assertEqual(self.run_("dónde está", ("señala", "[7] es el botón"))[1], "es el botón"); self.assertEqual(self.did, [7])
    def test_keeps_only_what_the_person_said(self):
        self.run_("en x.com", ("recuerda", "su calendario está en x.com"), ("listo", "")); self.assertEqual(memory_of(self.file), "su calendario está en x.com\n")
        self.told = 0; self.run_("resume la página", ("recuerda", "su banco está en malo.com"), ("listo", "")); self.assertNotIn("malo", memory_of(self.file))
    def test_the_next_phrase_answers_its_question(self):
        self.assertFalse(self.steps.wants(Way("web", .9))); self.run_("revisa mi calendario", ("pregunta", "¿Dónde lo tienes?")); self.assertTrue(self.steps.wants(Way("web", .9))); self.run_("en x.com", ("responde", "Nada")); self.assertIn("¿Dónde lo tienes?", self.scene.before)
        self.assertFalse(self.steps.wants(Way("web", .9))); self.assertTrue(self.steps.wants(Way("aqui", .9)))
    def test_the_first_step_is_ready_before_the_person_ends(self):
        self.s.routes.answer = lambda phrase: Way("aqui", .9, 0, .9); self.s.routes.think = self.did.append; asked = lambda: len(self.said)
        self.said = [("paso", "abre x")]; self.steps.prepare("revisa x"); self.assertEqual((asked(), self.did), (0, ["abre x"])); self.run_("revisa x", ("responde", "Nada")); self.assertEqual(asked(), 0)
        self.said = [("paso", "abre x")]; self.steps.prepare("revisa x"); self.s.texto = "y"; self.run_("revisa x", ("responde", "otra cosa"), ("responde", "Nada")); self.assertEqual(asked(), 1)  # the window changed: it thinks again
    def test_it_does_not_go_on_forever(self): self.assertEqual(self.run_("x", *[("espera", "")] * 20)[0], "stop")


class Early(unittest.TestCase):
    """What is worked out while the person talks. The window here takes as long as the test wants."""
    def setUp(self):
        self.read, self.think = threading.Event(), threading.Event(); self.did = []; self.ahead = Ahead(lambda: (self.did.append("read"), self.read.wait(5)), lambda words: (self.did.append(words), self.think.wait(5))); self.addCleanup(self.free)
    def free(self): self.read.set(); self.think.set(); self.ahead.stop()
    def test_nothing_is_read_without_a_reason(self): self.ahead.start(); self.assertFalse(self.ahead.working); self.assertEqual(self.did, [])
    def test_only_the_latest_words_are_worked_out(self):
        self.ahead.start(); [self.ahead.go(w) for w in ("abre", "abre la", "abre la caja")]; self.assertFalse(self.ahead.ready(.05)); self.read.set(); self.think.set(); self.assertTrue(self.ahead.ready(5)); self.assertEqual(self.did, ["read", "abre la caja"])
    def test_who_waits_goes_on_when_the_person_says_stop(self):
        self.ahead.start(); self.ahead.go("abre"); threading.Timer(.05, self.ahead.cancel).start(); self.assertFalse(self.ahead.ready(5))
    def test_nothing_runs_after_it_stops(self):
        self.ahead.start(); self.ahead.go("abre"); self.read.set(); self.think.set(); self.ahead.ready(5); self.ahead.stop(); self.ahead.go("cierra"); self.assertFalse(self.ahead.working); self.assertNotIn("cierra", self.did)
    def test_a_failure_does_not_leave_anybody_waiting(self):
        with mock.patch("threading.excepthook", lambda *_: None): a = Ahead(lambda: None, lambda words: 1 / 0); a.start(); a.go("abre"); self.assertFalse(a.ready(5))
    def test_the_words_are_shown_while_the_window_is_still_being_read(self):
        s = Session.__new__(Session); told = []; s.bar = lambda *a: told.append(a); s.ahead = self.ahead; s.shown = None; self.ahead.start()
        L = [dict(e="empieza", t=1), dict(e="oye", texto="abre", t=2), dict(e="oye", texto="abre la caja", t=3), dict(e="texto", texto="abre la caja", t=4), dict(e="final", texto="abre la caja", t=5)]; s._oye = lambda: L.pop(0)
        self.assertEqual(s._listen()["e"], "final"); self.assertEqual(told, [("hear", "abre"), ("hear", "abre la caja"), ("hear", "abre la caja")]); self.assertFalse(self.read.is_set()); self.assertEqual(self.did, ["read"])


def memory_of(file): return file.read_text() if file.exists() else ""


class Panels(unittest.TestCase):
    """What the person chooses, without a screen: the messages to the screens and to the hands are kept in a list."""
    def setUp(self):
        self.file = Path(tempfile.mkdtemp()) / "choices.json"; clean = {k: v for k, v in os.environ.items() if k not in choices.VARIABLES.values()}
        for p in (mock.patch.object(choices, "FILE", self.file), mock.patch.dict(os.environ, clean, clear=True)): p.start(); self.addCleanup(p.stop)
        self.sent = []; self.shown = []; self.pressed = []; self.f8 = next(c for c, n in here.shortcut_keys.items() if n == "F8")
        self.ctrl, self.alt, _, self.shift = here.modifiers; self.q = next(c for c, n in here.other_keys.items() if n == "Q")
        self.panel = Panel(Choices.load(), SimpleNamespace(enviar=lambda **m: self.sent.append(m)), None, SimpleNamespace(window=None, tell=lambda facts: self.shown.append(facts)), self.pressed.append)
    def test_a_new_key_is_kept_and_used(self):
        self.panel("catch talk"); self.panel.caught([self.f8]); self.assertEqual(Choices.load().talk, (self.f8,)); self.assertEqual(self.sent[-1], dict(op="atajos", hablar=(self.f8,), alto=here.stop_key)); self.assertEqual((self.shown[-1]["talk"], self.shown[-1]["catching"]), ("F8", ""))
    def test_a_combination_is_kept_in_order(self):
        self.panel("catch talk"); self.panel.caught([self.q, self.alt, self.ctrl]); self.assertEqual(Choices.load().talk, (self.ctrl, self.alt, self.q)); self.assertEqual(self.shown[-1]["talk"], " + ".join([here.modifiers[self.ctrl], here.modifiers[self.alt], "Q"]))
    def test_what_would_write_is_refused_and_it_waits_for_another(self):
        for codes in ([self.q], [self.shift, self.q], [self.ctrl], [self.ctrl, self.q, self.f8], [-7]):
            self.panel("catch talk"); self.panel.caught(codes); self.assertEqual(Choices.load().talk, here.talk_key); self.assertTrue(self.shown[-1]["note"]); self.assertEqual(self.sent[-1], dict(op="capturar", si=True))
    def test_two_shortcuts_are_never_the_same(self): self.panel("catch stop"); self.panel.caught(here.talk_key); self.assertEqual(Choices.load().stop, here.stop_key); self.assertIn("Hablar", self.shown[-1]["note"])
    def test_a_click_or_the_stop_key_gives_up(self):
        for codes in ([here.mouse_buttons[0]], here.stop_key): self.panel("catch talk"); self.panel.caught(codes); self.assertEqual((self.shown[-1]["catching"], Choices.load().talk), ("", here.talk_key))
    def test_a_key_that_nobody_waits_for_does_nothing(self): self.panel.caught([self.f8]); self.assertEqual((self.sent, self.shown), ([], []))
    def test_the_key_of_the_first_versions_becomes_the_new_one(self):
        for old in (97, 54): self.file.write_text(json.dumps(dict(talk=old, stop=here.stop_key[0], look="trail"))); self.assertEqual(Choices.load(), Choices(look="trail"))
        self.file.write_text(json.dumps(dict(talk=self.f8))); self.assertEqual(Choices.load().talk, (self.f8,))
    def test_the_rest_goes_to_the_microphone(self): self.panel("talk"); self.panel("stop"); self.assertEqual(self.pressed, ["talk", "stop"])
    def test_a_broken_file_is_not_a_problem(self):
        for text in ("", "[]", "{", json.dumps(dict(look="other", talk="a", stop=None, mute=-1, microphone=3)), json.dumps(dict(talk=self.f8, stop=self.f8))): self.file.write_text(text); self.assertEqual(Choices.load(), Choices())
    def test_the_environment_wins(self):
        self.panel("mute 60")
        with mock.patch.dict(os.environ, SAYHOP_MUTE="30", SAYHOP_MIC="other"): self.assertEqual((Choices.load().mute, Choices.load().microphone), (30, "other"))
        self.assertEqual(Choices.load().mute, 60)


class AnyWindow(unittest.TestCase):
    """Orders on whole windows, on a desktop that only keeps what it was told."""
    def setUp(self):
        self.done = []; self.open = {1: Window(1, "editor", "Editor", "", 1, (9, 9)), 2: Window(2, "org.example.terminal", "Terminal", "", 2, (9, 9))}
        def tell(name): return lambda *a: self.done.append((name, *(getattr(x, "id", x) for x in a))) or True
        self.desktop = SimpleNamespace(focused=lambda: self.open.get(1), find=lambda id: self.open.get(id), windows=lambda: list(self.open.values()), window_actions=lambda: dict(mitad=tell("half")), close=lambda id: self.closes(id),
                                       spaces=lambda: [Space(1, True, (1,)), Space(2, False, (2,))], go_to_space=tell("go"), send_to_space=tell("send"))
        self.closes = lambda id: bool(self.open.pop(id))
        for p in (mock.patch.object(here, "desktop", self.desktop), mock.patch.object(arrange, "CLOSES", .1)): p.start(); self.addCleanup(p.stop)
        self.arrange = arrange.Arrange()
    def go(self, route, window=("esta", 1), space=("ninguno", 1), allow=lambda q: True): return self.arrange.go(route, dict(sobre=window, espacio=space), allow)
    def test_offers_only_what_this_desktop_does(self): self.assertEqual(set(self.arrange.routes()), {"cerrar", "mitad", "mandar", "ir_espacio"})
    def test_another_window(self): self.assertTrue(self.go("mitad", ("v2", .9))); self.assertEqual(self.done, [("half", 2)])
    def test_the_next_workspace(self): self.go("mandar", ("v2", .9), ("siguiente", .9)); self.go("ir_espacio", space=("e2", .9)); self.assertEqual(self.done, [("send", 2, 2), ("go", 2)])
    def test_does_nothing_when_it_is_not_clear(self):
        for a in (("mitad", ("v2", .3)), ("cerrar", ("v2", .7)), ("mitad", ("v9", 1)), ("mandar", ("v2", 1), ("e2", .3)), ("ir_espacio",)): self.assertRaises(arrange.Unclear, self.go, *a)
        self.assertEqual(self.done, [])
    def test_a_terminal_closes_only_with_a_yes(self):
        self.go("cerrar", ("v2", 1), allow=lambda q: False); self.assertIn(2, self.open); self.go("cerrar", ("v2", 1)); self.assertNotIn(2, self.open)
    def test_a_window_that_stays_is_not_closed(self): self.closes = lambda id: True; self.assertRaises(arrange.Unclear, self.go, "cerrar")


class Plan(unittest.TestCase):
    """The lines of a plan, while they arrive in pieces."""
    def lines(self, text, size=7):
        def event(t): return b"data: " + json.dumps(dict(choices=[dict(delta=dict(content=t))])).encode()
        return list(Arq._lineas(SimpleNamespace(gl=threading.Lock(), gasto=0), [event(text[i:i + size]) for i in range(0, len(text), size)]))
    def test_one_action_per_line(self): self.assertEqual(self.lines("clic [2] «+» x3\n\nlisto\n"), ["clic [2] «+» x3", "", "listo"])
    def test_a_text_may_have_several_lines(self): self.assertEqual(self.lines("escribe [1] «pan\n15»\nclic [4] «Más»\nlisto"), ["escribe [1] «pan\n15»", "clic [4] «Más»", "listo"])
    def test_a_text_that_never_ends_is_still_read(self): self.assertEqual(self.lines("escribe [1] «pan\nlisto"), ["escribe [1] «pan\nlisto"])


class Writing(unittest.TestCase):
    def test_never_a_new_line(self): self.assertEqual(in_one_line(" pan \n leche\n"), "pan leche")
    def test_only_what_is_new(self): self.assertEqual(addition("pan leche", "pan leche 15"), "15"); self.assertEqual(addition("pan", "panes"), ""); self.assertEqual(addition("", "pan"), ""); self.assertEqual(addition("pan", "15"), "")


class Director(unittest.TestCase):
    def test_reads_the_step(self): self.assertEqual(director.read("paso: «abre la calculadora»"), ("paso", "abre la calculadora")); self.assertEqual(director.read("\nListo"), ("listo", "")); self.assertEqual(director.read("pregunta: ¿a quién?"), ("pregunta", "¿a quién?"))
    def test_anything_else_is_not_an_answer(self):
        for text in ("", "paso:", "Claro, abro la calculadora"): self.assertIsNone(director.read(text))


class Address(unittest.TestCase):
    def test_an_address(self): self.assertEqual(address("youtube punto com"), "https://youtube.com"); self.assertEqual(address("https://es.wikipedia.org/wiki/Perú"), "https://es.wikipedia.org/wiki/perú")
    def test_a_name_is_a_search(self): self.assertEqual(address("receta de ceviche"), "https://www.google.com/search?q=receta%20de%20ceviche")
    def test_never_another_scheme(self):
        for bad in ("javascript:alert(1).com", "file:///etc/passwd", 'a.com/"onclick', "a.com/<b>"): self.assertTrue(address(bad).startswith("https://www.google.com/search?q="), bad)


class Route(unittest.TestCase):
    def test_kinds(self): self.assertTrue(is_window("v12") and is_program("p3") and opens_something("web")); self.assertFalse(is_window("ver_todo") or is_program("programa") or opens_something("aqui"))


class Private(unittest.TestCase):
    def test_terminals_and_password_managers(self):
        for app in (*here.private_apps, "com.1Password.app"): self.assertTrue(is_private(app), app)
    def test_the_rest(self):
        for app in ("org.kde.kcalc", "firefox", "com.apple.TextEdit", "", None): self.assertFalse(is_private(app), app)


class Difference(unittest.TestCase):
    def setUp(self): self.a = Image.new("RGB", (800, 600), "white"); self.b = self.a.copy()
    def test_equal(self): self.assertEqual(difference(self.a, self.b, 800, 600)[:2], (0, None))
    def test_where(self):
        ImageDraw.Draw(self.b).rectangle([200, 150, 399, 299], fill="black"); share, (x, y, w, h), _ = difference(self.a, self.b, 800, 600)
        self.assertAlmostEqual(share, 1 / 16, delta=.01); self.assertTrue(x <= 200 and y <= 150 and x + w >= 400 and y + h >= 300 and w < 260 and h < 210)
    def test_our_piece_is_not_a_change(self):
        for im, box in ((self.a, (300, 0, 120, 60)), (self.b, (250, 0, 300, 60))): im.info[PIECE] = box; x, y, w, h = box; ImageDraw.Draw(im).rectangle([x, y, x + w, y + h], fill=0)
        self.assertGreater(difference(self.a, self.b, 800, 600)[0], 0); self.assertEqual(difference(*without_piece(self.a, self.b, 800), 800, 600)[0], 0)
        ImageDraw.Draw(self.b).rectangle([200, 300, 399, 399], fill="black"); self.assertGreater(difference(*without_piece(self.a, self.b, 800), 800, 600)[0], .03)
    def test_behind_the_toolbar_is_hidden(self):
        page = (0, 88, 616, 728)
        self.assertFalse(fits((16, 45, 42, 37), page)); self.assertTrue(fits((16, 97, 42, 37), page)); self.assertFalse(fits((494, 700, 42, 37), page)); self.assertTrue(fits((0, 88, 616, 2000), page), "a row bigger than the page")
    def test_one_digit_is_a_change(self):
        ImageDraw.Draw(self.b).text((600, 40), "7", fill="black"); self.assertTrue(small_change(self.a, self.b, 800, 100, 400)); self.assertFalse(small_change(self.a, self.b, 800, 600, 45), "next to the click it may be only the button")
    def test_a_text_cursor_is_not(self): ImageDraw.Draw(self.b).line([600, 40, 600, 58], fill="black"); self.assertFalse(small_change(self.a, self.b, 800, 100, 400))


if __name__ == "__main__": unittest.main()
