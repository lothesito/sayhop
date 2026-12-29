"""What the person reads, in their language. English is the source: each other language is one file in language/."""

import ast
import re
import string
import unittest
from pathlib import Path

import language
from engine import plan
from language import es, say
from sayhop import director

AGENT = Path(__file__).resolve().parents[2]
FOLDERS = ("sayhop", "engine", "platforms")
UI = AGENT.parent / "ui"


def said_in_the_code():
    """Every text that goes through `say`, with the place where it is. A text that is not written there cannot be checked, so it is not allowed."""
    for folder in FOLDERS:
        for file in sorted((AGENT / folder).rglob("*.py")):
            for node in ast.walk(ast.parse(file.read_text())):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "say":
                    yield f"{file.relative_to(AGENT)}:{node.lineno}", node.args[0]


def holes(text):
    return sum(field is not None for _, field, _, _ in string.Formatter().parse(text))


class Language(unittest.TestCase):
    def tearDown(self):
        language.use("en")

    def test_english_is_the_source(self):
        self.assertEqual(say("Closed {}", "Notes"), "Closed Notes")

    def test_another_language(self):
        language.use("es")
        self.assertEqual(say("Closed {}", "Notas"), "Cerré Notas")

    def test_a_region_is_the_same_language(self):
        for told in ("es_MX.UTF-8", "es-PE", "ES", "es"):
            language.use(told)
            self.assertEqual((language.code(), say("Done")), ("es", "Listo"), told)

    def test_a_language_without_texts_shows_english_and_is_still_heard(self):
        language.use("pt_BR.UTF-8")
        self.assertEqual((language.code(), say("Done")), ("pt", "Done"))

    def test_no_language_is_english(self):
        for told in ("", None, "C", "C.UTF-8", "POSIX"):
            language.use(told)
            self.assertEqual(language.code(), "en", told)

    def test_a_name_with_braces(self):
        self.assertEqual(say("Closed {}", "{x} {}"), "Closed {x} {}")


class Models(unittest.TestCase):
    """The questions to the models are in Spanish. They have to be told when the person speaks another language."""

    def setUp(self):
        self.addCleanup(language.use, "en")

    def test_they_are_told_the_language_of_the_person(self):
        language.use("en_US.UTF-8")
        said = str(director.Scene("open the clock")), plan.messages("m", "", "", "nada", "open the clock")[-1]["content"]
        for question in said:
            self.assertRegex(question, r"IDIOMA DE LA PERSONA: en\b")

    def test_in_the_language_of_the_questions_there_is_nothing_to_tell(self):
        language.use("es_MX.UTF-8")
        said = str(director.Scene("abre el reloj")), plan.messages("m", "", "", "nada", "abre el reloj")[-1]["content"]
        for question in said:
            self.assertNotIn("IDIOMA", question)


class Catalogue(unittest.TestCase):
    def test_every_text_has_its_translation_and_none_is_left_over(self):
        used = set()
        for place, text in said_in_the_code():
            for one in [text.body, text.orelse] if isinstance(text, ast.IfExp) else [text]:
                if isinstance(one, ast.Constant):
                    used.add(one.value)
                    self.assertIn(one.value, es.TEXTS, place)
        self.assertGreater(len(used), 60)
        self.assertEqual(sorted(set(es.TEXTS) - used - set(es.KEYS) - set(es.HANDS)), [], "nobody says these")

    def test_the_same_holes(self):
        for text, translated in es.TEXTS.items():
            self.assertEqual(holes(text), holes(translated), text)

    def test_what_the_hands_say(self):
        said = " ".join(f.read_text() for f in (AGENT.parent / "hands").rglob("*.go"))
        self.assertEqual([text for text in es.HANDS if f'"{text}"' not in said], [])

    def test_the_names_of_the_keys(self):
        every = " ".join((AGENT / "platforms" / system / "__init__.py").read_text() for system in ("linux", "mac"))
        self.assertEqual([key for key in es.KEYS if f'"{key}"' not in every], [])

    def test_the_screen_too(self):
        """ui/words.blood holds the words of the screens, in the same way."""
        catalogue = set(re.findall(r'^\s*"([^"]+)" => "', (UI / "words.blood").read_text(), re.M))
        used = {t for f in UI.glob("*.blood") for t in re.findall(r'\bsay\(s, "([^"]+)"\)', f.read_text())}
        self.assertEqual((sorted(used - catalogue), sorted(catalogue - used)), ([], []), "(without translation, nobody says it)")
        self.assertGreater(len(used), 20)

    def test_the_command_too(self):
        """scripts/words.sh holds what the command says in the terminal."""
        root = AGENT.parent
        words = (root / "scripts" / "words.sh").read_text()
        catalogue = dict(re.findall(r'^\s*"([^"]+)"\) echo "([^"]+)"', words, re.M))
        files = [root / "sayhop", *(f for f in (root / "scripts").glob("*.sh") if f.name != "words.sh")]
        used = {t for f in files for t in re.findall(r'\b(?:say|lack) "([^"$]+)"', f.read_text())}
        self.assertEqual((sorted(used - set(catalogue)), sorted(set(catalogue) - used)), ([], []), "(without translation, nobody says it)")
        self.assertGreater(len(used), 15)
        for text, translated in catalogue.items():
            self.assertEqual(text.count("%s"), translated.count("%s"), text)


if __name__ == "__main__":
    unittest.main()
