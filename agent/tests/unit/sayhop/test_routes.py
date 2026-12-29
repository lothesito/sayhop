"""Where an order goes, from what the models answer."""

import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from platforms import here
from platforms.base import Program, Tab, Window
from sayhop.routes import Routes, Way, is_program, is_window, opens_something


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
        r.desktop = SimpleNamespace(
            windows=lambda: self.open,
            focused=lambda: self.open[0],
            opener=lambda w: None,
            find=lambda id: next(w for w in self.open if w.id == id),
        )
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

    def test_when_several_serve_the_one_that_was_clear_wins(self):
        """«Open the text editor and write Invoices», with seven editors and the names of two folders: nobody has many votes in the last question,
        and «none» has more than any of them. Together they have most of them, and only one was clear among the names."""
        first = dict(p0=0.8, p1=0.15, v3=0.05)
        self.assertEqual(self.route("programa", first, dict(p0=0.15, p1=0.25, v3=0.25, ninguno=0.35)), Way("p0", 0.9))
        self.assertEqual(self.route("programa", first, dict(p0=0.05, p1=0.6, ninguno=0.35)).to, "p1")

    def test_what_no_program_serves_is_a_website(self):
        first = dict(p0=0.4, p1=0.3, ninguno=0.3)
        self.assertEqual(self.route("programa", first, dict(p0=0.25, p1=0.2, ninguno=0.55)).to, "web")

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


class Names(unittest.TestCase):
    def test_a_program_whose_windows_use_another_name(self):
        p = Program("Spotify", "", "spotify-launcher", lambda: True, "Spotify")
        win = lambda app: Window(1, app, app, "", 1, (9, 9))
        self.assertTrue(p.owns(win("spotify")))
        self.assertTrue(p.owns(win("Spotify-Launcher")))
        self.assertFalse(p.owns(win("firefox")))
        self.assertFalse(p.owns(win("")))
        self.assertFalse(Program("X", "", "x", lambda: True).owns(win("")))


class Route(unittest.TestCase):
    def test_kinds(self):
        self.assertTrue(is_window("v12") and is_program("p3") and opens_something("web"))
        self.assertFalse(is_window("ver_todo") or is_program("programa") or opens_something("aqui"))


if __name__ == "__main__":
    unittest.main()
