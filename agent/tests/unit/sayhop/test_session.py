"""One order, from its words to what the person is told."""

import unittest
from types import SimpleNamespace
from unittest import mock

from platforms.base import Window
from sayhop.routes import Way
from sayhop.session import Closed, Session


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


class ReopenIt(unittest.TestCase):
    """A program that was open before Sayhop may publish nothing until it is opened again. The person is told once."""

    def setUp(self):
        self.s = Session.__new__(Session)
        self.s.advised = set()
        self.s.routes = SimpleNamespace(named=lambda win: win.name)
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
        self.assertEqual((state, text), ("ok", "Listo · 1 paso. If you restart Chat, I will be faster next time"))
        self.assertGreater(sec, 5)
        self.assertEqual(self.s.advise(("ok", "Listo")), ("ok", "Listo"))

    def test_never_after_an_answer_or_a_failure(self):
        for told in (("answer", "Rosa dice que el jueves", 9), ("stop", "No pude", 5)):
            self.assertEqual(self.s.advise(told), told)
        self.assertIn("restart", self.s.advise(("ok", "Listo"))[1])  # it was not said yet

    def test_not_when_opening_it_again_changes_nothing(self):
        for self.old, self.page.blind, tree in ((False, True, 1), (True, False, 1), (True, True, None)):
            self.page.tree = tree and self.page.tree
            self.assertEqual(self.s.advise(("ok", "Listo")), ("ok", "Listo"))


if __name__ == "__main__":
    unittest.main()
