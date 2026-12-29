"""The synthetic voices of the spoken test. Makes the ones that are missing:   python3 -m tests.voices"""

import array
import hashlib
import random
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import providers

FOLDER = Path(__file__).parent / "voices"
VOICES = [
    *(("elevenlabs/eleven-v4-turbo", name) for name in ("sarah", "george", "adam", "alice")),
    *(("google/gemini-3.8-flash-tts", name) for name in ("Kore", "Puck")),
    ("inworld/inworld-tts-2-flash", "Diego"),
]
QUIET = 350  # a peak under this is silence
STEP = 240  # samples: 10 ms
LATER = 4  # seconds


def voice_of(phrase):
    return random.Random(phrase).choice(VOICES)  # always the same one


def path_of(phrase):
    model, name = voice_of(phrase)
    return FOLDER / (hashlib.md5((model + name + phrase).encode()).hexdigest() + ".pcm")


def said(phrases):
    """The sound of a phrase. «a | b» is a person who says something else a moment later, and «a || b», when the computer already works."""
    moment, later = b"\0" * 14400, b"\0" * 48000 * LATER
    return later.join(moment.join(path_of(phrase).read_bytes() for phrase in part.split(" | ")) for part in phrases.split(" || "))


def make(phrase):
    """Answers whether it had to be made."""
    path, (model, name) = path_of(phrase), voice_of(phrase)
    if path.exists():
        return False
    for _ in range(4):
        sound = providers.lines("speech").read("/audio/speech", dict(model=model, voice=name, input=phrase, response_format="pcm"))
        if len(sound) > 4000:
            break
    else:
        raise RuntimeError(f"no voice for «{phrase}»")
    path.write_bytes(_without_silence(array.array("h", sound[: len(sound) // 2 * 2])).tobytes())
    return True


def _without_silence(samples):
    """At both ends: the clock of the test starts when the voice ends."""
    first, last = 0, len(samples)
    loud = lambda at: max(map(abs, samples[at : at + STEP])) >= QUIET
    while last > 10 * STEP and not loud(last - STEP):
        last -= STEP
    while first < last - 10 * STEP and not loud(first):
        first += STEP
    return samples[first:last]


if __name__ == "__main__":
    from .desktop import CASES

    phrases = sorted({phrase for _, _, orders in CASES.values() for order in orders for phrase in re.split(r" \|\|? ", order[0])})
    providers.key("speech")
    FOLDER.mkdir(exist_ok=True)
    with ThreadPoolExecutor(10) as pool:
        print("new voices:", sum(pool.map(make, phrases)), "of", len(phrases))
