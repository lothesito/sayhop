"""Windows that are read from their picture, and what changed in one."""

import unittest
from unittest import mock

from engine import popup, sight
from engine.changes import PIECE, difference, in_small, in_text, without_piece
from engine.live import fits
from engine.order import DONE
from engine.tree import BUTTON
from PIL import Image, ImageDraw
from platforms import here
from platforms.base import NotPublished

from .case import Case, button
from .window import blue


class AtSight(Case):
    """A program that publishes nothing: there is only its picture."""

    def blind(self, does=None, **sight):
        target = button("Fotos", 300, 200, does=does)
        target.on.add("checked")  # drawn in blue
        self.window(target, picks=[("Fotos", 0.95), ("terminado", 0.9, 0.95)], sight=dict(esta=0.9, basta=0.9, peligro=0) | sight)
        listed = mock.Mock(side_effect=lambda *a, **k: [(BUTTON, "Fotos", 350, 215)])
        for patch in (mock.patch.object(here, "frame", side_effect=NotPublished), mock.patch("engine.live.eyes.look", listed)):
            patch.start()
            self.addCleanup(patch.stop)
        return listed

    def test_one_click_needs_no_list(self):
        listed = self.blind()
        self.assertEqual((self.do("abre fotos"), self.did, self.script.pictures), (DONE, [("Fotos", 1)], 2))
        self.assertFalse(listed.called)

    def test_what_is_not_clear_goes_to_the_list(self):
        for doubt in (dict(esta=0.1), dict(basta=0.1), dict(peligro=0.9)):
            with self.subTest(doubt):
                listed = self.blind(**doubt)
                self.assertEqual((self.do("abre fotos"), self.did, self.script.pictures), (DONE, [("Fotos", 1)], 1))
                self.assertTrue(listed.called)

    def test_the_picture_stays_here_until_an_order_needs_it(self):
        listed = self.blind()
        self.worker.open()
        self.worker.prepare("abre google", here=False)
        self.assertEqual((self.script.pictures, listed.called), (0, False))

    def test_it_looks_while_the_person_talks(self):
        self.blind()
        self.worker.open()
        self.worker.prepare("abre fotos", here=True)
        self.assertEqual((self.script.pictures, self.did), (2, []))
        self.assertEqual((self.worker.do("Abre Fotos.").end, self.did, self.script.pictures), (DONE, [("Fotos", 1)], 2))

    def test_it_looks_again_if_the_window_changed(self):
        self.blind()
        self.worker.open()
        self.worker.prepare("abre fotos", here=True)
        self.desk.root.kids[0].place = (500, 420, 100, 30)
        self.assertEqual((self.worker.do("abre fotos").end, self.did, self.script.pictures), (DONE, [("Fotos", 1)], 4))

    def test_the_list_does_not_wait_for_the_end_of_the_phrase(self):
        listed = self.blind(basta=0.1)
        self.worker.open()
        self.worker.prepare("abre fotos", here=True)
        self.assertTrue(listed.called)
        self.assertEqual((self.worker.do("abre fotos").end, self.did, self.script.pictures), (DONE, [("Fotos", 1)], 1))

    def test_it_says_when_nothing_happened(self):
        self.blind(does=lambda control: None)
        self.assertIn("nothing changed", self.do("abre fotos"))
        self.assertEqual(self.did, [("Fotos", 1)])

    def test_the_pointer_jumps_over_the_menu_that_it_may_have_opened(self):
        """On its way to the next entry it would cross the one beside it, and open another menu."""
        self.blind()
        [self.do("abre fotos") for _ in range(2)]
        clicks = [call.kwargs for call in self.worker.hands.call_args_list if call.kwargs["op"] == "clic"]
        self.assertEqual([click.get("salta", False) for click in clicks], [False, True])

    def test_a_small_button_of_a_wide_window(self):
        """Jev lands a little beside it: a small part of the picture, which in a wide window is the next button. The closer look corrects it."""

        def answer(path, body):
            seen = blue(body)
            beside = seen | dict(box={side: v + 0.015 for side, v in seen["box"].items()})
            return dict(answers={id: dict(noul=float(id != "peligro")) for id in body["questions"]} | dict(donde=beside))

        for x, y in ((3, 2), (900, 500), (1780, 1070), (611, 333)):
            image = Image.new("RGB", (3616, 2176), "white")
            ImageDraw.Draw(image).rectangle([2 * x, 2 * y, 2 * x + 48, 2 * y + 32], fill="blue")
            with self.subTest(at=(x, y)), mock.patch("providers.lines", lambda role: mock.Mock(ask=answer)):
                a, b = sight.find("abre fotos", image, 1808, lambda answer: None)
                self.assertTrue(x < a < x + 24 and y < b < y + 16, (a, b))


