"""The engine on a window that only exists here (window.py).   python3 -m unittest tests.test_engine"""

import json
import threading
import unittest
from unittest import mock

from engine import choose, plan, popup, sight
from engine.changes import PIECE, difference, in_small, in_text, without_piece
from engine.ledger import Ledger
from engine.live import fits
from engine.looks import Looks
from engine.order import DENIED, DONE, IGNORED, STOPPED, Order
from engine.page import Piece
from engine.privacy import is_hidden, is_private
from engine.screen import Screen
from engine.touch import addition, in_one_line
from engine.tree import BUTTON
from engine.words import forbidden, is_stop
from engine.worker import Worker
from PIL import Image, ImageDraw
from platforms import here
from platforms.base import NotPublished

from .window import Control, Screenful, Script, blue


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
            mock.patch.object(here, "popups", lambda: self.desk),
            mock.patch("providers.lines", self.script),
            mock.patch("builtins.print"),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        hands = mock.Mock(side_effect=self.desk.hands, person=self.desk.person)
        self.judged = []
        asked_for = lambda *a: self.judged.append(a) or self.answers["asked_for"]
        judge = mock.Mock(asked_for=asked_for, opens=lambda *a: True, replaces=lambda *a: False)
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


class Slow(Case):
    """A busy program, or a computer that saves battery."""

    def test_it_is_not_clicked_twice(self):
        """The second click would close the menu."""
        opens = lambda c: threading.Timer(0.5, self.desk.root.kids.append, [Control("menu item", "Atajos", (10, 60, 200, 30))]).start()
        menu = Control("push button", "Preferencias", (10, 10, 200, 30), does=opens)
        self.window(menu, picks=[("Preferencias", 0.95), ("terminado", 0.9, 0.95)])
        self.assertEqual((self.do("abre preferencias"), self.did), (DONE, [("Preferencias", 1)]))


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
        self.assertIn("no veo ningún cambio", self.do("abre fotos"))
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


class Enter(Case):
    """The key that sends in a chat without a button."""

    def chat(self, name="Mensaje para Rosa", **script):
        plans = [f"escribe [{name}] «Hola»\nenter [{name}] «{name}»\nlisto"]
        self.window(field(name), picks=[(name, 0.4)], plans=plans, **script)

    def keys(self):
        return [call.kwargs["teclas"] for call in self.worker.hands.call_args_list if call.kwargs["op"] == "tecla"]

    def test_it_sends_what_the_person_asked_to_send(self):
        self.chat(asked_for=True)
        self.do("mándale un hola a Rosa")
        self.assertEqual((self.did[0], self.keys(), self.asks), (("Mensaje para Rosa", "Hola"), [["enter"]], []))
        self.assertIn("pulsé Enter en «Mensaje para Rosa»", self.order.notes[-1])

    def test_who_decides_knows_what_was_written_and_where(self):
        """Without it, a message in the chat of somebody else would look the same."""
        self.chat(yes=True)
        self.do("mándale un hola a Rosa")
        self.assertEqual(self.judged[0][-1], "«Hola» en «Mensaje para Rosa»")

    def test_what_was_written_for_the_phrase_before_also_counts(self):
        name = "Mensaje para Rosa"
        self.window(
            field(name), picks=[(name, 0.4)] * 2, plans=[f"escribe [{name}] «Hola»\nlisto", f"enter [{name}] «{name}»\nlisto"], yes=True
        )
        self.do("escríbele hola a Rosa")
        self.do("ya, envíalo")
        self.assertEqual(self.judged[0][-1], "«Hola» en «Mensaje para Rosa»")

    def test_what_was_already_sent_or_written_over_does_not_count(self):
        name = "Mensaje para Rosa"
        self.window(
            field(name),
            picks=[(name, 0.4)] * 2,
            plans=[
                f"escribe [{name}] «Hola»\nenter [{name}] «{name}»\nlisto",
                f"escribe [{name}] «Ya voy»\nescribe [{name}] «Ya llegué»\nenter [{name}] «{name}»\nlisto",
            ],
            asked_for=True,
        )
        self.do("mándale un hola a Rosa")
        self.do("y dile que ya llegué")
        self.assertEqual([asked[-1] for asked in self.judged], ["«Hola» en «Mensaje para Rosa»", "«Ya llegué» en «Mensaje para Rosa»"])

    def test_it_asks_when_nobody_asked_to_send(self):
        self.chat()
        self.assertEqual((self.do("escribe hola"), self.keys()), (DENIED, []))
        self.assertEqual(self.asks, ["Enviar lo escrito en «Mensaje para Rosa»"])

    def test_it_is_not_pressed_when_the_person_said_not_to_send(self):
        self.chat(asked_for=True)
        self.script.plans.append("listo")
        self.assertEqual((self.do("escríbele hola pero no lo mandes"), self.keys(), self.asks), (DONE, [], []))

    def test_a_search_needs_no_permission(self):
        self.chat("Buscar en el correo")
        self.assertEqual((self.do("muéstrame los de hola"), self.keys(), self.asks), (DONE, [["enter"]], []))

    def test_only_in_a_field(self):
        self.window(button("Guardar"), picks=[("Guardar", 0.4)], plans=["enter [Guardar] «Guardar»\nlisto", "listo"])
        self.assertEqual((self.do("guárdalo"), self.keys()), (DONE, []))


