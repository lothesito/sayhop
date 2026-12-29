"""How many words of a phrase the ear writes well, with synthetic voices (../sounds)."""

import json
import re
import subprocess
import threading
import time

import providers
from engine.words import plain
from sayhop.settings import AGENT

from .. import voices
from .cases import Result

EACH = 5  # seconds between connections: a provider allows a few for each minute
_turn, _next = threading.Lock(), [0.0]


def words(text):
    return re.findall(r"\w+", plain(text))


def wrong(said, heard):
    """The words that are missing, that are too many or that are others (Levenshtein)."""
    row = list(range(len(heard) + 1))
    for i, a in enumerate(said, 1):
        before, row[0] = row[0], i
        for j, b in enumerate(heard, 1):
            before, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, before + (a != b))
    return row[-1]


def _wait():
    with _turn:
        time.sleep(max(0, _next[0] - time.time()))
        _next[0] = time.time() + EACH


def ask(desk, case):
    sound = voices.path_of(case["say"], case["language"])
    _wait()
    settings = json.dumps(dict(conf=providers.hearing(case["language"]), sound=str(sound)))
    trial = ["node", str(AGENT / "hearing" / "trial.mjs")]
    told = json.loads(subprocess.run(trial, input=settings, capture_output=True, text=True, timeout=60).stdout or "{}")
    if not told.get("text"):
        return Result(None, told.get("error") or "the ear did not start")
    misses = min(wrong(words(right), words(told["text"])) for right in (case["say"], *case.get("also", ())))
    return Result(misses == 0, f"{misses} of {len(words(case['say']))} words: {told['text']}", told["seconds"])
