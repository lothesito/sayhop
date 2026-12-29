"""The parts that decide without a screen, a model or a microphone.   python3 -m unittest tests.test_logic"""

import io
import json
import os
import queue
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import providers
from engine import hands as engine_hands
from engine import privacy
from engine.order import Order, Step
from platforms import here
from platforms.base import Desktop, Output, Program, Space, Tab, Window
from sayhop import arrange, choices, director, site
from sayhop.ahead import Ahead
from sayhop.bar import Bar
from sayhop.choices import Choices
from sayhop.ear import Ear, Heard
from sayhop.hands import Hands
from sayhop.judge import Judge
from sayhop.panel import Panel
from sayhop.report import report
from sayhop.routes import Routes, Thought, Way, is_program, is_window, opens_something
from sayhop.session import Closed, Session
from sayhop.site import address
from sayhop.steps import Steps


def end(how, *failures):
    return report(Order("x", end=how, steps=[Step("a step", failed) for failed in failures]))


class Report(unittest.TestCase):
    def test_counts_only_what_was_done(self):
        self.assertEqual(end("listo", "", "falló", ""), ("ok", "Listo · 2 pasos"))
        self.assertEqual(end("listo", ""), ("ok", "Listo · 1 paso"))

    def test_nothing_to_do(self):
        self.assertEqual(end("listo"), ("ok", "Ya estaba así"))

    def test_says_what_is_missing(self):
        self.assertEqual(end("no está: el botón Enviar")[1], "No veo aquí: el botón Enviar")

    def test_asks_with_the_words_of_the_question(self):
        self.assertEqual(end("pregunta: ¿cuál de los dos?")[1], "¿cuál de los dos?")

    def test_a_failure_says_so(self):
        self.assertEqual(end("no cambia")[1], "No pude: no cambia")


class Hearing(unittest.TestCase):
    """The ear is another process, that needs a moment to connect."""

    def ear(self, out):
        with (
            mock.patch("sayhop.ear.subprocess.Popen", return_value=SimpleNamespace(stdin=mock.Mock(), stdout=out)),
            mock.patch.object(here, "recorder", return_value=[]),
            mock.patch("sayhop.ear.providers.hearing", return_value=dict(api="scribe")),
        ):
            return Ear(lambda v: None, "")

    def test_nobody_is_told_to_speak_before_it_hears(self):
        r, w = os.pipe()
        ready = []
        t = threading.Thread(target=lambda: ready.append(self.ear(os.fdopen(r))))
        t.start()
        t.join(0.1)
        self.assertEqual(ready, [])
        os.write(w, b'{"e": "listo"}\n')
        os.close(w)
        t.join(5)
        self.assertTrue(ready[0].live)

    def test_it_says_when_it_could_not_connect(self):
        self.assertRaises(ConnectionError, self.ear, io.StringIO(""))


class NoNetwork(unittest.TestCase):
    """The person has to know that nobody hears them."""

    def setUp(self):
        self.told = []
        self.bar = bar = Bar.__new__(Bar)
        bar.last, bar.mic, bar.covered, bar.window, bar.offline = ("idle", "", 0), False, False, None, False
        bar.send = lambda words: self.told.append((words["state"], words["text"]))
        self.session = Session.__new__(Session)
        self.session.bar, self.session.busy = bar, False
        self.session.ear = SimpleNamespace(set=lambda on: None)

    def test_it_says_so_while_the_microphone_is_open(self):
        self.session.microphone(True)
        self.session.network(False)
        self.assertEqual(self.told[-1], ("stop", "Sin internet: no te oigo. Sigo intentando"))
        self.bar("listen")
        self.assertEqual(self.told[-1][0], "stop", "a noise does not hide it")
        self.session.network(True)
        self.assertEqual(self.told[-1], ("listen", ""))

    def test_with_the_microphone_closed_it_is_quiet(self):
        self.session.network(False)
        self.assertEqual(self.told[-1], ("idle", ""))
        self.session.microphone(True)
        self.assertEqual(self.told[-1][0], "stop")

    def test_it_does_not_cover_what_it_is_doing(self):
        self.session.busy = True
        self.session.network(False)
        self.assertEqual(self.told, [])

    def test_the_ear_tells_it(self):
        ear, heard = Ear.__new__(Ear), []
        ear._held, ear.network = queue.Queue(), heard.append
        ear.process = SimpleNamespace(stdout=['{"e": "red", "hay": false}', '{"e": "red", "hay": true}'])
        ear._read(None, None, lambda what: None)
        self.assertEqual(heard, [False, True])
        self.assertEqual(ear.held().next()["e"], "final", "only that it ended")


class Clear(unittest.TestCase):
    """When a shorter silence may end the order."""

    def settled(self, *way, lacks=False):
        r = Routes.__new__(Routes)
        r.answer = lambda phrase: Way(*way)
        r.arrange = SimpleNamespace(lacks=lambda *a: lacks)
        return r.settled("abre firefox")

    def test_a_clear_order_for_another_place(self):
        self.assertTrue(self.settled("p1", 0.9))
        self.assertTrue(self.settled("cerrar", 0.9))

    def test_a_clear_question(self):
        self.assertTrue(self.settled("aqui", 0.9, 0, 0, 0.95))
        self.assertFalse(self.settled("aqui", 0.9, 0, 0, 0.6))
        self.assertFalse(self.settled("aqui", 0.9, 0, 0.8, 0.95))

    def test_waits_when_something_may_be_missing(self):
        for way in (("p1", 0.6), ("p1", 0.9, 0.8), ("p1", 0.9, 0, 0.8), ("aqui", 0.99)):
            self.assertFalse(self.settled(*way))
        self.assertFalse(self.settled("cerrar", 0.9, lacks=True))


class SameQuestion(unittest.TestCase):
    """The ear, the background and the order ask where a phrase goes at the same moment."""

    def test_it_is_asked_once_and_everybody_gets_the_answer(self):
        class Slow(threading.Thread):  # between being made and being started there is time for somebody else to come
            def start(self):
                time.sleep(0.01)
                super().start()

        for _ in range(5):
            r = Routes.__new__(Routes)
            r.lock, r.later, r.recent = threading.Lock(), {}, lambda: ""
            asked = []
            got = []
            r.route = lambda phrase: asked.append(phrase) or Way("web", 1)
            r.judge, r.site = mock.Mock(), lambda phrase: "https://x.com"
            meet = threading.Barrier(6)
            with mock.patch("sayhop.routes.threading.Thread", Slow):
                T = [threading.Thread(target=lambda: (meet.wait(), got.append(r.answer("abre x").to))) for _ in range(6)]
                [t.start() for t in T]
                [t.join(5) for t in T]
            self.assertEqual((asked, got), (["abre x"], ["web"] * 6))