class Gestures(Case):
    """The right button, and taking something to another place."""

    def files(self, **script):
        def opens_a_menu(control):
            self.desk.root.kids.append(Control("menu item", "Propiedades", (60, 130, 120, 24), does=says(self.label)))

        moved = lambda what: setattr(self.label, "name", f"{what.name} está adentro")
        self.window(
            Control("list item", "foto.png", (10, 100, 90, 30), menu=opens_a_menu),
            Control("list item", "Fotos", (300, 100, 90, 30), takes=moved),
            Control("list item", "Papelera", (500, 100, 90, 30), takes=moved),
            **script,
        )

    def test_the_right_button(self):
        self.files(gesture="derecho", picks=[("foto.png", 0.9), ("terminado", 0.9, 0.9)])
        self.assertEqual((self.do("clic derecho en la foto"), self.did, self.order.done), (DONE, [("foto.png", "derecho")], 1))
        self.assertIn("clic derecho en «foto.png»", self.order.notes[0])

    def test_and_then_an_entry_of_its_menu(self):
        self.files(gesture="derecho", picks=[("foto.png", 0.9), ("Propiedades", 0.9, 0.1), ("terminado", 0.9, 0.9)])
        self.assertEqual(
            (self.do("clic derecho en la foto y dale a propiedades"), self.did), (DONE, [("foto.png", "derecho"), ("Propiedades", 1)])
        )

    def test_seeing_the_menu_of_a_dangerous_button_needs_no_permission(self):
        self.window(button("Enviar"), risky=("Enviar",), gesture="derecho", plans=["listo"], picks=[("Enviar", 0.9)])
        self.do("clic derecho en enviar")
        self.assertEqual((self.did, self.asks), ([("Enviar", "derecho")], []))

    def test_a_field_is_not_written(self):
        self.window(field("Nombre", "Ana"), gesture="derecho", plans=["listo"], picks=[("Nombre", 0.9)], fields={"Nombre": "x"})
        self.do("clic derecho en el nombre")
        self.assertEqual(self.did, [("Nombre", "derecho")])

    def test_drags_to_another_place(self):
        self.files(gesture="arrastrar", picks=[("foto.png", 0.9)], plans=["arrastra [foto.png] «foto.png» a [Fotos] «Fotos»\nlisto"])
        self.assertEqual((self.do("arrastra la foto a Fotos"), self.did, self.order.done), (DONE, [("foto.png", "a Fotos")], 1))
        self.assertRegex(self.order.notes[0], "arrastré «foto.png».* hasta «Fotos».* → cambió")

    def test_the_planner_also_has_the_right_button(self):
        self.files(gesture="despues", picks=[("Fotos", 0.9)], plans=["clic derecho [foto.png] «foto.png»\nlisto"])
        self.assertEqual((self.do("busca la foto y haz clic derecho"), self.did), (DONE, [("foto.png", "derecho")]))

    def test_both_names_must_agree(self):
        plans = ["arrastra [foto.png] «foto.png» a [Papelera] «Fotos»\nlisto", "listo"]
        self.files(gesture="arrastrar", picks=[("foto.png", 0.9)], plans=plans, yes=True)
        self.assertEqual((self.do("arrastra la foto a Fotos"), self.did), (DONE, []))
        self.assertIn("no es «Fotos», es «Papelera»", self.script.asked[1])

    def test_the_bin_needs_permission(self):
        for yes, end, did in ((False, DENIED, []), (True, DONE, [("foto.png", "a Papelera")])):
            plans = ["arrastra [foto.png] «foto.png» a [Papelera] «Papelera»\nlisto"]
            self.files(gesture="arrastrar", picks=[("foto.png", 0.9)], plans=plans, yes=yes)
            self.assertEqual((self.do("lleva la foto allá"), self.did, self.asks), (end, did, ["Papelera"]))

    def test_a_menu_that_opens_when_it_is_dropped_is_seen_before_going_on(self):
        self.files(
            gesture="arrastrar",
            picks=[("foto.png", 0.9)],
            plans=["arrastra [foto.png] «foto.png» a [Fotos] «Fotos»\nlisto", "clic [Mover aquí] «Mover aquí»\nlisto"],
        )
        asks = Control("menu item", "Mover aquí", (300, 140, 120, 24), does=lambda c: self.desk.root.kids.remove(c))
        self.desk.root.kids[1].takes = lambda what: self.desk.root.kids.append(asks)
        self.assertEqual((self.do("arrastra la foto a Fotos"), self.did), (DONE, [("foto.png", "a Fotos"), ("Mover aquí", 1)]))

    def outside(self, *names, hidden="announced", late=0, marks=True, **script):
        """Like many programs: the menu is not in the tree of the window. The thing is marked at once."""

        def opens(control, *at):
            marks and control.on.add("checked")
            threading.Timer(late, shows, at).start() if late else shows(*at)

        def shows(x=60, y=112):
            entries = [Control("menu item", name, (x, y + 30 * i, 220, 30), hidden=hidden, does=closes) for i, name in enumerate(names)]
            self.desk.root.kids += entries

        def closes(_):
            self.desk.root.kids[:] = [c for c in self.desk.root.kids if not c.hidden]

        self.files(**script)
        photo, folder = self.desk.root.kids[:2]
        photo.menu, folder.takes = opens, lambda what: opens(what, 345, 115)

    def test_a_menu_that_the_program_only_announces(self):
        picks = [("foto.png", 0.9), ("Propiedades", 0.9, 0.1), ("terminado", 0.9, 0.9)]
        self.outside("Copiar", "Propiedades", gesture="derecho", picks=picks)
        self.assertEqual(
            (self.do("clic derecho en la foto y dale a propiedades"), self.did), (DONE, [("foto.png", "derecho"), ("Propiedades", 1)])
        )
        self.assertFalse(self.desk.waiting, "nobody listens any more")

    def test_a_menu_that_takes_its_time(self):
        """The file is marked at once, but on a computer that saves battery its menu comes later."""
        picks = [("foto.png", 0.9), ("Propiedades", 0.9, 0.1), ("terminado", 0.9, 0.9)]
        self.outside("Copiar", "Propiedades", late=0.5, gesture="derecho", picks=picks)
        self.assertEqual(
            (self.do("clic derecho en la foto y dale a propiedades"), self.did), (DONE, [("foto.png", "derecho"), ("Propiedades", 1)])
        )

    def test_a_drop_that_takes_its_time_is_not_done_twice(self):
        plans = ["arrastra [foto.png] «foto.png» a [Fotos] «Fotos»\nlisto", "clic [Mover aquí] «Mover aquí»\nlisto"]
        self.outside("Mover aquí", "Copiar aquí", late=0.5, marks=False, gesture="arrastrar", picks=[("foto.png", 0.9)], plans=plans)
        self.assertEqual((self.do("arrastra la foto a Fotos"), self.did), (DONE, [("foto.png", "a Fotos"), ("Mover aquí", 1)]))

    def test_a_drop_that_only_announces_its_menu(self):
        plans = ["arrastra [foto.png] «foto.png» a [Fotos] «Fotos»\nlisto", "clic [Mover aquí] «Mover aquí»\nlisto"]
        self.outside("Mover aquí", "Copiar aquí", gesture="arrastrar", picks=[("foto.png", 0.9)], plans=plans)
        self.assertEqual((self.do("arrastra la foto a Fotos"), self.did), (DONE, [("foto.png", "a Fotos"), ("Mover aquí", 1)]))

    def test_a_menu_that_is_not_even_announced_is_not_guessed(self):
        """In the picture of a long menu, the model gives wrong places: it could delete instead of copying."""
        picks = [("foto.png", 0.9), ("no_existe", 0.9, 0.1)]
        self.outside("Copiar", "Propiedades", hidden="silent", gesture="derecho", picks=picks, plans=["no está: el menú"])
        self.assertEqual(
            (self.do("clic derecho en la foto y dale a propiedades"), self.did), ("no está: el menú", [("foto.png", "derecho")])
        )

    def test_an_order_without_gestures_does_not_hear_about_them(self):
        self.files(picks=[("foto.png", 0.4)], plans=["clic [foto.png] «foto.png»\nlisto"])
        self.do("abre la foto")
        self.assertEqual(self.script.rules, [plan.SYS])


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


class Quotes(unittest.TestCase):
    def test_the_quotes_of_the_transcription_do_not_get_into_the_text(self):
        """With straight quotes, the model that copies the text left a bar at the end of it."""
        self.assertEqual(choose.with_other_quotes('Mándale un "hola". A Rosa, y un "chau"'), "Mándale un «hola». A Rosa, y un «chau»")
        self.assertEqual(choose.with_other_quotes('mide 15"'), "mide 15")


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
            ("clic [2] «+» x3", plan.Action("clic", 2, "+", 3)),
            ("- escribe [1] «pan»", plan.Action("escribe", 1, "pan")),
            ("enter [4] «Escribe aquí»", plan.Action("enter", 4, "Escribe aquí")),
            ("no está: el botón", plan.Action("no está", text="el botón")),
            ("Clic derecho [2] «a.txt»", plan.Action("clic derecho", 2, "a.txt")),
            ("arrastra [2] «a.txt» a [31] «Fotos»", plan.Action("arrastra", 2, "a.txt", to=(31, "Fotos"))),
            ("arrastra [2] «a [1].txt» hasta [31]", plan.Action("arrastra", 2, "a [1].txt", to=(31, ""))),
            ("arrastra [2] «a.txt»", None),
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
