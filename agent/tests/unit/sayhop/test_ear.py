"""The ear is another process: what the session hears of it."""

import io
import json
import os
import queue
import threading
import unittest
from types import SimpleNamespace
from unittest import mock

from platforms import here
from sayhop.bar import Bar
from sayhop.ear import Ear
from sayhop.session import Session


class Hearing(unittest.TestCase):
    """The ear is another process, that needs a moment to connect."""

    def ear(self, out):
        with (
            mock.patch("sayhop.ear.subprocess.Popen", return_value=SimpleNamespace(stdin=mock.Mock(), stdout=out)),
            mock.patch.object(here, "recorder", return_value=[]),
            mock.patch("sayhop.ear.providers.hearing", return_value=dict(api="scribe")),
        ):
            return Ear(lambda v: None, "")

    def test_nobody_is_told_to_speak_before_it_hears(self):
        r, w = os.pipe()
        ready = []
        t = threading.Thread(target=lambda: ready.append(self.ear(os.fdopen(r))))
        t.start()
        t.join(0.1)
        self.assertEqual(ready, [])
        os.write(w, b'{"e": "listo"}\n')
        os.close(w)
        t.join(5)
        self.assertTrue(ready[0].live)

    def test_it_says_when_it_could_not_connect(self):
        self.assertRaises(ConnectionError, self.ear, io.StringIO(""))


class NoNetwork(unittest.TestCase):
    """The person has to know that nobody hears them."""

    def setUp(self):
        self.told = []
        self.bar = bar = Bar.__new__(Bar)
        bar.last, bar.mic, bar.covered, bar.window, bar.offline = ("idle", "", 0), False, False, None, False
        bar.send = lambda words: self.told.append((words["state"], words["text"]))
        self.session = Session.__new__(Session)
        self.session.bar, self.session.busy = bar, False
        self.session.ear = SimpleNamespace(set=lambda on: None)

    def test_it_says_so_while_the_microphone_is_open(self):
        self.session.microphone(True)
        self.session.network(False)
        self.assertEqual(self.told[-1], ("stop", "No internet: I cannot hear you. I keep trying"))
        self.bar("listen")
        self.assertEqual(self.told[-1][0], "stop", "a noise does not hide it")
        self.session.network(True)
        self.assertEqual(self.told[-1], ("listen", ""))

    def test_with_the_microphone_closed_it_is_quiet(self):
        self.session.network(False)
        self.assertEqual(self.told[-1], ("idle", ""))
        self.session.microphone(True)
        self.assertEqual(self.told[-1][0], "stop")

    def test_it_does_not_cover_what_it_is_doing(self):
        self.session.busy = True
        self.session.network(False)
        self.assertEqual(self.told, [])

    def test_the_ear_tells_it(self):
        ear, heard = Ear.__new__(Ear), []
        ear._held, ear.network = queue.Queue(), heard.append
        ear.process = SimpleNamespace(stdout=['{"e": "red", "hay": false}', '{"e": "red", "hay": true}'])
        ear._read(None, None, lambda what: None)
        self.assertEqual(heard, [False, True])
        self.assertEqual(ear.held().next()["e"], "final", "only that it ended")


class Phrases(unittest.TestCase):
    """The ear gives each phrase apart, so that one can be forgotten without touching the others."""

    def read(self, *events):
        ear, self.woke, self.ended = Ear.__new__(Ear), [], []
        ear.network = lambda there: None
        ear._held = queue.Queue()
        ear.process = SimpleNamespace(stdout=[json.dumps(m) for m in events])
        ear._read(lambda words: None, lambda phrase, words, cut: self.ended.append((phrase, words, cut)), self.woke.append)
        return ear

    def test_two_phrases_in_a_row(self):
        two = [
            m
            for words in ("abre Hades", "pásame la sal")
            for m in (dict(e="empieza", abierto=True, t=1), dict(e="texto", texto=words), dict(e="final", texto=words, t=2, fin_voz=1))
        ]
        self.read(*two)
        *phrases, last = self.woke
        self.assertEqual(last, "deaf")
        self.assertEqual(
            [[p.next().get("texto") for _ in range(3)] for p in phrases], [[None, w, w] for w in ("abre Hades", "pásame la sal")]
        )
        self.assertEqual(self.ended, [(phrases[0], "abre Hades", False), (phrases[1], "pásame la sal", False)])

    def test_the_key_ended_it(self):
        self.read(dict(e="empieza", abierto=True, t=1), dict(e="final", texto="abre Hades", t=2, fin_voz=1, por="corte"))
        self.assertTrue(self.ended[0][2])

    def test_a_tap_of_the_key_is_not_an_order(self):
        ear = self.read(
            dict(e="empieza", t=1),
            dict(e="final", texto="", cancelado=True),
            dict(e="empieza", t=2),
            dict(e="final", texto="abre Hades", t=3, fin_voz=2),
        )
        self.assertEqual(self.woke, ["deaf"], "the key wakes it by itself")
        self.assertEqual(ear.held().next()["t"], 2)

    def test_nobody_waits_for_an_ear_that_is_gone(self):
        self.assertEqual(self.read().held().next()["e"], "final")


if __name__ == "__main__":
    unittest.main()