class WhileTalking(unittest.TestCase):
    """Where an order goes is asked with the first words, and never waits for the window."""

    def setUp(self):
        self.asked, self.go = [], threading.Event()
        r = self.routes = Routes.__new__(Routes)
        r.lock, r.later, r.latest, r.judge, r.recent = threading.Lock(), {}, None, mock.Mock(), lambda: ""
        r.site = lambda phrase: "https://x.com"
        r.route = lambda phrase: (self.asked.append(phrase), self.go.wait(5)) and Way("web", 1)
        self.addCleanup(self.go.set)

    def test_one_phrase_at_a_time(self):
        [self.routes.early(words) for words in ("abre", "abre goo", "abre google")]
        self.assertEqual(self.asked, ["abre"])

    def test_the_last_words_are_not_asked_again_for_a_full_stop(self):
        self.go.set()
        self.routes.early("abre google")
        self.assertEqual((self.routes.answer("Abre Google.").to, self.asked), ("web", ["abre google"]))

    def seen(self, way, blind=True, wants=False):
        s = Session.__new__(Session)
        page = mock.Mock(blind=blind)
        s.ear, s.worker = mock.Mock(), mock.Mock(page=page)
        s.routes, s.steps = mock.Mock(answer=lambda words: Way(way, 1)), mock.Mock(wants=lambda way: wants)
        s._think("x")
        return page.see_all.called, s.worker.prepare.call_args.kwargs["here"]

    def test_the_whole_window_is_only_seen_for_an_order_that_needs_it(self):
        self.assertEqual(self.seen("web"), (False, False))
        self.assertEqual(self.seen("aqui"), (False, True))  # one look may be enough
        self.assertEqual(self.seen("aqui", blind=False), (True, True))
        self.assertEqual(self.seen("web", wants=True), (True, False))


class EarlySite(unittest.TestCase):
    """«abre Google»: where it goes and which site are asked at the same time, while the person may still be talking."""

    def test_neither_question_waits_for_the_other(self):
        both = threading.Barrier(2, timeout=2)
        ask = lambda answer: lambda phrase: both.wait() is not None and answer
        t = Thought("abre Google", ask(Way("web", 0.9)), ask("Google"), mock.Mock())
        self.assertEqual((t.way(3).to, t.site(3)), ("web", "Google"))

    def test_knowing_the_way_does_not_wait_for_the_website(self):
        go = threading.Event()
        t = Thought("abre Google", lambda f: Way("web", 0.9), lambda f: go.wait(5) and "Google", mock.Mock())
        began = time.time()
        self.assertEqual(t.way(1).to, "web")
        self.assertLess(time.time() - began, 0.5)
        go.set()
        self.assertEqual(t.site(1), "Google")

    def test_a_failure_leaves_nobody_waiting(self):
        broken = mock.Mock(side_effect=OSError("no network"))
        t = Thought("abre x", broken, broken, broken)
        self.assertEqual(t.way(1), Way())
        self.assertIsNone(t.site(1))


class Follows(unittest.TestCase):
    """Whether a phrase needs the one before is asked beside the rest, and only when there is one."""

    def follows(self, before):
        r = Routes.__new__(Routes)
        r.lock, r.later, r.latest, r.recent = threading.Lock(), {}, None, lambda: before
        r.site, r.route = lambda phrase: None, lambda phrase: Way("p1", 0.9)
        r.judge = mock.Mock(follows=mock.Mock(return_value=0.8))
        return r.answer("ábrelo desde ahí"), r.judge.follows

    def test_with_something_before(self):
        way, asked = self.follows("la persona pidió «abre x»")
        self.assertEqual(way, Way("p1", 0.9, follows=0.8))
        asked.assert_called_once_with("ábrelo desde ahí", "la persona pidió «abre x»")

    def test_with_nothing_before(self):
        way, asked = self.follows("")
        self.assertEqual(way, Way("p1", 0.9))
        asked.assert_not_called()


class NothingLeft(unittest.TestCase):
    """«busca en Google cómo hacer pan»: the address already carries the search, so opening it is all there is to do."""

    def way(self, way, whole):
        self.asked = mock.Mock(return_value=whole)
        return Thought("x", lambda phrase: way, lambda phrase: "https://a.com/?q=pan", self.asked).way(1)

    def test_opening_the_address_was_everything(self):
        self.assertEqual(self.way(Way("web", 0.9, 0.9, 0, 0.9), True), Way("web", 0.9))
        self.asked.assert_called_once_with("x", "https://a.com/?q=pan")

    def test_something_is_left(self):
        way = Way("web", 0.9, 0.9)
        self.assertEqual(self.way(way, False), way)

    def test_a_phrase_that_seemed_to_need_two_programs(self):
        self.assertEqual(self.way(Way("web", 0.9, 0, 0.6), True), Way("web", 0.9))

    def test_only_an_address_is_asked_about(self):
        way = Way("p1", 0.9, 0.9)
        self.assertEqual(self.way(way, True), way)
        self.asked.assert_not_called()


