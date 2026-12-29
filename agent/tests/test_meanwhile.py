"""What is said while an order is being done, and how fast that order is left. No screen, no models and no key."""

import json
import queue
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from engine.hands import Hands
from engine.patience import Stopped, unless
from engine.plan import _Race
from sayhop import __main__ as app
from sayhop.ear import Ear, Phrase
from sayhop.judge import Judge
from sayhop.meanwhile import CHANGE, TALK, THEN, Meanwhile
from sayhop.session import LEFT, Session
from sayhop.steps import STOPPED, Steps


class WhileItWorks(unittest.TestCase):
    """Another order leaves this one, something more waits, and talk is forgotten."""

    def setUp(self):
        self.says, self.asked, self.left = {}, [], []

        def judge(words, doing):
            self.asked.append((words, doing))
            what = self.says[words]
            if isinstance(what, Exception):
                raise what
            return what

        self.m = Meanwhile(judge, self.left.append)
        self.m.begin("abre la calculadora")

    def hear(self, words, what):
        self.says[words] = what
        phrase = Phrase()
        self.m.ended(phrase, words)
        return phrase

    def test_talk_is_forgotten(self):
        self.assertFalse(self.hear("Pásame la sal.", TALK).wanted())
        self.assertEqual(self.left, [])

    def test_something_more_waits(self):
        self.assertTrue(self.hear("Y suma siete más ocho.", THEN).wanted())
        self.assertEqual((self.left, self.asked), ([], [("Y suma siete más ocho.", "abre la calculadora")]))

    def test_another_order_leaves_this_one_and_what_waited(self):
        before = self.hear("Y suma siete más ocho.", THEN)
        self.assertTrue(before.wanted())
        self.assertTrue(self.hear("Abre Hades.", CHANGE).wanted())
        self.assertEqual(self.left, ["Abre Hades."])
        self.assertFalse(before.wanted(), "it was for the order that was left")

    def test_what_comes_after_another_order_still_waits(self):
        other = self.hear("Abre Hades.", CHANGE)
        other.wanted()
        after = self.hear("Y ponlo en pantalla completa.", THEN)
        self.assertTrue(other.wanted() and after.wanted())

    def test_nobody_answers(self):
        with mock.patch("builtins.print"):
            self.assertTrue(self.hear("Abre Hades.", OSError("no network")).wanted(), "an order is never lost for that")
        self.assertEqual(self.left, [])

    def test_the_order_ended_while_it_was_being_judged(self):
        go = threading.Event()
        self.m.judge = lambda words, doing: go.wait(5) and CHANGE
        phrase = self.hear("Abre Hades.", CHANGE)
        self.m.end()
        self.m.begin("abre Spotify")
        go.set()
        self.assertTrue(phrase.wanted())
        self.assertEqual(self.left, [], "that was said about the order before")

    def test_with_nothing_to_do_every_phrase_is_an_order(self):
        self.m.end()
        self.assertTrue(self.hear("Pásame la sal.", TALK).wanted())
        self.assertEqual(self.asked, [])

    def test_what_was_thought_at_the_pause_is_not_asked_again(self):
        self.says["abre Hades"] = CHANGE
        self.m.think("abre Hades")
        self.assertTrue(self.hear("Abre Hades.", CHANGE).wanted())
        self.assertEqual(len(self.asked), 1)

    def test_stop_forgets_everything_that_waits(self):
        waits = self.hear("Y suma siete más ocho.", THEN)
        self.assertTrue(waits.wanted())
        self.m.forget()
        self.assertFalse(waits.wanted())


class Verdict(unittest.TestCase):
    """A doubt waits: it does not leave an order half done, and it is not lost."""

    def test_only_what_is_clear(self):
        for votes, what in (
            (dict(cambia=0.9, sigue=0.1, nada=0), CHANGE),
            (dict(cambia=0.45, sigue=0.35, nada=0.2), THEN),
            (dict(cambia=0.1, sigue=0.8, nada=0.1), THEN),
            (dict(cambia=0.05, sigue=0.05, nada=0.9), TALK),
            (dict(cambia=0.4, sigue=0.1, nada=0.5), THEN),
        ):
            judge = Judge(mock.Mock())
            judge.ask = lambda questions, **state: {k: dict(choice=max(votes, key=votes.get), probabilities=votes) for k in questions}
            self.assertEqual(judge.meanwhile("x", "y"), what, votes)


