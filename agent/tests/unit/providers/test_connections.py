"""The lines to a provider stay open between questions."""

import time
import unittest
from unittest import mock

import providers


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


if __name__ == "__main__":
    unittest.main()