class Votes(unittest.TestCase):
    """What Jev answers, and where the order ends up."""

    def setUp(self):
        r = self.routes = Routes.__new__(Routes)
        r.programs = [Program("Firefox", "", "firefox", None), Program("Spotify", "", "spotify", None)]
        r.known, r.browsers = {p.app: p for p in r.programs}, []
        r.reading = threading.Lock()
        r.arrange = SimpleNamespace(does={}, routes=dict, questions=lambda *a: {})
        r.actions = {}
        self.open = [
            Window(1, "chat", "Chat", "", 3, (9, 9)),
            Window(2, "spotify", "Spotify", "", 2, (9, 9)),
            Window(3, "own", "Mine", "", 1, (9, 9)),
        ]
        r.desktop = SimpleNamespace(windows=lambda: self.open, focused=lambda: self.open[0], opener=lambda w: None)
        patch = mock.patch.object(here, "players", dict)
        patch.start()
        self.addCleanup(patch.stop)

    def route(self, route, *which, serves=None):
        """`which`: what Jev says each time that it is asked for the program. `serves`: and which of the open windows is enough."""
        which = iter(which)
        serves = serves or dict(ninguna=1)
        route = {route: 0.9} if isinstance(route, str) else route
        self.asked = []

        def ask(questions, **state):
            self.asked.append(questions)
            self.state = state
            named = lambda: (lambda votes: dict(choice=max(votes, key=votes.get), probabilities=votes))(next(which, dict(ninguno=1)))
            votes = dict(ruta=route, abierta=serves() if callable(serves) and "abierta" in questions else serves)
            other = lambda k: dict(choice=max(votes[k], key=votes[k].get), probabilities=votes[k]) if k in votes else dict(noul=0)
            return {k: named() if k.startswith("cual") else other(k) for k in questions}

        self.routes.judge = SimpleNamespace(ask=ask)
        return self.routes.route("abre x")

    def test_a_program_and_its_window_are_one_choice(self):
        self.assertEqual(self.route("programa", dict(p1=0.95, ninguno=0.05)), Way("p1", 0.9))
        self.assertNotIn("v2", self.asked[0]["ruta"]["criteria"])
        self.assertNotIn("v2", self.asked[0]["cual0"]["criteria"])

    def test_a_window_of_no_known_program_can_be_named(self):
        self.assertIn("v3", self.asked_for("programa"))
        self.assertEqual(self.route("programa", dict(v3=0.95, ninguno=0.05)).to, "v3")

    def asked_for(self, route):
        self.route(route)
        return self.asked[0]["cual0"]["criteria"]

    def test_a_window_that_is_open_and_serves_goes_before_what_is_installed(self):
        """«Send Rosa a message», with a chat open behind: that chat, and not another one that nobody is using."""
        self.assertEqual(self.route("programa", dict(p0=0.95), serves=dict(p1=0.8, ninguna=0.2)), Way("p1", 0.9))
        self.assertEqual(self.route("programa", dict(p0=0.95), serves=dict(v3=0.8, ninguna=0.2)), Way("v3", 0.9))
        self.assertEqual(len(self.asked), 1)

    def test_a_doubt_asks_again_for_the_open_window_without_the_list_of_programs(self):
        """With a hundred names in sight, one that sounds like «message» wins."""
        serves = iter([dict(ninguna=0.7, p1=0.3), dict(p1=0.95, ninguna=0.05)])
        self.assertEqual(self.route("programa", dict(p0=0.5, ninguno=0.5), dict(p0=0.9), serves=lambda: next(serves)).to, "p1")
        self.assertEqual(len(self.asked), 2)
        self.assertNotIn("programas", self.state)

    def test_an_open_window_that_may_not_serve_is_not_chosen(self):
        self.assertEqual(self.route("programa", dict(p0=0.95), serves=dict(p1=0.4, v3=0.3, ninguna=0.3)).to, "p0")
        self.assertEqual(self.route("programa", dict(p0=0.95), serves=dict(ninguna=0.6, p1=0.4)).to, "p0")

    def test_an_open_window_does_not_change_an_order_for_here(self):
        self.assertEqual(self.route("aqui", serves=dict(p1=1)).to, "aqui")

    def test_the_windows_that_may_serve_are_the_other_ones_and_only_by_name(self):
        self.open.append(Window(4, "keepassxc", "KeePassXC", "", 1, (9, 9)))
        self.open[1] = Window(2, "spotify", "Spotify", "Soda Stereo - De música ligera", 2, (9, 9))
        self.route("programa")
        offered = self.asked[0]["abierta"]["criteria"]
        self.assertEqual(set(offered), {"p1", "v3", "ninguna"})
        self.assertNotIn("Soda", str(offered))

    def test_a_browser_is_not_offered_because_it_serves_for_everything(self):
        """Its pages have their own question: the chat may be in one of them."""
        self.routes.browsers = self.routes.programs[:1]
        self.open.append(Window(4, "firefox", "Firefox", "", 1, (9, 9)))
        self.route("programa")
        self.assertEqual(set(self.asked[0]["abierta"]["criteria"]), {"p1", "v3", "ninguna"})

    def test_another_window_of_the_program_in_front_is_not_offered(self):
        """The one in front already is that program: what it can do is something to do here."""
        self.open[0] = Window(5, "spotify", "Spotify", "", 4, (9, 9))
        self.route("programa")
        self.assertEqual(set(self.asked[0]["abierta"]["criteria"]), {"v3", "ninguna"})

    def test_with_one_window_nobody_asks_which_of_the_others_serves(self):
        del self.open[1:]
        self.assertEqual(self.route("programa", dict(p1=0.95)).to, "p1")
        self.assertNotIn("abierta", self.asked[0])

    def test_what_is_not_installed_is_a_website_and_never_another_window(self):
        self.assertEqual(self.route("programa", dict(ninguno=0.97, p0=0.03)), Way("web", 0.9))

    def test_a_doubt_is_asked_again_only_with_the_candidates(self):
        self.assertEqual(self.route("programa", dict(ninguno=0.5, p1=0.3, p0=0.2), dict(p1=0.8, ninguno=0.2)).to, "p1")
        self.assertEqual(set(self.asked[1]["cual"]["criteria"]), {"p0", "p1", "ninguno"})

    def test_a_program_or_a_website_is_something_to_open_anyway(self):
        doubt = dict(web=0.4, programa=0.35, aqui=0.25)
        self.assertEqual(self.route(doubt, dict(p1=0.95, ninguno=0.05)), Way("p1", 0.75))
        self.assertEqual(self.route(doubt, dict(ninguno=1)), Way("web", 0.75))

    def test_a_clear_website_is_never_a_program(self):
        self.assertEqual(self.route(dict(web=0.8, programa=0.1), dict(p0=0.95)).to, "web")

    def test_jev_knows_what_is_installed_when_it_chooses_between_a_program_and_a_website(self):
        self.route("programa", dict(p1=0.95))
        self.assertEqual(self.state["programas"], "Firefox, Spotify")

    def test_jev_knows_what_the_person_has_in_front(self):
        self.open[0] = Window(1, "firefox", "Firefox", "Recibidos (12) - Gmail", 3, (9, 9))
        self.route("aqui")
        self.assertEqual(self.state["ventana_actual"], "Firefox, con «Recibidos (12) - Gmail»")

    def test_nobody_is_told_what_a_private_window_shows(self):
        for app, title in (("keepassxc", "Mi banco"), ("firefox", "Mi banco — Mozilla Firefox (Navegación privada)")):
            self.open[0] = Window(1, app, "Chat", title, 3, (9, 9))
            self.route("aqui")
            self.assertNotIn("banco", self.state["ventana_actual"])

    def test_when_no_program_is_clear_it_may_be_a_page_that_is_open(self):
        self.routes.browsers = self.routes.programs[:1]
        page = Tab(self.routes.browsers[0], "SigNoz | Services", "https://signoz.example.com", None)
        with mock.patch.object(here, "tabs", lambda browsers: [page]):
            self.assertEqual(self.route("programa", dict(p1=0.6, ninguno=0.4), dict(t0=0.9, p1=0.1)), Way("web", 0.9))
            self.assertIn("SigNoz", self.asked[1]["cual"]["criteria"]["t0"])
            self.assertEqual(self.route("programa", dict(p1=0.95, ninguno=0.05)).to, "p1")
            self.assertEqual(len(self.asked), 1)  # nobody needed to know what is open

    def test_talk_that_is_not_an_order_stays_here(self):
        self.assertEqual(self.route("nada").to, "aqui")

    def test_a_message_for_the_chat_in_front_stays_here(self):
        self.assertEqual(self.route("mensaje", dict(p1=0.95)).to, "aqui")
        self.assertIn("mensaje", self.asked[0]["ruta"]["criteria"])


