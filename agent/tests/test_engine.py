"""The engine on a window that only exists here (window.py).   python3 -m unittest tests.test_engine"""

import json
import threading
import unittest
from unittest import mock

from PIL import Image, ImageDraw

from engine import choose, plan
from engine.changes import PIECE, difference, in_small, in_text, without_piece
from engine.ledger import Ledger
from engine.live import fits
from engine.looks import Looks
from engine.order import DENIED, DONE, IGNORED, STOPPED, Order
from engine.page import Piece
from engine.privacy import is_private
from engine.screen import Screen
from engine.touch import addition, in_one_line
from engine.words import forbidden, is_stop
from engine.worker import Worker
from platforms import here

from .window import Control, Screenful, Script


def button(name, x=10, y=100, **more):
    return Control("button", name, (x, y, 100, 30), **more)


def field(name, text="", y=200):
    return Control("entry", name, (10, y, 300, 26), text=text)


def says(label):
    return lambda control: setattr(label, "name", f"{control.name}: listo")


class Case(unittest.TestCase):
    """A window with some controls, and a label at the bottom where the buttons say that they were touched."""

    def window(self, *controls, **script):
        """`picks`, `plans`, `risky` and `fields`: see Script. `asked_for` is what the judge says of a risky button; `yes`, the person."""
        self.answers = {k: script.pop(k, False) for k in ("asked_for", "yes")}
        self.label = Control("label", "", (10, 560, 300, 24))
        middle = Control("static", "Ventana de prueba", (300, 330, 300, 24))  # without a text in its middle, the engine reads the picture
        self.desk = Screenful(*controls, middle, self.label)
        self.script = Script(**script)
        self.asks = []
        for control in controls:
            control.does = control.does or says(self.label)
        for patch in (
            mock.patch.object(here, "desktop", self.desk),
            mock.patch.object(here, "frame", self.desk.frame),
            mock.patch("providers.lines", self.script),
            mock.patch("builtins.print"),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        hands = mock.Mock(side_effect=self.desk.hands, person=self.desk.person)
        judge = mock.Mock(asked_for=lambda *a: self.answers["asked_for"], opens=lambda *a: True, replaces=lambda *a: False)
        ledger = Ledger()
        self.worker = Worker(
            Screen(),
            hands,
            Looks(ledger),
            Piece(lambda screen: (0, 0, 0, 0), lambda: True),
            judge,
            lambda name: self.asks.append(name) or self.answers["yes"],
            ledger,
        )

    def do(self, phrase):
        self.worker.open()
        self.order = self.worker.do(phrase)
        return self.order.end

    @property
    def did(self):
        return self.desk.did


class Jev(Case):
    """One element after another."""

    def test_one_click(self):
        self.window(button("Guardar"), button("Volver", 200), picks=[("Guardar", 0.9), ("terminado", 0.9, 0.9)])
        self.assertEqual((self.do("guárdalo"), self.did, self.order.done), (DONE, [("Guardar", 1)], 1))
        self.assertGreater(self.order.usd, 0)

    def test_talk_that_is_not_for_the_computer(self):
        self.window(button("Guardar"), picks=[("no_es_para_mi", 0.95)])
        self.assertEqual((self.do("ya voy, mi amor"), self.did), (IGNORED, []))

    def test_writes_what_the_person_said(self):
        self.window(field("Nombre"), picks=[("Nombre", 0.9), ("terminado", 0.9, 0.9)], fields={"Nombre": "Ana Pérez"})
        self.assertEqual((self.do("de nombre pon Ana Pérez"), self.did), (DONE, [("Nombre", "Ana Pérez")]))

    def test_the_first_step_that_was_worked_out_early_is_used(self):
        self.window(button("Guardar"), picks=[("Guardar", 0.9), ("terminado", 0.9, 0.9)])
        self.worker.open()
        self.worker.prepare("guárdalo")
        self.assertTrue(self.worker.names_element())
        self.assertEqual(len(self.script.picks), 1)
        self.assertEqual((self.worker.do("Guárdalo.").end, self.did), (DONE, [("Guardar", 1)]))

    def test_the_person_takes_over(self):
        def moves_the_mouse(control):
            self.label.name = "listo"
            self.desk.person.set()

        self.window(button("Guardar", does=moves_the_mouse), button("Volver", 200), picks=[("Guardar", 0.9), ("Volver", 0.95)])
        self.assertEqual((self.do("guarda y vuelve"), self.did), (STOPPED, [("Guardar", 1)]))


class Planner(Case):
    """What Jev is not sure about."""

    def test_a_doubt_goes_to_the_planner(self):
        self.window(
            button("Guardar"),
            button("Volver", 200),
            picks=[("Guardar", 0.4)],
            plans=["clic [Guardar] «Guardar»\nclic [Volver] «Volver»\nlisto"],
        )
        self.assertEqual((self.do("guarda y vuelve"), self.did), (DONE, [("Guardar", 1), ("Volver", 1)]))

    def test_a_counter_is_not_for_jev(self):
        self.window(button("Más"), picks=[("Más", 0.95)], plans=["clic [Más] «Más» x3\nlisto"])
        self.assertEqual((self.do("súbelo tres veces"), self.did), (DONE, [("Más", 1)] * 3))

    def test_a_number_in_words_does_not_go_in_a_date(self):
        self.window(field("Fecha"), picks=[("Fecha", 0.95)], fields={"Fecha": "tres de mayo"}, plans=["escribe [Fecha] «03/05»\nlisto"])
        self.assertEqual((self.do("de fecha pon tres de mayo"), self.did), (DONE, [("Fecha", "03/05")]))

    def test_the_name_and_the_number_must_agree(self):
        self.window(
            button("Guardar"), button("Eliminar", 200), picks=[("Guardar", 0.4)], plans=["clic [Eliminar] «Guardar»\nlisto", "listo"]
        )
        self.assertEqual((self.do("guárdalo"), self.did), (DONE, []))
        self.assertIn("no es «Guardar», es «Eliminar»", self.script.asked[1])

    def test_it_knows_what_was_done_for_the_phrases_before(self):
        self.window(
            button("Jazz"),
            button("Rock", 200),
            picks=[("Jazz", 0.9), ("terminado", 0.9, 0.9), ("Rock", 0.4)],
            plans=["clic [Rock] «Rock»\nlisto"],
        )
        self.do("pon jazz")
        self.assertEqual((self.do("no, el otro"), self.did), (DONE, [("Jazz", 1), ("Rock", 1)]))
        self.assertIn("PIDIÓ ANTES: pon jazz\nYA HECHO: clic en «Jazz»", self.script.asked[0])

    def test_it_does_not_go_on_forever(self):
        self.window(button("Guardar"), picks=[("Guardar", 0.4)], plans=["mira"] * 9)
        self.assertTrue(self.do("guárdalo").startswith("pregunta:"))


class Danger(Case):
    """What sends, pays or deletes."""

    def send(self, **answers):
        self.window(button("Enviar"), picks=[("Enviar", 0.95)], risky=("Enviar",), **answers)
        return self.do("escribe hola")

    def test_the_person_did_not_ask_for_it(self):
        self.assertEqual((self.send(), self.did, self.asks, self.order.asked), (DENIED, [], ["Enviar"], "Enviar"))

    def test_the_person_says_yes(self):
        self.assertEqual((self.send(yes=True), self.did, self.asks), (DONE, [("Enviar", 1)], ["Enviar"]))

    def test_the_phrase_asked_for_it(self):
        self.assertEqual((self.send(asked_for=True), self.did, self.asks), (DONE, [("Enviar", 1)], []))

    def test_never_what_the_person_forbade(self):
        self.window(button("Enviar"), picks=[("Enviar", 0.95)], plans=["clic [Enviar] «Enviar»\nlisto", "listo"], asked_for=True)
        self.assertEqual((self.do("escríbelo pero no lo envíes"), self.did), (DONE, []))


class Covered(Case):
    """A window over the one that the person is talking about."""

    def test_it_is_closed_once_and_with_one_click(self):
        shut = Control("button", "Ahora no", (300, 290, 90, 30), does=lambda c: self.desk.root.kids.remove(notice))
        notice = Control("dialog", "", (0, 0, 800, 600), Control("static", "¿Quieres avisos?", (300, 250, 200, 20)), shut)
        self.window(Control("list item", "Factura", (10, 100, 300, 30)), picks=[("Factura", 0.95), ("terminado", 0.9, 0.9)])
        self.desk.root.kids.append(notice)
        self.assertEqual((self.do("abre la factura"), self.did), (DONE, [("Ahora no", 1), ("Factura", 2)]))  # only the file needs two


class Orders(unittest.TestCase):
    def test_the_next_one_remembers(self):
        first = Order("pon jazz", notes=["a"])
        second = first.next("no, el otro")
        second.notes.append("b")
        self.assertEqual((second.before, second.earlier, second.next("ese").told), ("pon jazz", ["a"], ["a", "b"]))

    def test_only_what_was_done_counts(self):
        order = Order("x")
        order.step("a").failed = "no"
        order.step("b")
        self.assertEqual(order.done, 1)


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


class Plan(unittest.TestCase):
    """The lines of a plan, while they arrive in pieces."""

    def lines(self, text, size=7):
        events = [
            b"data: " + json.dumps(dict(choices=[dict(delta=dict(content=text[i : i + size]))])).encode() for i in range(0, len(text), size)
        ]
        return list(plan.split_lines(events, lambda answer: None))

    def test_one_action_per_line(self):
        self.assertEqual(self.lines("clic [2] «+» x3\n\nlisto\n"), ["clic [2] «+» x3", "", "listo"])

    def test_a_text_may_have_several_lines(self):
        self.assertEqual(self.lines("escribe [1] «pan\n15»\nclic [4] «Más»\nlisto"), ["escribe [1] «pan\n15»", "clic [4] «Más»", "listo"])

    def test_a_text_that_never_ends_is_still_read(self):
        self.assertEqual(self.lines("escribe [1] «pan\nlisto"), ["escribe [1] «pan\nlisto"])

    def test_what_a_line_means(self):
        for line, action in (
            ("clic [2] «+» x3", ("clic", 2, "+", 3)),
            ("- escribe [1] «pan»", ("escribe", 1, "pan", 1)),
            ("no está: el botón", ("no está", 0, "el botón", 1)),
            ("claro, lo hago", None),
        ):
            self.assertEqual(plan.read(line), action, line)


class AsData(unittest.TestCase):
    """The text of the window, for Jev."""

    def test_what_it_says_of_each_element(self):
        found, loose = choose.as_data(
            "# Radio\n[1] botón «Encender» (marcado)\n[4] fila: Jazz · 98.1 · [5] botón «☆» de Jazz\n98 canciones"
        )
        self.assertEqual(
            (found[1]["nombre"], found[1]["seccion"], found[5]["tipo"], loose), ("Encender", "Radio", "botón", ["Radio", "98 canciones"])
        )


class Private(unittest.TestCase):
    def test_terminals_and_password_managers(self):
        for app in (*here.private_apps, "com.1Password.app"):
            self.assertTrue(is_private(app), app)

    def test_the_rest(self):
        for app in ("org.kde.kcalc", "firefox", "com.apple.TextEdit", "", None):
            self.assertFalse(is_private(app), app)


class Writing(unittest.TestCase):
    def test_never_a_new_line(self):
        self.assertEqual(in_one_line(" pan \n leche\n"), "pan leche")

    def test_only_what_is_new(self):
        for old, new, added in (("pan leche", "pan leche 15", "15"), ("pan", "panes", ""), ("", "pan", ""), ("pan", "15", "")):
            self.assertEqual(addition(old, new), added)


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


class Bill(unittest.TestCase):
    def test_many_threads_pay(self):
        ledger = Ledger()
        threads = [threading.Thread(target=lambda: [ledger.paid(dict(usage=dict(cost=1))) for _ in range(500)]) for _ in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(ledger.usd, 4000)


if __name__ == "__main__":
    unittest.main()
