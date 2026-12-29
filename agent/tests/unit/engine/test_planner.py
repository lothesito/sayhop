"""What the decision model is not sure about: the plan, and how it is read."""

import json
import unittest

from engine import plan
from engine.order import DONE

from .case import Case, button, field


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

    def test_in_every_language_and_only_where_a_number_goes(self):
        for name, dictated, asks in (
            ("Phone number", "nine eight seven", True),
            ("Quantity", "two", True),
            ("dd/mm/aaaa", "tres de mayo", True),
            ("Anotaciones", "compra dos leches", False),  # «ano» is inside
            ("Message", "I need two of them", False),
            ("Update the note", "one more thing", False),  # «date» is inside
        ):
            with self.subTest(name):
                picks = [(name, 0.95)] if asks else [(name, 0.95), ("terminado", 0.9, 0.9)]
                self.window(field(name), picks=picks, fields={name: dictated}, plans=[f"escribe [{name}] «7»\nlisto"])
                self.assertEqual((self.do(f"put {dictated}"), self.did), (DONE, [(name, "7" if asks else dictated)]))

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


if __name__ == "__main__":
    unittest.main()