class Phrases(unittest.TestCase):
    """The ear gives each phrase apart, so that one can be forgotten without touching the others."""

    def read(self, *events):
        ear, self.woke, self.ended = Ear.__new__(Ear), [], []
        ear.network = lambda there: None
        ear._held = queue.Queue()
        ear.process = SimpleNamespace(stdout=[json.dumps(m) for m in events])
        ear._read(lambda words: None, lambda phrase, words, cut: self.ended.append((phrase, words, cut)), self.woke.append)
        return ear

    def test_two_phrases_in_a_row(self):
        two = [
            m
            for words in ("abre Hades", "pásame la sal")
            for m in (dict(e="empieza", abierto=True, t=1), dict(e="texto", texto=words), dict(e="final", texto=words, t=2, fin_voz=1))
        ]
        self.read(*two)
        *phrases, last = self.woke
        self.assertEqual(last, "deaf")
        self.assertEqual(
            [[p.next().get("texto") for _ in range(3)] for p in phrases], [[None, w, w] for w in ("abre Hades", "pásame la sal")]
        )
        self.assertEqual(self.ended, [(phrases[0], "abre Hades", False), (phrases[1], "pásame la sal", False)])

    def test_the_key_ended_it(self):
        self.read(dict(e="empieza", abierto=True, t=1), dict(e="final", texto="abre Hades", t=2, fin_voz=1, por="corte"))
        self.assertTrue(self.ended[0][2])

    def test_a_tap_of_the_key_is_not_an_order(self):
        ear = self.read(
            dict(e="empieza", t=1),
            dict(e="final", texto="", cancelado=True),
            dict(e="empieza", t=2),
            dict(e="final", texto="abre Hades", t=3, fin_voz=2),
        )
        self.assertEqual(self.woke, ["deaf"], "the key wakes it by itself")
        self.assertEqual(ear.held().next()["t"], 2)

    def test_nobody_waits_for_an_ear_that_is_gone(self):
        self.assertEqual(self.read().held().next()["e"], "final")


class Serve(unittest.TestCase):
    def test_a_forgotten_phrase_is_not_an_order(self):
        talk, order, orders, done = Phrase(), Phrase(), queue.Queue(), []
        talk.drop()
        [orders.put(x) for x in (talk, order, "key", "deaf")]
        session = SimpleNamespace(order=done.append, busy=False, asking=False)
        with self.assertRaises(SystemExit):
            app.serve(session, SimpleNamespace(orders=orders), None)
        self.assertEqual(done, [order, None])