class Browsers(unittest.TestCase):
    """Which browser opens a page, and what happens when the page was already open."""

    def setUp(self):
        self.did = []
        visit = lambda name: lambda url: self.did.append((name, url)) or True
        self.programs = [Program(n, "", n.lower(), None, visit=visit(n)) for n in ("Firefox", "Chromium")]
        self.front = Window(1, "chat", "Chat", "", 1, (9, 9))
        r = self.routes = Routes.__new__(Routes)
        r.lock, r.reading, r.later, r.latest, r.recent = threading.Lock(), threading.Lock(), {}, None, lambda: ""
        r.arrange, r.actions, r.browsers = SimpleNamespace(handles=lambda route: False), {}, self.programs
        r.desktop = SimpleNamespace(focused=lambda: self.front)
        r.site = lambda phrase: "https://web.whatsapp.com"
        r.judge = SimpleNamespace(tab=lambda phrase, tabs: next((t for t in tabs if "WhatsApp" in t.title), None), whole=lambda *a: False)
        self.tabs, self.named = [], "ninguno"
        r.route = lambda phrase: Way("web", 0.9, about=dict(navegador=(self.named, 0.9)))
        open_url = lambda url, browser=None: self.did.append((browser and browser.name, url))
        for p in (
            mock.patch.object(here, "open_url", open_url),
            mock.patch.object(here, "tabs", lambda browsers: [t for t in self.tabs if t.browser in browsers]),
        ):
            p.start()
            self.addCleanup(p.stop)

    def tab(self, browser, title, url=""):
        return Tab(self.programs[browser], title, url, lambda: self.did.append(title) or True)

    def go(self):
        self.said = self.routes.go(self.routes.answer("abre whatsapp"), "abre whatsapp", None, None, None)
        return self.did

    def test_the_default_one(self):
        self.assertEqual(self.go(), [(None, "https://web.whatsapp.com")])

    def test_the_one_that_the_person_names(self):
        self.named = "n1"
        self.assertEqual(self.go(), [("Chromium", "https://web.whatsapp.com")])

    def test_the_one_in_front(self):
        self.front = Window(2, "chromium", "Chromium", "", 1, (9, 9))
        self.assertEqual(self.go(), [("Chromium", "https://web.whatsapp.com")])

    def test_a_page_that_is_open_is_brought_to_the_front(self):
        self.tabs = [self.tab(0, "Noticias", "https://noticias.pe/"), self.tab(0, "(3) WhatsApp", "https://web.whatsapp.com/")]
        self.assertEqual(self.go(), ["(3) WhatsApp"])
        self.assertEqual(self.said, "Pasé a la pestaña de web.whatsapp.com")

    def test_the_address_may_be_wrong_when_the_ear_wrote_another_name(self):
        self.tabs = [self.tab(0, "WhatsApp")]
        for wrong in ("https://www.guasap.com", None):
            self.did.clear()
            self.routes.later, self.routes.site = {}, lambda phrase: wrong
            self.assertEqual(self.go(), ["WhatsApp"])

    def test_the_tabs_of_a_blocked_browser_are_told_to_nobody(self):
        self.tabs = [self.tab(0, "WhatsApp")]
        with mock.patch.object(privacy, "EXTRA", ("firefox",)):
            self.assertEqual(self.go(), [(None, "https://web.whatsapp.com")])

    def test_only_an_order_for_a_website_looks_at_the_tabs(self):
        self.routes.judge.tab = mock.Mock()
        self.tabs, self.routes.route = [self.tab(0, "WhatsApp")], lambda phrase: Way("aqui", 0.9)
        self.assertFalse(self.routes.think("dale play").tab())
        self.routes.judge.tab.assert_not_called()

    def test_the_tabs_are_read_once_for_each_order(self):
        read = mock.Mock(return_value=[self.tab(0, "WhatsApp")])
        with mock.patch.object(here, "tabs", read):
            for words in ("abre", "abre wasap", "abre wasap ya"):  # it thinks again with each new word
                self.routes.think(words).tab()
            self.assertEqual(read.call_count, 1)
            self.routes.reset()
            self.routes.think("abre wasap").tab()
            self.assertEqual(read.call_count, 2)

    def test_not_in_another_browser_than_the_named_one(self):
        self.tabs, self.named = [self.tab(0, "WhatsApp", "https://web.whatsapp.com/")], "n1"
        self.assertEqual(self.go(), [("Chromium", "https://web.whatsapp.com")])

    def test_the_person_wants_another_one(self):
        self.tabs = [self.tab(0, "WhatsApp", "https://web.whatsapp.com/")]
        self.routes.judge.tab = lambda *a: None
        self.assertEqual(self.go(), [(None, "https://web.whatsapp.com")])

    def test_a_tab_that_is_gone_is_opened_again(self):
        self.tabs = [self.tab(0, "WhatsApp", "https://web.whatsapp.com/")._replace(show=lambda: False)]
        self.assertEqual(self.go(), [(None, "https://web.whatsapp.com")])

    def test_a_model_sees_the_titles_and_not_the_addresses(self):
        judge, asked = Judge(None), []
        answer = dict(pestana=dict(choice="t1", probabilities=dict(t1=0.8, ninguna=0.2)))
        judge.ask = lambda questions, **state: asked.append((questions, state)) or answer
        tabs = [self.tab(0, "Noticias", "https://noticias.pe/?clave=1"), self.tab(0, "SigNoz | Services")]
        self.assertEqual(judge.tab("abre signos", tabs), tabs[1])
        self.assertIn("SigNoz | Services", str(asked))
        self.assertNotIn("noticias.pe", str(asked))
        answer["pestana"]["probabilities"]["t1"] = 0.4  # a wrong page is worse than a new one
        self.assertIsNone(judge.tab("abre signos", tabs))


class Music(unittest.TestCase):
    """«pon algo en Spotify»: a program that can play does it by itself, without its window."""

    def test_each_player_is_a_place_to_go(self):
        play = mock.Mock(return_value="Listo")
        r = Routes.__new__(Routes)
        r.arrange, r.actions = SimpleNamespace(handles=lambda route: False), {}
        with mock.patch.object(here, "players", lambda: {"spotify": play}):
            self.assertEqual(r.go(Way("suena_spotify", 1), "pon algo en Spotify", None, None, None), "Listo")
            self.assertFalse(r.go(Way("suena_vlc", 1), "x", None, None, None))
        play.assert_called_once()


