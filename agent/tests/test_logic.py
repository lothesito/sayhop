"""The parts that decide without a screen, a model or a microphone.   python3 -m unittest tests.test_logic"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from PIL import Image, ImageDraw

from platforms import here
from sayhop import choices
from sayhop.choices import Choices
from sayhop.live import PIECE, difference, fits, small_change, without_piece
from sayhop.panel import Panel
from sayhop.privacy import is_private
from sayhop.report import report
from sayhop.routes import address, is_program, is_window, opens_something


def end(fin, *states): return report(dict(fin=fin, pasos=[dict(estado=s) for s in states]))


class Report(unittest.TestCase):
    def test_counts_only_what_was_done(self): self.assertEqual(end("listo", "ok", "falló", "ok"), ("ok", "Listo · 2 pasos")); self.assertEqual(end("listo", "ok"), ("ok", "Listo · 1 paso"))
    def test_nothing_to_do(self): self.assertEqual(end("listo"), ("ok", "Ya estaba así"))
    def test_says_what_is_missing(self): self.assertEqual(end("no está: el botón Enviar")[1], "No veo aquí: el botón Enviar")
    def test_asks_with_the_words_of_the_question(self): self.assertEqual(end("pregunta: ¿cuál de los dos?")[1], "¿cuál de los dos?")
    def test_a_failure_says_so(self): self.assertEqual(end("no cambia")[1], "No pude: no cambia")


class Panels(unittest.TestCase):
    """What the person chooses, without a screen: the messages to the screens and to the hands are kept in a list."""
    def setUp(self):
        self.file = Path(tempfile.mkdtemp()) / "choices.json"; clean = {k: v for k, v in os.environ.items() if k not in choices.VARIABLES.values()}
        for p in (mock.patch.object(choices, "FILE", self.file), mock.patch.dict(os.environ, clean, clear=True)): p.start(); self.addCleanup(p.stop)
        self.sent = []; self.shown = []; self.pressed = []; self.f8 = next(c for c, n in here.shortcut_keys.items() if n == "F8")
        self.panel = Panel(Choices.load(), SimpleNamespace(enviar=lambda **m: self.sent.append(m)), None, SimpleNamespace(window=None, tell=lambda facts: self.shown.append(facts)), self.pressed.append)
    def test_a_new_key_is_kept_and_used(self):
        self.panel("catch talk"); self.panel.caught(self.f8); self.assertEqual(Choices.load().talk, self.f8); self.assertEqual(self.sent[-1], dict(op="atajos", hablar=self.f8, alto=here.stop_key)); self.assertEqual((self.shown[-1]["talk"], self.shown[-1]["catching"]), ("F8", ""))
    def test_a_key_that_writes_is_refused_and_it_waits_for_another(self):
        self.panel("catch talk"); self.panel.caught(-7); self.assertEqual(Choices.load().talk, here.talk_key); self.assertTrue(self.shown[-1]["note"]); self.assertEqual(self.sent[-1], dict(op="capturar", si=True))
    def test_two_shortcuts_never_share_a_key(self): self.panel("catch stop"); self.panel.caught(here.talk_key); self.assertEqual(Choices.load().stop, here.stop_key); self.assertIn("Hablar", self.shown[-1]["note"])
    def test_a_click_or_the_stop_key_gives_up(self):
        for code in (here.mouse_buttons[0], here.stop_key): self.panel("catch talk"); self.panel.caught(code); self.assertEqual((self.shown[-1]["catching"], Choices.load().talk), ("", here.talk_key))
    def test_a_key_that_nobody_waits_for_does_nothing(self): self.panel.caught(self.f8); self.assertEqual((self.sent, self.shown), ([], []))
    def test_the_rest_goes_to_the_microphone(self): self.panel("talk"); self.panel("stop"); self.assertEqual(self.pressed, ["talk", "stop"])
    def test_a_broken_file_is_not_a_problem(self):
        for text in ("", "[]", "{", json.dumps(dict(look="other", talk="a", stop=None, mute=-1, microphone=3)), json.dumps(dict(talk=self.f8, stop=self.f8))): self.file.write_text(text); self.assertEqual(Choices.load(), Choices())
    def test_the_environment_wins(self):
        self.panel("mute 60")
        with mock.patch.dict(os.environ, SAYHOP_MUTE="30", SAYHOP_MIC="other"): self.assertEqual((Choices.load().mute, Choices.load().microphone), (30, "other"))
        self.assertEqual(Choices.load().mute, 60)


class Address(unittest.TestCase):
    def test_an_address(self): self.assertEqual(address("youtube punto com"), "https://youtube.com"); self.assertEqual(address("https://es.wikipedia.org/wiki/Perú"), "https://es.wikipedia.org/wiki/perú")
    def test_a_name_is_a_search(self): self.assertEqual(address("receta de ceviche"), "https://www.google.com/search?q=receta%20de%20ceviche")
    def test_never_another_scheme(self):
        for bad in ("javascript:alert(1).com", "file:///etc/passwd", 'a.com/"onclick', "a.com/<b>"): self.assertTrue(address(bad).startswith("https://www.google.com/search?q="), bad)


class Route(unittest.TestCase):
    def test_kinds(self): self.assertTrue(is_window("v12") and is_program("p3") and opens_something("web")); self.assertFalse(is_window("ver_todo") or is_program("programa") or opens_something("aqui"))


class Private(unittest.TestCase):
    def test_terminals_and_password_managers(self):
        for app in (*here.private_apps, "com.1Password.app"): self.assertTrue(is_private(app), app)
    def test_the_rest(self):
        for app in ("org.kde.kcalc", "firefox", "com.apple.TextEdit", "", None): self.assertFalse(is_private(app), app)


class Difference(unittest.TestCase):
    def setUp(self): self.a = Image.new("RGB", (800, 600), "white"); self.b = self.a.copy()
    def test_equal(self): self.assertEqual(difference(self.a, self.b, 800, 600)[:2], (0, None))
    def test_where(self):
        ImageDraw.Draw(self.b).rectangle([200, 150, 399, 299], fill="black"); share, (x, y, w, h), _ = difference(self.a, self.b, 800, 600)
        self.assertAlmostEqual(share, 1 / 16, delta=.01); self.assertTrue(x <= 200 and y <= 150 and x + w >= 400 and y + h >= 300 and w < 260 and h < 210)
    def test_our_piece_is_not_a_change(self):
        for im, box in ((self.a, (300, 0, 120, 60)), (self.b, (250, 0, 300, 60))): im.info[PIECE] = box; x, y, w, h = box; ImageDraw.Draw(im).rectangle([x, y, x + w, y + h], fill=0)
        self.assertGreater(difference(self.a, self.b, 800, 600)[0], 0); self.assertEqual(difference(*without_piece(self.a, self.b, 800), 800, 600)[0], 0)
        ImageDraw.Draw(self.b).rectangle([200, 300, 399, 399], fill="black"); self.assertGreater(difference(*without_piece(self.a, self.b, 800), 800, 600)[0], .03)
    def test_behind_the_toolbar_is_hidden(self):
        page = (0, 88, 616, 728)
        self.assertFalse(fits((16, 45, 42, 37), page)); self.assertTrue(fits((16, 97, 42, 37), page)); self.assertFalse(fits((494, 700, 42, 37), page)); self.assertTrue(fits((0, 88, 616, 2000), page), "a row bigger than the page")
    def test_one_digit_is_a_change(self):
        ImageDraw.Draw(self.b).text((600, 40), "7", fill="black"); self.assertTrue(small_change(self.a, self.b, 800, 100, 400)); self.assertFalse(small_change(self.a, self.b, 800, 600, 45), "next to the click it may be only the button")
    def test_a_text_cursor_is_not(self): ImageDraw.Draw(self.b).line([600, 40, 600, 58], fill="black"); self.assertFalse(small_change(self.a, self.b, 800, 100, 400))


if __name__ == "__main__": unittest.main()
