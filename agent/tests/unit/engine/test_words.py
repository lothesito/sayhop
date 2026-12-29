"""What is known without asking a model."""

import unittest

from engine import choose
from engine.privacy import is_hidden, is_private
from engine.words import forbidden, is_stop
from platforms import here


class Words(unittest.TestCase):
    def test_what_is_forbidden(self):
        self.assertTrue(forbidden("escríbelo pero no lo envíes"))
        self.assertFalse(forbidden("envíalo"))

    def test_stop(self):
        for phrase, stop in (
            ("para", True),
            ("¡Para!", True),
            ("¡Alto, alto!", True),
            ("Detente…", True),
            ("para mañana pon sol", False),
            ("¿Para qué sirve?", False),
        ):
            self.assertEqual(is_stop(phrase), stop, phrase)


class Quotes(unittest.TestCase):
    def test_the_quotes_of_the_transcription_do_not_get_into_the_text(self):
        """With straight quotes, the model that copies the text left a bar at the end of it."""
        self.assertEqual(choose.with_other_quotes('Mándale un "hola". A Rosa, y un "chau"'), "Mándale un «hola». A Rosa, y un «chau»")
        self.assertEqual(choose.with_other_quotes('mide 15"'), "mide 15")


class Private(unittest.TestCase):
    def test_terminals_and_password_managers(self):
        for app in (*here.private_apps, "com.1Password.app"):
            self.assertTrue(is_private(app), app)

    def test_private_browsing(self):
        for title in (
            "Mi banco — Mozilla Firefox (Navegación privada)",
            "My bank - Chromium (Incognito)",
            "Mi banco - Google Chrome (Incógnito)",
        ):
            self.assertTrue(is_hidden(title), title)
        for title in ("Recibidos - Gmail — Mozilla Firefox", "", None):
            self.assertFalse(is_hidden(title), title)

    def test_the_rest(self):
        for app in ("org.kde.kcalc", "firefox", "com.apple.TextEdit", "", None):
            self.assertFalse(is_private(app), app)


if __name__ == "__main__":
    unittest.main()