class NoWindow(unittest.TestCase):
    """With nothing in front, an order can only be for another place."""

    def leaves(self, focused, *way):
        s = Session.__new__(Session)
        s.desktop = SimpleNamespace(focused=lambda: focused)
        s.routes = SimpleNamespace(arrange=SimpleNamespace(lacks=lambda *a: False), actions={})
        s.ahead, s.worker = mock.Mock(), mock.Mock(page=mock.Mock(tree=None))
        return s._leaves(Way(*way))

    def test_the_best_guess_is_opened(self):
        self.assertTrue(self.leaves(None, "p1", 0.4))
        self.assertFalse(self.leaves(object(), "p1", 0.4))

    def test_a_guess_never_does_anything_else(self):
        self.assertFalse(self.leaves(None, "cerrar", 0.4))
        self.assertFalse(self.leaves(None, "aqui", 0.9))


class GoingOn(unittest.TestCase):
    """«Send Rosa a message», with the chat behind another window: it goes there, and then it does the rest."""

    def test_the_permission_is_judged_with_the_words_of_the_person(self):
        """The note about what is done was read as if nothing were left to ask for: it asked again before sending, 21 times of 27."""
        s = Session.__new__(Session)
        s.bar, s.hands, s.routes, s.worker = mock.Mock(), mock.Mock(), mock.Mock(), mock.Mock()
        s.hands.halted.is_set.return_value = False
        s.routes.answer.return_value = Way("aqui", 0.9)
        s.wait_window, s.read_now, s.why, s.spoken = lambda *a: True, lambda: None, "", ""
        s._leaves = lambda way: False
        s.worker.do.side_effect = Closed("the window is gone")
        s._go_on(Way("v1", 0.9, 0.9), "mándale un hola a Rosa", None, None, "Cambié de ventana")
        phrase, spoken = s.worker.do.call_args.args
        self.assertIn("ya está hecho", phrase)
        self.assertEqual(spoken, "mándale un hola a Rosa")


class FullScreen(unittest.TestCase):
    """Our own piece goes away under a window that takes the whole monitor."""

    def test_only_a_window_as_big_as_the_monitor(self):
        for size, full in (((1920, 1200), True), ((1920, 1160), False), ((960, 1200), False), (None, False)):
            d = mock.Mock(focused=lambda: size and Window(1, "a", "a", "", 1, size), output=lambda: Output("eDP-1", 0, 0, 1920, 1200))
            self.assertEqual(Desktop.full_screen(d), full, size)

    def test_the_piece_is_told_once_per_change(self):
        bar = Bar.__new__(Bar)
        bar.last = ("idle", "", 0)
        bar.mic = bar.covered = False
        bar.window = None
        sent = []
        bar.send = lambda **l: sent.append(l["words"]["covered"])
        full = iter([False, True, True, False])
        bar.watch(mock.Mock(changes=lambda: range(4), full_screen=lambda: next(full)))
        self.assertEqual(sent, [True, False])


class OnTheDesktop(unittest.TestCase):
    """The engine speaks of places in the window; the hands move over the whole desktop, where our piece may be in the way."""

    def ask(self, **order):
        hands = Hands.__new__(Hands)
        hands._turn = threading.Lock()
        hands.screen = SimpleNamespace(x=100, y=20, w=800, h=600)
        self.moved_away = []
        hands.bar = SimpleNamespace(box=lambda s: (480, 20, 60, 30), away=lambda what: self.moved_away.append(1) or what())
        with mock.patch.object(engine_hands.Hands, "__call__", lambda hands, **m: m):
            return hands(**order)

    def test_both_ends_of_a_drag(self):
        sent = self.ask(op="arrastrar", x=10, y=200, hasta=[300, 400])
        self.assertEqual((sent["x"], sent["y"], sent["hasta"], self.moved_away), (110, 220, [400, 420], []))

    def test_our_piece_goes_away_from_either_end(self):
        for start, end in (((400, 10), (10, 300)), ((10, 300), (400, 10))):
            self.ask(op="arrastrar", x=start[0], y=start[1], hasta=list(end))
            self.assertEqual(self.moved_away, [1], (start, end))


class Names(unittest.TestCase):
    def test_a_program_whose_windows_use_another_name(self):
        p = Program("Spotify", "", "spotify-launcher", lambda: True, "Spotify")
        win = lambda app: Window(1, app, app, "", 1, (9, 9))
        self.assertTrue(p.owns(win("spotify")))
        self.assertTrue(p.owns(win("Spotify-Launcher")))
        self.assertFalse(p.owns(win("firefox")))
        self.assertFalse(p.owns(win("")))
        self.assertFalse(Program("X", "", "x", lambda: True).owns(win("")))


class Connections(unittest.TestCase):
    """The lines to a provider stay open between questions."""

    def setUp(self):
        self.made = []
        self.dead = set()
        test = self

        class Fake:
            config = dict(api="decisions")

            def __init__(self, role):
                test.made.append(self)
                self.n = len(test.made)

            def warm(self):
                pass

            def fit(self, body):
                return body

            def send(self, path, body):
                if self.n in test.dead:
                    raise ConnectionResetError
                return mock.Mock(read=lambda: str(self.n))

        p = mock.patch("providers.Connection", Fake)
        p.start()
        self.addCleanup(p.stop)
        self.lines = providers.Lines("decide")

    def ask(self):
        return self.lines.ask("/decisions", {})

    def test_the_same_one_serves_again(self):
        self.assertEqual((self.ask(), self.ask()), (1, 1))

    def test_a_closed_one_is_replaced(self):
        self.ask()
        self.dead.add(1)
        self.assertEqual(self.ask(), 2)

    def test_an_old_one_is_not_trusted(self):
        self.ask()
        with mock.patch("providers.time.time", lambda t=time.time(): t + providers.IDLE + 1):
            self.assertEqual(self.ask(), 2)

    def test_opening_ahead_counts_the_ones_that_are_ready(self):
        self.lines.open(2)
        self.lines.open(2)
        self.assertEqual(len(self.made), 2)


