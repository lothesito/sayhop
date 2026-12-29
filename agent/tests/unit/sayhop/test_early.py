"""What is worked out while the person is still talking."""

import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from sayhop.ahead import Ahead
from sayhop.ear import Heard
from sayhop.routes import Routes, Thought, Way
from sayhop.session import Session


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


if __name__ == "__main__":
    unittest.main()
