"""The command that tries every model, with providers that live here."""

import contextlib
import io
import json
import unittest
from unittest import mock

import providers
from sayhop import trial

PLACES = "x=200 y=200|button|Guardar\nx=800 y=800|button|Salir"


class Good:
    """A provider that knows every answer. `wrong` changes some of them."""

    wrong = {}

    def __init__(self, role):
        self.role = role

    def ask(self, path, body):
        if self.role == "decide":
            return dict(answers={i: self._decide(i, body["state"]) for i in body["questions"]})
        if self.role == "extract":
            return dict(answers={i: dict(value="comprar pan", p_null=0) for i in body["questions"]})
        text = dict(vision="Enviar ahora", look=PLACES, search="La capital de Australia es Canberra.")[self.role]
        return dict(choices=[dict(message=dict(content=self.wrong.get(self.role, text)))])

    def _decide(self, i, state):
        phrase = state["frase"]
        right = next(x for x in trial.PICKS + trial.SENDS if x.phrase == phrase and (i != "dicho" or x.of == state["de"]))
        if i == "accion":
            return dict(choice=right.pick, probabilities={right.pick: 0.95})
        return dict(noul=self.wrong.get(phrase, 0.95 if i != "dicho" or right.asked else 0.02))

    def stream(self, body):
        yield b'data: {"choices": [{"delta": {"content": "clic [2] \\u00abGuardar\\u00bb\\nlisto"}}]}\n'


class Trial(unittest.TestCase):
    def setUp(self):
        block = dict(url="https://api.example.com/v1", model="m", api="chat", web=True)
        self.heard = dict(text="Abre Google.", seconds=0.3, live=True, error="")
        for p in (
            mock.patch("providers.lines", Good),
            mock.patch("providers.config", lambda role: block),
            mock.patch("providers.key", lambda role: "k"),
            mock.patch("sayhop.trial._listen", lambda: self.heard),
            mock.patch.object(Good, "wrong", {}),
        ):
            p.start()
            self.addCleanup(p.stop)

    def run_it(self, *words):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as end:
            trial.main(list(words))
        return end.exception.code, out.getvalue()

    def bad(self):
        code, out = self.run_it("--json")
        return code, {r["role"]: r["problem"] for r in json.loads(out)["roles"] if not r["ok"]}

    def test_all_of_them_know_their_answers(self):
        self.assertEqual(self.bad(), (0, {}))

    def test_a_model_that_sends_what_nobody_asked_to_send_is_not_good(self):
        """The rest of its answers may be right: this one costs a message to the wrong person."""
        Good.wrong = {next(x for x in trial.SENDS if not x.asked).phrase: 0.95}
        code, bad = self.bad()
        self.assertEqual((code, list(bad)), (1, ["decide"]))
        self.assertIn("without permission", bad["decide"])

    def test_a_wrong_answer_is_shown(self):
        Good.wrong = dict(vision="no sé")
        self.assertIn("no sé", self.bad()[1]["vision"])

    def test_words_that_were_not_heard(self):
        self.heard = dict(text="", seconds=9, live=False, error="HTTP 404")
        self.assertIn("HTTP 404", self.bad()[1]["hear"])

    def test_what_the_parts_print_does_not_mix_with_the_answer(self):
        def refuse(*a):
            print("noise")
            raise providers.Refused("402 no credit")

        with mock.patch.object(Good, "ask", refuse):
            code, bad = self.bad()
        self.assertEqual((code, bad["vision"]), (1, "402 no credit"))

    def test_without_a_search_of_its_own_it_still_works(self):
        with mock.patch("sayhop.web.available", lambda: False):
            code, out = self.run_it("--json")
            told = next(r for r in json.loads(out)["roles"] if r["role"] == "search")
            self.assertEqual((code, told["skipped"], told["seconds"]), (0, True, None))
            self.assertIn("omitido search", " ".join(self.run_it()[1].split()))

    def test_the_names_of_the_models_without_showing_the_key(self):
        with mock.patch("providers.names", lambda role: ["big", "small"]):
            code, out = self.run_it("--list")
        self.assertEqual((code, out.split()), (0, ["https://api.example.com/v1", "big", "small"]))

    def test_a_person_reads_it_in_their_language(self):
        code, out = self.run_it()
        self.assertEqual((code, out.count("  ok ")), (0, len(providers.NEEDED)))


if __name__ == "__main__":
    unittest.main()