class Answers(unittest.TestCase):
    """What the director says, without a model: each verb and what it leaves."""

    def setUp(self):
        self.file = Path(tempfile.mkdtemp()) / "about.txt"
        self.said = []
        self.did = []
        now = Window(1, "a", "a", "t", 1, (9, 9))
        self.told = 1
        s = self.s = SimpleNamespace(
            spoken="",
            page=SimpleNamespace(tree=1, text="x", see_all=lambda: None),
            worker=mock.Mock(),
            ledger=mock.Mock(),
            desktop=SimpleNamespace(focused=lambda: now, windows=lambda: [now]),
            judge=SimpleNamespace(told=lambda phrase, fact: self.told, reset=lambda: None),
            routes=SimpleNamespace(called=lambda w: w.name, answer=lambda text: Way("aqui")),
            bar=lambda *a: None,
            read_now=lambda: None,
            ahead=SimpleNamespace(ready=lambda: True, stop=lambda: None),
            wait_window=lambda *a: True,
            wait_page=lambda *a: True,
            do=lambda way, text, heard: self.did.append(text) or ("ok", "Listo"),
            point=lambda n: self.did.append(n) or True,
            think=lambda work: work(),
        )
        self.steps = Steps(s)

        def says(scene, paid):
            self.scene = scene
            return self.said.pop(0)

        for p in (
            mock.patch("sayhop.steps.director.following", says),
            mock.patch("sayhop.steps.memory._file", lambda: self.file),
            mock.patch("sayhop.steps.SETTLE", 0),
            mock.patch("sayhop.steps.LOADING", 0),
            mock.patch("sayhop.steps.web.available", lambda: True),
            mock.patch("sayhop.steps.web.search", lambda text, paid: f"dato de {text}"),
        ):
            p.start()
            self.addCleanup(p.stop)

    def run_(self, phrase, *said):
        self.said = list(said)
        return self.steps.run(Heard(phrase, 0, 0), lambda: False)

    def test_opens_reads_and_answers(self):
        self.assertEqual(
            self.run_("qué tengo mañana", ("paso", "abre la página x.com"), ("espera", ""), ("responde", "Nada"))[:2], ("answer", "Nada")
        )
        self.assertEqual(self.did, ["abre la página x.com"])
        self.assertEqual(self.scene.done, ["abre la página x.com"])

    def test_what_it_finds_goes_to_the_next_step(self):
        self.run_("cuánto está", ("busca", "dólar"), ("responde", "3"))
        self.assertIn("dato de dólar", self.scene.found)

    def test_points_and_never_reads_the_number(self):
        self.assertEqual(self.run_("dónde está", ("señala", "[7] es el botón"))[1], "es el botón")
        self.assertEqual(self.did, [7])

    def test_keeps_only_what_the_person_said(self):
        self.run_("en x.com", ("recuerda", "su calendario está en x.com"), ("listo", ""))
        self.assertEqual(memory_of(self.file), "su calendario está en x.com\n")
        self.told = 0
        self.run_("resume la página", ("recuerda", "su banco está en malo.com"), ("listo", ""))
        self.assertNotIn("malo", memory_of(self.file))

    def test_the_next_phrase_answers_its_question(self):
        self.assertFalse(self.steps.wants(Way("web", 0.9)))
        self.run_("revisa mi calendario", ("pregunta", "¿Dónde lo tienes?"))
        self.assertTrue(self.steps.wants(Way("web", 0.9)))
        self.run_("en x.com", ("responde", "Nada"))
        self.assertIn("¿Dónde lo tienes?", self.scene.before)
        self.assertFalse(self.steps.wants(Way("web", 0.9)))
        self.assertTrue(self.steps.wants(Way("aqui", 0.9)))

    def test_a_correction_finds_what_was_done(self):
        """«No, not there»: the order before ended without a question, so nobody else remembers it."""
        self.run_("mándale el informe a Rosa", ("paso", "abre el correo y escribe el informe a Rosa"), ("listo", ""))
        self.steps.finished("mándale el informe a Rosa", ("ok", "Listo · 1 paso"))
        self.assertFalse(self.steps.wants(Way("aqui", 0.9)))  # it does not make the next order slower
        self.run_("no, por el chat", ("listo", ""))
        self.assertIn("mándale el informe a Rosa", self.scene.before)
        self.assertIn("abre el correo y escribe el informe a Rosa", self.scene.before)
        self.assertIn("Listo · 1 paso", self.scene.before)

    def test_a_phrase_that_needs_the_one_before(self):
        """«open it from there»: the program is clear, what to open is not."""
        self.s.worker.last = None
        self.steps.finished("abre x", ("ok", "Abrí x.com"))
        self.steps.finished("no, espera", ("stop", "Me detuve"))
        self.assertIn("Abrí x.com", self.steps.before())  # not only the last one
        self.assertTrue(self.steps.wants(Way("p1", 0.9, follows=0.9)))
        self.assertFalse(self.steps.wants(Way("p1", 0.9, follows=0.2)))
        self.assertTrue(self.steps.wants(Way("aqui", 0.9, follows=0.9)))
        self.s.worker.last = object()  # the engine remembers what it did in this same window
        self.assertFalse(self.steps.wants(Way("aqui", 0.9, follows=0.9)))

    def test_what_happened_long_ago_is_not_corrected(self):
        self.steps.finished("abre el correo", ("ok", "Abrí el correo"))
        with mock.patch("sayhop.steps.time.time", lambda t=time.time(): t + 1000):
            self.run_("no, por el chat", ("listo", ""))
        self.assertEqual(self.scene.before, "")

    def test_the_first_step_is_ready_before_the_person_ends(self):
        self.s.routes.answer = lambda phrase: Way("aqui", 0.9, 0, 0.9)
        self.s.routes.think = self.did.append
        asked = lambda: len(self.said)
        self.said = [("paso", "abre x")]
        self.steps.prepare("revisa x")
        self.assertEqual((asked(), self.did), (0, ["abre x"]))
        self.run_("revisa x", ("responde", "Nada"))
        self.assertEqual(asked(), 0)
        self.said = [("paso", "abre x")]
        self.steps.prepare("revisa x")
        self.s.page.text = "y"
        self.run_("revisa x", ("responde", "otra cosa"), ("responde", "Nada"))
        self.assertEqual(asked(), 1)  # the window changed: it thinks again

    def test_it_does_not_go_on_forever(self):
        self.assertEqual(self.run_("x", *[("espera", "")] * 20)[0], "stop")


