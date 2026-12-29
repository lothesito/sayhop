"""What the person chooses, and how it is kept."""

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import language
from platforms import here
from sayhop import choices
from sayhop.choices import Choices
from sayhop.panel import Panel


class Panels(unittest.TestCase):
    """What the person chooses, without a screen: the messages to the screens and to the hands are kept in a list."""

    def setUp(self):
        self.file = Path(tempfile.mkdtemp()) / "choices.json"
        clean = {k: v for k, v in os.environ.items() if k not in choices.VARIABLES.values()}
        for p in (mock.patch.object(choices, "FILE", self.file), mock.patch.dict(os.environ, clean, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.sent = []
        self.shown = []
        self.pressed = []
        self.heard = []
        self.addCleanup(language.use, "en")
        self.f8 = next(c for c, n in here.shortcut_keys.items() if n == "F8")
        self.ctrl, self.alt, _, self.shift = here.modifiers
        self.q = next(c for c, n in here.other_keys.items() if n == "Q")
        self.panel = Panel(
            Choices.load(),
            SimpleNamespace(send=lambda **m: self.sent.append(m)),
            SimpleNamespace(
                ear=SimpleNamespace(speak=lambda: self.heard.append(language.code()), use=self.heard.append, open=False),
                microphone=self.heard.append,
            ),
            SimpleNamespace(window=None, tell=lambda facts: self.shown.append(facts)),
            self.pressed.append,
        )

    def test_a_new_key_is_kept_and_used(self):
        self.panel("catch talk")
        self.panel.caught([self.f8])
        self.assertEqual(Choices.load().talk, (self.f8,))
        self.assertEqual(self.sent[-1], dict(op="atajos", hablar=(self.f8,), alto=here.stop_key))
        self.assertEqual((self.shown[-1]["talk"], self.shown[-1]["catching"]), ("F8", ""))

    def test_a_combination_is_kept_in_order(self):
        self.panel("catch talk")
        self.panel.caught([self.q, self.alt, self.ctrl])
        self.assertEqual(Choices.load().talk, (self.ctrl, self.alt, self.q))
        self.assertEqual(self.shown[-1]["talk"], " + ".join([here.modifiers[self.ctrl], here.modifiers[self.alt], "Q"]))

    def test_what_would_write_is_refused_and_it_waits_for_another(self):
        for codes in ([self.q], [self.shift, self.q], [self.ctrl], [self.ctrl, self.q, self.f8], [-7]):
            self.panel("catch talk")
            self.panel.caught(codes)
            self.assertEqual(Choices.load().talk, here.talk_key)
            self.assertTrue(self.shown[-1]["note"])
            self.assertEqual(self.sent[-1], dict(op="capturar", si=True))

    def test_two_shortcuts_are_never_the_same(self):
        self.panel("catch stop")
        self.panel.caught(here.talk_key)
        self.assertEqual(Choices.load().stop, here.stop_key)
        self.assertIn("Talk", self.shown[-1]["note"])

    def test_a_click_or_the_stop_key_gives_up(self):
        for codes in ([here.mouse_buttons[0]], here.stop_key):
            self.panel("catch talk")
            self.panel.caught(codes)
            self.assertEqual((self.shown[-1]["catching"], Choices.load().talk), ("", here.talk_key))

    def test_a_key_that_nobody_waits_for_does_nothing(self):
        self.panel.caught([self.f8])
        self.assertEqual((self.sent, self.shown), ([], []))

    def test_the_key_of_the_first_versions_becomes_the_new_one(self):
        for old in (97, 54):
            self.file.write_text(json.dumps(dict(talk=old, stop=here.stop_key[0], look="trail")))
            self.assertEqual(Choices.load(), Choices(look="trail"))
        self.file.write_text(json.dumps(dict(talk=self.f8)))
        self.assertEqual(Choices.load().talk, (self.f8,))

    def test_the_language_changes_at_once_on_screen_and_in_the_ear(self):
        self.panel("language es")
        self.assertEqual((self.shown[-1]["language"], self.shown[-1]["chosen"], self.heard), ("es", "es", ["es"]))
        self.assertIn("Espacio", self.shown[-1]["talk"])
        self.assertEqual(Choices.load().language, "es")

    def test_with_the_microphone_open_it_opens_again(self):
        """The ear changes between one time that it is open and the next."""
        self.panel.session.ear.open = True
        self.panel("language es")
        self.assertEqual(self.heard, ["es", False, True])
        self.panel("mic 0")
        self.assertEqual(self.heard[3:], ["", False, True])

    def test_without_a_choice_it_is_the_language_of_the_system(self):
        self.panel("language es")
        with mock.patch.object(type(here), "language", lambda self: "pt_BR.UTF-8"):
            self.panel("language system")
            self.assertEqual((self.shown[-1]["language"], self.shown[-1]["chosen"], self.heard[-1]), ("pt", "", "pt"))
        self.assertEqual(Choices.load().language, "")

    def test_the_shape_of_the_window_is_kept(self):
        """One of the three, and it is seen at once. Another word changes nothing."""
        self.assertEqual(self.panel.facts()["shape"], "sentence")
        self.panel("shape world")
        self.assertEqual((self.shown[-1]["shape"], Choices.load().shape), ("world", "world"))
        self.panel("shape round")
        self.assertEqual(Choices.load().shape, "world")

    def test_the_words_of_the_screens_are_the_same(self):
        """What a screen sends and what is kept are the same words."""
        ui = Path(__file__).parents[4] / "ui"
        for name, words in (("look", choices.LOOKS), ("shape", choices.SHAPES)):
            line = next(x for x in (ui / f"{name}.blood").read_text().splitlines() if f"fn {name}_word" in x)
            self.assertEqual(tuple(re.findall(r'=> "(\w+)"', line)), words)

    def test_the_rest_goes_to_the_microphone(self):
        self.panel("talk")
        self.panel("stop")
        self.assertEqual(self.pressed, ["talk", "stop"])

    def test_a_broken_file_is_not_a_problem(self):
        for text in (
            "",
            "[]",
            "{",
            json.dumps(dict(look="other", shape="round", talk="a", stop=None, mute=-1, microphone=3, language="xx")),
            json.dumps(dict(talk=self.f8, stop=self.f8)),
        ):
            self.file.write_text(text)
            self.assertEqual(Choices.load(), Choices())

    def test_the_environment_wins(self):
        self.panel("mute 60")
        with mock.patch.dict(os.environ, SAYHOP_MUTE="30", SAYHOP_MIC="other"):
            self.assertEqual((Choices.load().mute, Choices.load().microphone), (30, "other"))
        self.assertEqual(Choices.load().mute, 60)


if __name__ == "__main__":
    unittest.main()