class LeaveIt(unittest.TestCase):
    """The session: what the person sees when the order changes."""

    def setUp(self):
        self.told = []
        s = self.s = Session.__new__(Session)
        s.bar = lambda *a: self.told.append(a)
        s.hands = Hands.__new__(Hands)
        s.hands.halted, s.hands.person, s.hands.when, s.hands.send = threading.Event(), threading.Event(), 0, lambda **m: None
        s.ahead, s.judge, s.routes, s.steps = mock.Mock(), mock.Mock(), mock.Mock(), mock.Mock()
        s.steps.wants.return_value = False
        s.ear = SimpleNamespace(live=True)
        s.busy = s.asking = False
        s.warmed = time.time()
        s.meanwhile = Meanwhile(s.judge.meanwhile, s.leave)
        s.advise = lambda told: told

    def phrase(self, words):
        p = Phrase()
        [p.put(m) for m in (dict(e="empieza", t=1), dict(e="final", texto=words, t=3, fin_voz=2))]
        return p

    def test_the_new_order_is_on_screen_and_not_that_it_stopped(self):
        self.s.judge.meanwhile.return_value = CHANGE

        def do(way, words, heard):
            self.s.heard_all(Phrase(), "Abre Hades.", False)
            self.assertTrue(self.s.hands.halted.wait(2))
            return STOPPED

        self.s.do = do
        self.s.order(self.phrase("abre la calculadora"))
        self.assertEqual(self.told[-1], ("work", "Abre Hades."))
        self.s.steps.finished.assert_called_once_with("abre la calculadora", LEFT)

    def test_the_next_order_starts_clean(self):
        self.test_the_new_order_is_on_screen_and_not_that_it_stopped()

        def do(way, words, heard):
            self.assertFalse(self.s.hands.person.is_set(), "it would not wait for any window")
            return "ok", "Abrí Hades"

        self.s.do = do
        self.s.order(self.phrase("Abre Hades."))
        self.assertEqual(self.told[-1], ("ok", "Abrí Hades"))

    def test_stop_also_forgets_what_waited(self):
        self.s.judge.meanwhile.return_value = THEN
        waits = Phrase()

        def do(way, words, heard):
            self.s.heard_all(waits, "Y suma siete más ocho.", False)
            self.assertTrue(waits.wanted())
            self.s._at_pause("para")
            return STOPPED

        self.s.do = do
        self.s.order(self.phrase("abre la calculadora"))
        self.assertFalse(waits.wanted())
        self.assertEqual(self.told[-1], STOPPED)

    def test_the_answer_to_a_question_is_not_judged(self):
        def do(way, words, heard):
            self.s.asking = True
            self.s._at_pause("sí, dale")
            self.s.asking = False
            yes = Phrase()
            self.s.heard_all(yes, "Sí, dale.", False)
            self.assertTrue(yes.wanted())
            return "stop", "No lo toqué"

        self.s.do = do
        self.s.order(self.phrase("manda el mensaje"))
        self.s.judge.meanwhile.assert_not_called()

    def test_the_key_is_always_for_the_computer(self):
        self.s.judge.meanwhile.return_value = TALK

        def do(way, words, heard):
            p = Phrase()
            self.s.heard_all(p, "Hola, ¿cómo estás?", True)
            self.assertTrue(p.wanted())
            return "ok", "Listo"

        self.s.do = do
        self.s.order(self.phrase("abre la calculadora"))
        self.s.judge.meanwhile.assert_not_called()


class Fast(unittest.TestCase):
    """An order that is left does not wait for a model."""

    def quick(self, what):
        began = time.time()
        result = what()
        self.assertLess(time.time() - began, 0.5)
        return result

    def test_unless(self):
        stop = threading.Event()
        self.assertEqual(unless(stop.is_set, lambda: 7), 7)
        with self.assertRaises(ZeroDivisionError):
            unless(stop.is_set, lambda: 1 / 0)
        threading.Timer(0.05, stop.set).start()
        with self.assertRaises(Stopped):
            self.quick(lambda: unless(stop.is_set, lambda: time.sleep(3)))

    def test_the_planner(self):
        stop = threading.Event()
        race = _Race(mock.Mock(), stop.is_set)
        race.enter("plan", lambda: iter([time.sleep(3)]))
        threading.Timer(0.05, stop.set).start()
        self.assertEqual(self.quick(lambda: list(race.winner(lambda: None))), [])

    def test_the_director(self):
        stop = threading.Event()
        s = mock.Mock()
        s.think = lambda work: unless(stop.is_set, work)
        s.page.tree = None
        s.desktop.focused.return_value = None
        s.desktop.windows.return_value = []
        with mock.patch("sayhop.steps.director.following", lambda *_: time.sleep(3)), mock.patch("sayhop.steps.memory.read", lambda: ""):
            threading.Timer(0.05, stop.set).start()
            self.assertEqual(self.quick(lambda: Steps(s).run(SimpleNamespace(text="x"), stop.is_set)), STOPPED)

    def test_the_next_step_does_not_forget_that_it_was_left(self):
        hands = Hands.__new__(Hands)
        hands.person, hands.halted = threading.Event(), threading.Event()
        hands.person.set()
        hands.again()
        self.assertFalse(hands.person.is_set(), "a touch of the mouse only stops the step before")
        hands.halted.set()
        hands.again()
        self.assertTrue(hands.person.is_set())


if __name__ == "__main__":
    unittest.main()
