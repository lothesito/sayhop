"""Orders of several steps, questions and what is remembered."""

import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from platforms.base import Window
from sayhop import director
from sayhop.ear import Heard
from sayhop.routes import Way
from sayhop.steps import Steps


def memory_of(file):
    return file.read_text() if file.exists() else ""


class Answers(unittest.TestCase):
    """What the director says, without a model: each verb and what it leaves."""

    def setUp(self):
        self.file = Path(tempfile.mkdtemp()) / "about.txt"
        self.said = []
        self.did = []
        now = Window(1, "a", "a", "t", 1, (9, 9))
        self.told = 1
        s = self.s = SimpleNamespace(
            spoken="",
            page=SimpleNamespace(tree=1, text="x", see_all=lambda: None),
            worker=mock.Mock(),
            ledger=mock.Mock(),
            desktop=SimpleNamespace(focused=lambda: now, windows=lambda: [now]),
            judge=SimpleNamespace(told=lambda phrase, fact: self.told, reset=lambda: None),
            routes=SimpleNamespace(called=lambda w: w.name, answer=lambda text: Way("aqui"), actions={}),
            bar=lambda *a: None,
            read_now=lambda: None,
            ahead=SimpleNamespace(ready=lambda: True, stop=lambda: None),
            wait_window=lambda *a: True,
            wait_page=lambda *a: True,
            do=lambda way, text, heard: self.did.append(text) or ("ok", "Listo"),
            point=lambda n: self.did.append(n) or True,
            think=lambda work: work(),
        )
        self.steps = Steps(s)

        def says(scene, paid):
            self.scene = scene
            return self.said.pop(0)

        for p in (
            mock.patch("sayhop.steps.director.following", says),
            mock.patch("sayhop.steps.memory._file", lambda: self.file),
            mock.patch("sayhop.steps.SETTLE", 0),
            mock.patch("sayhop.steps.LOADING", 0),
            mock.patch("sayhop.steps.web.available", lambda: True),
            mock.patch("sayhop.steps.web.search", lambda text, paid: f"dato de {text}"),
        ):
            p.start()
            self.addCleanup(p.stop)

    def run_(self, phrase, *said):
        self.said = list(said)
        return self.steps.run(Heard(phrase, 0, 0), lambda: False)

    def test_opens_reads_and_answers(self):
        self.assertEqual(
            self.run_("qué tengo mañana", ("paso", "abre la página x.com"), ("espera", ""), ("responde", "Nada"))[:2], ("answer", "Nada")
        )
        self.assertEqual(self.did, ["abre la página x.com"])
        self.assertEqual(self.scene.done, ["abre la página x.com"])

    def test_what_it_finds_goes_to_the_next_step(self):
        self.run_("cuánto está", ("busca", "dólar"), ("responde", "3"))
        self.assertIn("dato de dólar", self.scene.found)

    def test_points_and_never_reads_the_number(self):
        self.assertEqual(self.run_("dónde está", ("señala", "[7] es el botón"))[1], "es el botón")
        self.assertEqual(self.did, [7])

    def test_keeps_only_what_the_person_said(self):
        self.run_("en x.com", ("recuerda", "su calendario está en x.com"), ("listo", ""))
        self.assertEqual(memory_of(self.file), "su calendario está en x.com\n")
        self.told = 0
        self.run_("resume la página", ("recuerda", "su banco está en malo.com"), ("listo", ""))
        self.assertNotIn("malo", memory_of(self.file))

    def test_the_next_phrase_answers_its_question(self):
        self.assertFalse(self.steps.wants(Way("web", 0.9)))
        self.run_("revisa mi calendario", ("pregunta", "¿Dónde lo tienes?"))
        self.assertTrue(self.steps.wants(Way("web", 0.9)))
        self.run_("en x.com", ("responde", "Nada"))
        self.assertIn("¿Dónde lo tienes?", self.scene.before)
        self.assertFalse(self.steps.wants(Way("web", 0.9)))
        self.assertTrue(self.steps.wants(Way("aqui", 0.9)))

    def test_a_correction_finds_what_was_done(self):
        """«No, not there»: the order before ended without a question, so nobody else remembers it."""
        self.run_("mándale el informe a Rosa", ("paso", "abre el correo y escribe el informe a Rosa"), ("listo", ""))
        self.steps.finished("mándale el informe a Rosa", ("ok", "Listo · 1 paso"))
        self.assertFalse(self.steps.wants(Way("aqui", 0.9)))  # it does not make the next order slower
        self.run_("no, por el chat", ("listo", ""))
        self.assertIn("mándale el informe a Rosa", self.scene.before)
        self.assertIn("abre el correo y escribe el informe a Rosa", self.scene.before)
        self.assertIn("Listo · 1 paso", self.scene.before)

    def test_a_phrase_that_needs_the_one_before(self):
        """«open it from there»: the program is clear, what to open is not."""
        self.s.worker.last = None
        self.steps.finished("abre x", ("ok", "Abrí x.com"))
        self.steps.finished("no, espera", ("stop", "Me detuve"))
        self.assertIn("Abrí x.com", self.steps.before())  # not only the last one
        self.assertTrue(self.steps.wants(Way("p1", 0.9, follows=0.9)))
        self.assertFalse(self.steps.wants(Way("p1", 0.9, follows=0.2)))
        self.assertTrue(self.steps.wants(Way("aqui", 0.9, follows=0.9)))
        self.s.worker.last = object()  # the engine remembers what it did in this same window
        self.assertFalse(self.steps.wants(Way("aqui", 0.9, follows=0.9)))

    def test_what_the_computer_does_by_itself_needs_nothing_from_before(self):
        """«Close that little window» closed it, and then the program that was behind."""
        self.s.worker.last = None
        self.s.routes.actions = dict(cerrar_aviso=None)
        self.steps.finished("abre x", ("ok", "Abrí x.com"))
        self.assertFalse(self.steps.wants(Way("cerrar_aviso", 0.9, follows=0.9)))
        self.assertTrue(self.steps.wants(Way("p1", 0.9, follows=0.9)))

    def test_what_happened_long_ago_is_not_corrected(self):
        self.steps.finished("abre el correo", ("ok", "Abrí el correo"))
        with mock.patch("sayhop.steps.time.time", lambda t=time.time(): t + 1000):
            self.run_("no, por el chat", ("listo", ""))
        self.assertEqual(self.scene.before, "")

    def test_the_first_step_is_ready_before_the_person_ends(self):
        self.s.routes.answer = lambda phrase: Way("aqui", 0.9, 0, 0.9)
        self.s.routes.think = self.did.append
        asked = lambda: len(self.said)
        self.said = [("paso", "abre x")]
        self.steps.prepare("revisa x")
        self.assertEqual((asked(), self.did), (0, ["abre x"]))
        self.run_("revisa x", ("responde", "Nada"))
        self.assertEqual(asked(), 0)
        self.said = [("paso", "abre x")]
        self.steps.prepare("revisa x")
        self.s.page.text = "y"
        self.run_("revisa x", ("responde", "otra cosa"), ("responde", "Nada"))
        self.assertEqual(asked(), 1)  # the window changed: it thinks again

    def test_it_does_not_go_on_forever(self):
        self.assertEqual(self.run_("x", *[("espera", "")] * 20)[0], "stop")


class Director(unittest.TestCase):
    def test_reads_the_step(self):
        self.assertEqual(director.read("paso: «abre la calculadora»"), ("paso", "abre la calculadora"))
        self.assertEqual(director.read("\nListo"), ("listo", ""))
        self.assertEqual(director.read("pregunta: ¿a quién?"), ("pregunta", "¿a quién?"))

    def test_anything_else_is_not_an_answer(self):
        for text in ("", "paso:", "Claro, abro la calculadora"):
            self.assertIsNone(director.read(text))


if __name__ == "__main__":
    unittest.main()
