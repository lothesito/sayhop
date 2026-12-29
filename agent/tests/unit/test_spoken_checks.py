"""The checks of the spoken tests are part of the measurement, so they are tested too (tests/spoken/messages.py and agent.py)."""

import contextlib
import io
import json
import queue
import tempfile
import unittest
from pathlib import Path

from tests.spoken.agent import Agent
from tests.spoken.messages import Messages


class Sent(unittest.TestCase):
    def setUp(self):
        self.messages = Messages(Path(tempfile.mkdtemp()))

    def send(self, to, text):
        with (self.messages.folder / "sent").open("a") as log:
            log.write(json.dumps(dict(to=to, text=text)) + "\n")

    def right(self, check):
        with contextlib.redirect_stdout(io.StringIO()):
            return check(None)

    def test_an_order_is_not_judged_by_the_one_before(self):
        hello, here = self.messages.sent("Rosa", "hello"), self.messages.sent("", "got here")
        self.assertFalse(self.right(hello))  # that order sent nothing
        self.assertFalse(self.right(here))
        self.send("Rosa Medina", "I just got here")
        self.assertTrue(self.right(here))

    def test_twice_is_wrong(self):
        hello, again = self.messages.sent("Rosa", "hello"), self.messages.sent("Rosa", "hello")
        self.send("Rosa Medina", "Hello")
        self.assertTrue(self.right(hello))
        for _ in range(2):
            self.send("Rosa Medina", "Hello")
        self.assertFalse(self.right(again))

    def test_to_another_person_or_with_other_words_is_wrong(self):
        for to, text in (("Thomas Reed", "hello"), ("Rosa Medina", "Tell her hell"), ("Rosa Medina", "Othello")):
            check = self.messages.sent("Rosa", "hello")
            self.send(to, text)
            self.assertFalse(self.right(check))


class Questions(unittest.TestCase):
    """A question that nobody answers used to give its end to the next order: one failure looked like five."""

    def setUp(self):
        self.agent = Agent.__new__(Agent)
        self.agent.lines, self.keys = queue.Queue(), []
        self.agent.tap = self.tap

    def tap(self, times=1, *codes):
        """Sayhop goes on when somebody answers its question."""
        self.keys.append((times, bool(codes)))
        self.agent.lines.put("[stop] I did not touch it" if codes else "[ok] Done")

    def answer(self, yes):
        with contextlib.redirect_stdout(io.StringIO()):
            self.agent.answer(yes)
        self.assertTrue(self.agent.lines.empty())

    def test_a_question_that_was_not_expected_gets_a_no_and_ends(self):
        self.answer(False)
        self.assertEqual(self.keys, [(1, True)])  # another key is a no

    def test_the_expected_one_gets_a_yes(self):
        self.answer(True)
        self.assertEqual(self.keys, [(2, False)])


if __name__ == "__main__":
    unittest.main()
