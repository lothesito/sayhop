"""The parts that decide without a screen, a model or a microphone.   python3 -m unittest tests.test_logic"""
import unittest

from PIL import Image, ImageDraw

from platforms import here
from sayhop.live import PIECE, difference, fits, small_change, without_piece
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
