"""How a question is asked to each kind of provider, and how its answer comes back. Nothing leaves this computer."""

import io
import json
import os
import unittest
from unittest import mock

import dialects
import providers
from engine import models, sight
from engine.plan import split_lines
from PIL import Image

from tests.system import start

PICTURE = models.looking("m", "¿qué dice?", Image.new("RGB", (4, 4)), max_tokens=40)
KEY = "a-secret"
TALK = [dict(role="system", content="Eres breve"), dict(role="user", content="hola")]


class Provider(unittest.TestCase):
    """`self.sent` is what goes out: (address, body, headers)."""

    def setUp(self):
        self.sent, self.says, self.status, test = [], {}, 200, self

        class Http:
            def request(self, method, path, body, headers):
                test.sent.append((path, body and json.loads(body), headers))

            def getresponse(self):
                raw = test.says if isinstance(test.says, bytes) else json.dumps(test.says).encode()
                answer = io.BytesIO(raw)
                answer.status = test.status
                return answer

        for p in (mock.patch("http.client.HTTPSConnection", lambda *a, **k: Http()), mock.patch("providers.key", lambda role: KEY)):
            p.start()
            self.addCleanup(p.stop)

    def use(self, **block):
        p = mock.patch("providers._file", lambda: dict(default=dict(url="https://api.example.com/v1", model="m") | block))
        p.start()
        self.addCleanup(p.stop)
        return providers.Lines("plan")

    def ask(self, body=None, path=models.CHAT):
        return self.line.ask(path, body or models.writing("other", TALK, stream=False))


class Chat(Provider):
    def test_what_only_openrouter_understands_stays_here(self):
        self.line, self.says = self.use(), dict(choices=[])
        self.ask()
        path, body, headers = self.sent[0]
        self.assertEqual((path, headers["Authorization"], body["model"]), ("/v1/chat/completions", "Bearer " + KEY, "m"))
        self.assertEqual(set(body), {"model", "messages", "stream", "max_tokens", "temperature", "reasoning_effort"})

    def test_a_model_that_fixes_its_temperature_does_not_get_one(self):
        """The name that counts is the one of the provider, not the one that it replaces."""
        for name in ("claude-haiku-5-5", "gpt-6-luna", "o4-mini"):
            self.line, self.says = self.use(model=name), dict(choices=[])
            self.ask()
            self.assertNotIn("temperature", self.sent[-1][1], name)

    def test_the_last_word_is_of_the_file(self):
        self.line, self.says = self.use(drop=["reasoning_effort"], extra=dict(seed=7)), dict(choices=[])
        self.ask()
        self.assertEqual((self.sent[0][1].get("seed"), "reasoning_effort" in self.sent[0][1]), (7, False))

    def test_a_provider_that_repeats_the_key_in_its_error_does_not_put_it_in_the_log(self):
        self.line, self.status, self.says = self.use(), 401, dict(error=f"wrong key {KEY}, sorry")
        with self.assertRaises(providers.Refused) as refused:
            self.ask()
        self.assertEqual(
            (KEY in str(refused.exception), "401" in str(refused.exception), "sorry" in str(refused.exception)), (False, True, True)
        )

    def test_an_unknown_format_is_said_at_once(self):
        self.use(api="telepathy")
        with self.assertRaisesRegex(RuntimeError, "chat, decisions, messages, responses"):
            providers.config("plan")


class File(unittest.TestCase):
    def test_a_file_that_is_not_there_is_not_ignored(self):
        """It would send everything to the default provider, without a word."""
        self.addCleanup(providers._file.cache_clear)
        providers._file.cache_clear()
        with (
            mock.patch.dict("os.environ", SAYHOP_PROVIDERS="nowhere/providers.json"),
            self.assertRaisesRegex(RuntimeError, "nowhere/providers.json"),
        ):
            providers.config("plan")

    def test_the_files_that_this_repository_gives_are_valid(self):
        """The example that people copy, and the one that starts the whole program in the tests."""
        with open(os.path.join(os.path.dirname(__file__), "../../../../providers.example.json")) as f:
            example = json.load(f)
        for name, file in dict(example=example, start=start.NOBODY).items():
            for role in providers.NEEDED:
                with self.subTest(name, role=role), mock.patch("providers._file", lambda: file):
                    self.assertTrue(providers.config(role)["model"])


class Names(Provider):
    def test_the_models_of_a_provider(self):
        self.use(api="messages")
        self.says = dict(data=[dict(id="small"), dict(id="big")])
        self.assertEqual(providers.names("plan"), ["big", "small"])
        self.assertEqual((self.sent[0][0], self.sent[0][2]["x-api-key"]), ("/v1/models", KEY))


class Hearing(Provider):
    """The ear is another kind of service: what the default block says of the chat is not for it."""

    def test_the_format_of_the_default_block_is_not_for_the_ear(self):
        self.use(api="responses")
        with mock.patch(
            "providers._file",
            lambda: dict(default=dict(url="https://a.example/v1", model="m", api="responses"), hear=dict(model="whisper")),
        ):
            c = providers.hearing("es")
        self.assertEqual((c["api"], c["modelo"], c["url"]), ("transcriptions", "whisper", "https://a.example/v1"))

    def test_a_chat_model_is_not_sent_the_voice(self):
        self.use()
        with self.assertRaisesRegex(RuntimeError, "hear.*that transcribes"):
            providers.config("hear")