class WhereTheMenuIs(unittest.TestCase):
    """Wayland does not tell a program where its menu ended. The corner is at the pointer, unless it does not fit."""

    SIZE, ROWS = (200, 300), [(30 * i, 30) for i in range(10)]
    ROOM = 1000, 600  # until the edges of the monitor, on a window of 800 × 600

    def menu(self, at, really, left=None):
        picture = Image.new("L", (800, 600))
        x, y = really
        for top, height in self.ROWS:
            for start, end in ((20, 70), (165, 190)):  # its name and its keys
                ImageDraw.Draw(picture).rectangle([x + start, y + top + 10, x + end, y + top + height - 10], fill=255)

        def changed(left, top, width, height):
            return bool(picture.crop((int(left), int(top), int(left + width), int(top + height))).getbbox())

        return popup.corner(self.SIZE, self.ROWS, at, (800, 600), self.ROOM, changed, left)

    def test_it_fits(self):
        self.assertEqual(self.menu((100, 100), (0, 0)), (100, 100), "without looking at the picture")

    def test_it_does_not_fit(self):
        for at, really in (
            ((100, 500), (100, 200)),  # turned up
            ((100, 400), (100, 300)),  # moved up
            ((700, 100), (500, 100)),  # turned to the left
            ((700, 100), (600, 100)),  # moved, to stay on its window
            ((700, 100), (700, 100)),  # or out of its window
            ((760, 100), (600, 100)),  # with the end of each row where another place would have its start
            ((700, 500), (500, 200)),
        ):
            x, y = self.menu(at, really)
            self.assertEqual(y, really[1], (at, really))
            self.assertLess(abs(x - really[0]), 50, (at, really))  # the entries are touched in their middle

    def test_a_submenu_is_beside_its_entry(self):
        self.assertEqual(self.menu((500, 100), (0, 0), left=300), (500, 100))
        self.assertEqual(self.menu((700, 100), (300, 100), left=500), (300, 100), "to the other side of the menu that opened it")


class Changes(unittest.TestCase):
    def setUp(self):
        self.a = Image.new("RGB", (800, 600), "white")
        self.b = self.a.copy()

    def test_in_words(self):
        self.assertEqual(in_text("[1] botón «Más»\nGraves 3", "[1] botón «Más»\nGraves 4"), "cambió: Graves 3 → Graves 4")
        self.assertEqual(in_text("[1] fila: Ana\nx", "x"), "desapareció fila: Ana")

    def test_equal(self):
        self.assertEqual(difference(self.a, self.b, 800, 600)[:2], (0, None))

    def test_where(self):
        ImageDraw.Draw(self.b).rectangle([200, 150, 399, 299], fill="black")
        share, (x, y, w, h), _ = difference(self.a, self.b, 800, 600)
        self.assertAlmostEqual(share, 1 / 16, delta=0.01)
        self.assertTrue(x <= 200 and y <= 150 and x + w >= 400 and y + h >= 300 and w < 260 and h < 210)

    def test_our_piece_is_not_a_change(self):
        for image, box in ((self.a, (300, 0, 120, 60)), (self.b, (250, 0, 300, 60))):
            image.info[PIECE] = box
            x, y, w, h = box
            ImageDraw.Draw(image).rectangle([x, y, x + w, y + h], fill=0)
        self.assertGreater(difference(self.a, self.b, 800, 600)[0], 0)
        self.assertEqual(difference(*without_piece(self.a, self.b, 800), 800, 600)[0], 0)
        ImageDraw.Draw(self.b).rectangle([200, 300, 399, 399], fill="black")
        self.assertGreater(difference(*without_piece(self.a, self.b, 800), 800, 600)[0], 0.03)

    def test_behind_the_toolbar_is_hidden(self):
        page = 0, 88, 616, 728
        for box, seen in (
            ((16, 45, 42, 37), False),
            ((16, 97, 42, 37), True),
            ((494, 700, 42, 37), False),
            ((0, 88, 616, 2000), True),
        ):  # the last one is a row bigger than the page
            self.assertEqual(fits(box, page), seen, box)

    def test_one_digit_is_a_change(self):
        ImageDraw.Draw(self.b).text((600, 40), "7", fill="black")
        self.assertTrue(in_small(self.a, self.b, 800, 100, 400))
        self.assertFalse(in_small(self.a, self.b, 800, 600, 45), "next to the click it may be only the button")

    def test_a_text_cursor_is_not(self):
        ImageDraw.Draw(self.b).line([600, 40, 600, 58], fill="black")
        self.assertFalse(in_small(self.a, self.b, 800, 100, 400))


if __name__ == "__main__":
    unittest.main()