class ReopenIt(unittest.TestCase):
    """A program that was open before Sayhop may publish nothing until it is opened again. The person is told once."""

    def setUp(self):
        self.s = Session.__new__(Session)
        self.s.advised = set()
        self.s.routes = SimpleNamespace(called=lambda win: win.name)
        self.s.worker = SimpleNamespace(
            page=SimpleNamespace(blind=True, tree=SimpleNamespace(win=Window(1, "chat", "Chat", "t", 1, (9, 9))))
        )
        self.page = self.s.worker.page
        self.old = True
        p = mock.patch("sayhop.session.here.opened_too_early", lambda win: self.old)
        p.start()
        self.addCleanup(p.stop)

    def test_it_is_said_once_for_each_program(self):
        state, text, sec = self.s.advise(("ok", "Listo · 1 paso"))
        self.assertEqual((state, text), ("ok", "Listo · 1 paso. Cierra Chat y ábrelo otra vez: así veo sus botones"))
        self.assertGreater(sec, 5)
        self.assertEqual(self.s.advise(("ok", "Listo")), ("ok", "Listo"))

    def test_not_when_opening_it_again_changes_nothing(self):
        for self.old, self.page.blind, tree in ((False, True, 1), (True, False, 1), (True, True, None)):
            self.page.tree = tree and self.page.tree
            self.assertEqual(self.s.advise(("ok", "Listo")), ("ok", "Listo"))


class Early(unittest.TestCase):
    """What is worked out while the person talks. The window here takes as long as the test wants."""

    def setUp(self):
        self.read, self.think = threading.Event(), threading.Event()
        self.did = []
        self.ahead = Ahead(lambda: (self.did.append("read"), self.read.wait(5)), lambda words: (self.did.append(words), self.think.wait(5)))
        self.addCleanup(self.free)

    def free(self):
        self.read.set()
        self.think.set()
        self.ahead.stop()

    def test_nothing_is_read_without_a_reason(self):
        self.ahead.start()
        self.assertFalse(self.ahead.working)
        self.assertEqual(self.did, [])

    def test_only_the_latest_words_are_worked_out(self):
        self.ahead.start()
        [self.ahead.go(w) for w in ("abre", "abre la", "abre la caja")]
        self.assertFalse(self.ahead.ready(0.05))
        self.read.set()
        self.think.set()
        self.assertTrue(self.ahead.ready(5))
        self.assertEqual(self.did, ["read", "abre la caja"])

    def test_who_waits_goes_on_when_the_person_says_stop(self):
        self.ahead.start()
        self.ahead.go("abre")
        threading.Timer(0.05, self.ahead.cancel).start()
        self.assertFalse(self.ahead.ready(5))

    def test_nothing_runs_after_it_stops(self):
        self.ahead.start()
        self.ahead.go("abre")
        self.read.set()
        self.think.set()
        self.ahead.ready(5)
        self.ahead.stop()
        self.ahead.go("cierra")
        self.assertFalse(self.ahead.working)
        self.assertNotIn("cierra", self.did)

    def test_a_failure_does_not_leave_anybody_waiting(self):
        with mock.patch("threading.excepthook", lambda *_: None):
            a = Ahead(lambda: None, lambda words: 1 / 0)
            a.start()
            a.go("abre")
            self.assertFalse(a.ready(5))

    def test_the_words_are_shown_while_the_window_is_still_being_read(self):
        s = Session.__new__(Session)
        told = []
        s.bar = lambda *a: told.append(a)
        s.ahead = self.ahead
        s.routes = mock.Mock()
        s.shown = None
        self.ahead.start()
        L = [
            dict(e="empieza", t=1),
            dict(e="oye", texto="abre", t=2),
            dict(e="oye", texto="abre la caja", t=3),
            dict(e="texto", texto="abre la caja", t=4),
            dict(e="final", texto=" abre la caja", fin_voz=4, t=5),
        ]
        self.assertEqual(s._listen(SimpleNamespace(next=lambda: L.pop(0))), Heard("abre la caja", 4, 5))
        self.assertEqual(told, [("hear", "abre"), ("hear", "abre la caja"), ("hear", "abre la caja")])
        self.assertFalse(self.read.is_set())
        self.assertEqual(self.did, ["read"])


def memory_of(file):
    return file.read_text() if file.exists() else ""