class Responses(Provider):
    def setUp(self):
        super().setUp()
        self.line = self.use(api="responses")

    def test_a_question_and_its_answer(self):
        text = [dict(type="output_text", text="Ho"), dict(type="output_text", text="la")]
        self.says = dict(
            status="completed",
            output=[dict(type="reasoning"), dict(type="message", content=text)],
            usage=dict(input_tokens=3, output_tokens=2),
        )
        self.assertEqual(models.text_of(self.ask()), "Hola")
        path, body, _ = self.sent[0]
        self.assertEqual((path, body["instructions"], body["max_output_tokens"]), ("/v1/responses", "Eres breve", 3000))
        self.assertEqual(body["input"], [dict(role="user", content=[dict(type="input_text", text="hola")])])
        self.assertEqual((body["reasoning"], body["store"]), (dict(effort="low"), False))
        self.assertNotIn("messages", body)

    def test_a_picture(self):
        self.says = dict(status="completed", output=[])
        self.ask(PICTURE)
        text, image = self.sent[0][1]["input"][0]["content"]
        self.assertEqual((text["type"], image["type"], image["image_url"][:22]), ("input_text", "input_image", "data:image/png;base64,"))

    def test_the_plan_arrives_while_it_is_written(self):
        said = [
            dict(type="response.created"),
            *(dict(type="response.output_text.delta", delta=d) for d in ("clic [2] «Gu", "ardar»\nli", "sto")),
        ]
        self.says = b"".join(b"event: x\ndata: " + json.dumps(e).encode() + b"\n\n" for e in said)
        self.assertEqual(list(split_lines(self.line.stream(models.writing("x", TALK)), lambda a: None)), ["clic [2] «Guardar»", "listo"])

    def test_a_failure_is_not_an_empty_answer(self):
        self.says = dict(status="failed", error=dict(message="no credit"), output=[])
        with self.assertRaisesRegex(providers.Refused, "no credit"):
            self.ask()


class Messages(Provider):
    def setUp(self):
        super().setUp()
        self.line = self.use(api="messages")

    def test_a_question_and_its_answer(self):
        self.says = dict(content=[dict(type="thinking", thinking=""), dict(type="text", text="Hola")], usage=dict(input_tokens=3))
        self.assertEqual(models.text_of(self.ask()), "Hola")
        path, body, headers = self.sent[0]
        self.assertEqual((path, headers["x-api-key"], headers["anthropic-version"]), ("/v1/messages", KEY, "2023-06-01"))
        self.assertEqual((body["system"], body["max_tokens"], body["output_config"]), ("Eres breve", 3000, dict(effort="low")))
        self.assertEqual(body["messages"], [dict(role="user", content=[dict(type="text", text="hola")])])
        self.assertFalse({"temperature", "reasoning_effort", "reasoning"} & set(body))

    def test_a_picture(self):
        self.says = dict(content=[])
        self.ask(PICTURE)
        source = self.sent[0][1]["messages"][0]["content"][1]["source"]
        self.assertEqual((source["type"], source["media_type"], source["data"][:4]), ("base64", "image/png", "iVBO"))

    def test_the_plan_arrives_while_it_is_written(self):
        said = [
            dict(type="message_start"),
            *(dict(type="content_block_delta", delta=dict(type="text_delta", text=d)) for d in ("clic [2]\nli", "sto")),
        ]
        self.says = b"".join(b"data: " + json.dumps(e).encode() + b"\n\n" for e in said)
        self.assertEqual(list(split_lines(self.line.stream(models.writing("x", TALK)), lambda a: None)), ["clic [2]", "listo"])


class Decisions(Provider):
    """Any of the formats can decide, with the same questions."""

    QUESTION = dict(state=dict(frase="dale a guardar"), questions=dict(a=dict(type="choice", criteria=dict(b1="Guardar", b2="Salir"))))
    ANSWER = '{"a": {"choice": "b1", "confidence": 0.9}}'

    def test_each_format(self):
        for api, says in dict(
            chat=dict(choices=[dict(message=dict(content=self.ANSWER))]),
            responses=dict(status="completed", output=[dict(type="message", content=[dict(type="output_text", text=self.ANSWER)])]),
            messages=dict(content=[dict(type="text", text=self.ANSWER)]),
        ).items():
            with self.subTest(api):
                self.line, self.says = self.use(api=api), says
                self.assertEqual(self.ask(self.QUESTION, models.DECISIONS)["answers"]["a"]["choice"], "b1")

    def test_a_chat_model_is_not_asked_for_a_place_in_a_picture(self):
        """It would answer without having seen it. The list of controls does that work."""
        self.use()
        self.assertIsNone(sight.find("dale a guardar", Image.new("RGB", (300, 200)), 300, lambda a: None))
        self.assertEqual(self.sent, [])


class Kinds(unittest.TestCase):
    def test_every_format_answers_to_the_same_calls(self):
        for name, kind in dialects.KINDS.items():
            with self.subTest(name):
                self.assertTrue(all(callable(getattr(kind, call)) for call in ("headers", "out", "back", "event")))
