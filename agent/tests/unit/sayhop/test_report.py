"""How an order ended, in a few words for the person."""

import unittest

from engine.order import Order, Step
from sayhop.report import report


def end(how, *failures):
    return report(Order("x", end=how, steps=[Step("a step", failed) for failed in failures]))


class Report(unittest.TestCase):
    def test_counts_only_what_was_done(self):
        self.assertEqual(end("listo", "", "falló", ""), ("ok", "Done · 2 steps"))
        self.assertEqual(end("listo", ""), ("ok", "Done · 1 step"))

    def test_nothing_to_do(self):
        self.assertEqual(end("listo"), ("ok", "It was already like that"))

    def test_says_what_is_missing(self):
        self.assertEqual(end("no está: el botón Enviar")[1], "I do not see it here: el botón Enviar")

    def test_asks_with_the_words_of_the_question(self):
        self.assertEqual(end("pregunta: ¿cuál de los dos?")[1], "¿cuál de los dos?")

    def test_a_failure_says_so(self):
        self.assertEqual(end("no cambia")[1], "I could not: no cambia")
        self.assertEqual(end("error: another window came to the front")[1], "I could not: another window came to the front")


if __name__ == "__main__":
    unittest.main()
