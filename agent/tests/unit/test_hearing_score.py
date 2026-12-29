"""How the trial of the ear counts the words that it writes badly (tests/models/hearing.py)."""

import unittest

from tests.models.hearing import words, wrong


class Score(unittest.TestCase):
    def test_accents_capitals_and_dots_do_not_count(self):
        self.assertEqual(wrong(words("Abre la calculadora, por favor."), words("abre la calculadora por favor")), 0)
        self.assertEqual(wrong(words("Ciérralo"), words("cierralo")), 0)

    def test_each_word_that_is_missing_too_many_or_another_counts_once(self):
        said = words("open the clock")
        for heard, misses in (("open clock", 1), ("open the the clock", 1), ("open the block", 1), ("", 3), ("so open a block", 3)):
            self.assertEqual(wrong(said, words(heard)), misses, heard)


if __name__ == "__main__":
    unittest.main()
