"""The other tests ask the same in each language. No screen, no models: only their questions."""

import ast
import unittest
from pathlib import Path

from tests import voices
from tests.models.cases import FOLDER, LANGUAGES, load
from tests.spoken import phrases

SPOKEN = Path(phrases.__file__).parent
WORDS = {
    "say",
    "also",
    "address",
    "of",
    "button",
    "written",
    "before",
    "name",
    "seen",
    "about",
    "found",
    "done",
    "windows",
    "has",
    "shows",
    "does",
    "never",
}
EXPECTED = ("to", "then", "asked", "pick", "next", "browser", "tab", "follows", "few")


def by_id(language, name):
    found = load(language, name)
    found = found["cases"] if name == "window" else found
    assert len({case["id"] for case in found}) == len(found), f"two cases of {name} have the same id"
    return {case["id"]: case for case in found}


class Models(unittest.TestCase):
    names = sorted(file.stem for file in (FOLDER / "en").glob("*.json") if file.stem != "world")

    def test_every_question_is_in_every_language(self):
        for language in LANGUAGES:
            for name in self.names:
                with self.subTest(language, group=name):
                    self.assertEqual(list(by_id(language, name)), list(by_id("en", name)))

    def test_with_the_same_right_answer(self):
        for language in LANGUAGES:
            for name in self.names:
                english = by_id("en", name)
                for case in by_id(language, name).values():
                    same = english[case["id"]]
                    with self.subTest(language, group=name, id=case["id"]):
                        self.assertEqual({k: case.get(k) for k in EXPECTED}, {k: same.get(k) for k in EXPECTED})
                        self.assertEqual(set(case) - {"also"}, set(same) - {"also"})
                        self.assertLessEqual(set(case) - {"id"} - set(EXPECTED), WORDS, "a field that nobody reads")

    def test_on_the_same_computer(self):
        for language in LANGUAGES:
            mine, english = load(language, "world"), load("en", "world")
            for part in english:
                self.assertEqual(sorted(mine[part]), sorted(english[part]), f"{language}: {part}")


class Spoken(unittest.TestCase):
    def test_every_phrase_has_its_translation_and_none_is_left_over(self):
        used = set()
        for file in ("cases.py", "desk.py"):
            tree = ast.parse((SPOKEN / file).read_text())
            used |= {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        known = {**phrases.ORDERS, **phrases.SHOWN}
        self.assertEqual([text for text in known if text not in used], [])

    def test_every_voice_is_there(self):
        missing = {f"{language}: {phrase}" for phrase, language in voices.needed() if not voices.path_of(phrase, language).exists()}
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
