"""The right button, and taking something to another place."""

import threading
import unittest

from engine import plan
from engine.order import DENIED, DONE

from .case import Case, button, field, says
from .window import Control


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


if __name__ == "__main__":
    unittest.main()
