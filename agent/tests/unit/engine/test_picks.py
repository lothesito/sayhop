"""The decision model picks one element after another."""

import threading
import unittest

from engine.order import DENIED, DONE, IGNORED, STOPPED

from .case import Case, button, field
from .window import Control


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


if __name__ == "__main__":
    unittest.main()