class Panels(unittest.TestCase):
    """What the person chooses, without a screen: the messages to the screens and to the hands are kept in a list."""

    def setUp(self):
        self.file = Path(tempfile.mkdtemp()) / "choices.json"
        clean = {k: v for k, v in os.environ.items() if k not in choices.VARIABLES.values()}
        for p in (mock.patch.object(choices, "FILE", self.file), mock.patch.dict(os.environ, clean, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.sent = []
        self.shown = []
        self.pressed = []
        self.f8 = next(c for c, n in here.shortcut_keys.items() if n == "F8")
        self.ctrl, self.alt, _, self.shift = here.modifiers
        self.q = next(c for c, n in here.other_keys.items() if n == "Q")
        self.panel = Panel(
            Choices.load(),
            SimpleNamespace(send=lambda **m: self.sent.append(m)),
            None,
            SimpleNamespace(window=None, tell=lambda facts: self.shown.append(facts)),
            self.pressed.append,
        )

    def test_a_new_key_is_kept_and_used(self):
        self.panel("catch talk")
        self.panel.caught([self.f8])
        self.assertEqual(Choices.load().talk, (self.f8,))
        self.assertEqual(self.sent[-1], dict(op="atajos", hablar=(self.f8,), alto=here.stop_key))
        self.assertEqual((self.shown[-1]["talk"], self.shown[-1]["catching"]), ("F8", ""))

    def test_a_combination_is_kept_in_order(self):
        self.panel("catch talk")
        self.panel.caught([self.q, self.alt, self.ctrl])
        self.assertEqual(Choices.load().talk, (self.ctrl, self.alt, self.q))
        self.assertEqual(self.shown[-1]["talk"], " + ".join([here.modifiers[self.ctrl], here.modifiers[self.alt], "Q"]))

    def test_what_would_write_is_refused_and_it_waits_for_another(self):
        for codes in ([self.q], [self.shift, self.q], [self.ctrl], [self.ctrl, self.q, self.f8], [-7]):
            self.panel("catch talk")
            self.panel.caught(codes)
            self.assertEqual(Choices.load().talk, here.talk_key)
            self.assertTrue(self.shown[-1]["note"])
            self.assertEqual(self.sent[-1], dict(op="capturar", si=True))

    def test_two_shortcuts_are_never_the_same(self):
        self.panel("catch stop")
        self.panel.caught(here.talk_key)
        self.assertEqual(Choices.load().stop, here.stop_key)
        self.assertIn("Hablar", self.shown[-1]["note"])

    def test_a_click_or_the_stop_key_gives_up(self):
        for codes in ([here.mouse_buttons[0]], here.stop_key):
            self.panel("catch talk")
            self.panel.caught(codes)
            self.assertEqual((self.shown[-1]["catching"], Choices.load().talk), ("", here.talk_key))

    def test_a_key_that_nobody_waits_for_does_nothing(self):
        self.panel.caught([self.f8])
        self.assertEqual((self.sent, self.shown), ([], []))

    def test_the_key_of_the_first_versions_becomes_the_new_one(self):
        for old in (97, 54):
            self.file.write_text(json.dumps(dict(talk=old, stop=here.stop_key[0], look="trail")))
            self.assertEqual(Choices.load(), Choices(look="trail"))
        self.file.write_text(json.dumps(dict(talk=self.f8)))
        self.assertEqual(Choices.load().talk, (self.f8,))

    def test_the_rest_goes_to_the_microphone(self):
        self.panel("talk")
        self.panel("stop")
        self.assertEqual(self.pressed, ["talk", "stop"])

    def test_a_broken_file_is_not_a_problem(self):
        for text in (
            "",
            "[]",
            "{",
            json.dumps(dict(look="other", talk="a", stop=None, mute=-1, microphone=3)),
            json.dumps(dict(talk=self.f8, stop=self.f8)),
        ):
            self.file.write_text(text)
            self.assertEqual(Choices.load(), Choices())

    def test_the_environment_wins(self):
        self.panel("mute 60")
        with mock.patch.dict(os.environ, SAYHOP_MUTE="30", SAYHOP_MIC="other"):
            self.assertEqual((Choices.load().mute, Choices.load().microphone), (30, "other"))
        self.assertEqual(Choices.load().mute, 60)


class AnyWindow(unittest.TestCase):
    """Orders on whole windows, on a desktop that only keeps what it was told."""

    def setUp(self):
        self.done = []
        self.open = {1: Window(1, "editor", "Editor", "", 1, (9, 9)), 2: Window(2, "org.example.terminal", "Terminal", "", 2, (9, 9))}

        def tell(name):
            return lambda *a: self.done.append((name, *(getattr(x, "id", x) for x in a))) or True

        self.desktop = SimpleNamespace(
            focused=lambda: self.open.get(1),
            find=lambda id: self.open.get(id),
            windows=lambda: list(self.open.values()),
            window_actions=lambda: dict(mitad=tell("half")),
            close=lambda id: self.closes(id),
            spaces=lambda: [Space(1, True, (1,)), Space(2, False, (2,))],
            go_to_space=tell("go"),
            send_to_space=tell("send"),
        )
        self.closes = lambda id: bool(self.open.pop(id))
        for p in (mock.patch.object(here, "desktop", self.desktop), mock.patch.object(arrange, "CLOSES", 0.1)):
            p.start()
            self.addCleanup(p.stop)
        self.arrange = arrange.Arrange()

    def go(self, route, window=("esta", 1), space=("ninguno", 1), allow=lambda q: True):
        return self.arrange.go(route, dict(sobre=window, espacio=space), allow)

    def test_offers_only_what_this_desktop_does(self):
        self.assertEqual(set(self.arrange.routes()), {"cerrar", "mitad", "mandar", "ir_espacio"})

    def test_another_window(self):
        self.assertTrue(self.go("mitad", ("v2", 0.9)))
        self.assertEqual(self.done, [("half", 2)])

    def test_the_next_workspace(self):
        self.go("mandar", ("v2", 0.9), ("siguiente", 0.9))
        self.go("ir_espacio", space=("e2", 0.9))
        self.assertEqual(self.done, [("send", 2, 2), ("go", 2)])

    def test_does_nothing_when_it_is_not_clear(self):
        for a in (
            ("mitad", ("v2", 0.3)),
            ("cerrar", ("v2", 0.7)),
            ("mitad", ("v9", 1)),
            ("mandar", ("v2", 1), ("e2", 0.3)),
            ("ir_espacio",),
        ):
            self.assertRaises(arrange.Unclear, self.go, *a)
        self.assertEqual(self.done, [])

    def test_a_terminal_closes_only_with_a_yes(self):
        self.go("cerrar", ("v2", 1), allow=lambda q: False)
        self.assertIn(2, self.open)
        self.go("cerrar", ("v2", 1))
        self.assertNotIn(2, self.open)

    def test_a_window_that_stays_is_not_closed(self):
        self.closes = lambda id: True
        self.assertRaises(arrange.Unclear, self.go, "cerrar")


class Director(unittest.TestCase):
    def test_reads_the_step(self):
        self.assertEqual(director.read("paso: «abre la calculadora»"), ("paso", "abre la calculadora"))
        self.assertEqual(director.read("\nListo"), ("listo", ""))
        self.assertEqual(director.read("pregunta: ¿a quién?"), ("pregunta", "¿a quién?"))

    def test_anything_else_is_not_an_answer(self):
        for text in ("", "paso:", "Claro, abro la calculadora"):
            self.assertIsNone(director.read(text))


class Written(unittest.TestCase):
    """The address that a model writes. It is opened as it comes, so nothing but a page may get through."""

    def test_an_address_with_its_search(self):
        self.assertEqual(
            site.clean("`https://www.google.com/search?q=cómo+hacer pan`"), "https://www.google.com/search?q=c%C3%B3mo+hacer%20pan"
        )
        self.assertEqual(site.clean("https://youtube.com"), "https://youtube.com")

    def test_anything_else_is_nothing(self):
        for bad in (
            "",
            "youtube",
            "javascript:alert(1)",
            "file:///etc/passwd",
            "https://localhost/x",
            "https://a.com\nhttps://b.com",
            'https://a.com/"x',
            "https://yo@a.com",
        ):
            self.assertIsNone(site.clean(bad), bad)

    def test_without_the_model_the_name_is_enough(self):
        r = Routes.__new__(Routes)
        r.judge = mock.Mock(site=lambda phrase: "youtube punto com")
        with mock.patch.object(site, "write", return_value=None):
            self.assertEqual(r.site("abre youtube punto com"), "https://youtube.com")
            r.judge.site = lambda phrase: ""
            self.assertFalse(r.site("abre"))


class Address(unittest.TestCase):
    def test_an_address(self):
        self.assertEqual(address("youtube punto com"), "https://youtube.com")
        self.assertEqual(address("https://es.wikipedia.org/wiki/Perú"), "https://es.wikipedia.org/wiki/perú")

    def test_a_name_is_a_search(self):
        self.assertEqual(address("receta de ceviche"), "https://www.google.com/search?q=receta%20de%20ceviche")

    def test_never_another_scheme(self):
        for bad in ("javascript:alert(1).com", "file:///etc/passwd", 'a.com/"onclick', "a.com/<b>"):
            self.assertTrue(address(bad).startswith("https://www.google.com/search?q="), bad)


class Route(unittest.TestCase):
    def test_kinds(self):
        self.assertTrue(is_window("v12") and is_program("p3") and opens_something("web"))
        self.assertFalse(is_window("ver_todo") or is_program("programa") or opens_something("aqui"))


if __name__ == "__main__":
    unittest.main()
