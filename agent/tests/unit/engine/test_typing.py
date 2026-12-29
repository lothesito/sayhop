"""Fields: what is written, and the key that sends it."""

import unittest

from engine.order import DENIED, DONE
from engine.touch import addition, in_one_line, sending

from .case import Case, button, field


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
        self.assertEqual(self.asks, ["Send what is written in «Mensaje para Rosa»"])

    def test_the_question_makes_sense_for_a_field_without_a_name(self):
        """The one with the path of a folder has none in Thunar."""
        self.assertEqual(sending("Mensaje", "Rosa"), "Send what is written in «Mensaje»")
        self.assertEqual(sending("", "Rosa"), "Send what is written in «Rosa»")
        self.assertEqual(sending("", ""), "Send what is written")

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


class Writing(unittest.TestCase):
    def test_never_a_new_line(self):
        self.assertEqual(in_one_line(" pan \n leche\n"), "pan leche")

    def test_only_what_is_new(self):
        for old, new, added in (("pan leche", "pan leche 15", "15"), ("pan", "panes", ""), ("", "pan", ""), ("pan", "15", "")):
            self.assertEqual(addition(old, new), added)


if __name__ == "__main__":
    unittest.main()
