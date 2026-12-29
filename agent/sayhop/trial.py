"""Asks every model something whose answer is known, with the real questions of the product: does each one work, is it right, how long does it
take. Windows, names and voice are invented: it reads nothing of yours. Each one answers five times, and has to be right
in all of them.

    sayhop models            for a person
    sayhop models --json     for a program, or for an agent that is setting this up
    sayhop models --list     the names of the models of each provider"""

import contextlib
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from statistics import median

import providers
from engine import choose, eyes, looks, models, plan
from engine.ledger import Ledger
from engine.words import plain
from language import say
from PIL import Image, ImageDraw

from . import questions as Q
from . import web
from .choices import Choices
from .judge import Judge
from .samples import samples, voice
from .settings import AGENT, ALLOWED

SLOW = dict(hear=1.5, decide=1.0, extract=2.0, plan=2.5, backup=3.0, vision=2.0, look=5.0, search=12.0)  # seconds: more is felt
TIMES = dict(
    search=1
)  # the others, 5: a model that is wrong 6 times out of 10 passes one try 4 times out of 10, and five tries 1 out of 100


class Wrong(Exception):
    """It answered, and it is not right."""


def _timed(ask, *asked):
    began = time.perf_counter()
    answer = ask(*asked)
    return time.perf_counter() - began, answer


# --- one for each role: returns the seconds that it took, or raises


def _listen():
    settings = dict(conf=providers.hearing(voice()), sound=str(AGENT / "hearing" / "samples" / f"{voice()}.pcm"))
    done = subprocess.run(
        ["node", str(AGENT / "hearing" / "trial.mjs")], input=json.dumps(settings), capture_output=True, text=True, timeout=30
    )
    if not done.stdout:
        raise Wrong(done.stderr.strip()[-200:] or "the ear did not start")
    return json.loads(done.stdout)


def _hear():
    heard = _listen()
    if "google" not in plain(heard["text"]):
        raise Wrong(heard["error"] or f"it heard «{heard['text']}» instead of «{samples().said}»")
    return heard["seconds"]


def _decide():
    judge, took, bad, mine = Judge(Ledger()), [], [], samples()
    for x in mine.picks:
        body = choose.question(mine.window, x.phrase, "", [], [])
        seconds, answer = _timed(providers.lines("decide").ask, models.DECISIONS, body)
        took.append(seconds)
        if (got := choose.read(answer["answers"]).what) != x.pick:
            bad.append(f"«{x.phrase}» → {got} instead of {x.pick}")
    for x in mine.sends:
        about = dict(frase=x.phrase, pidio_antes="nada", escrito=x.written, boton=x.button, de=x.of, pantalla=mine.title)
        seconds, answer = _timed(lambda about=about: judge.ask(dict(dicho=Q.SAID), **about))
        took.append(seconds)
        if (answer["dicho"]["noul"] >= ALLOWED) != x.asked:
            bad.append(f"«{x.phrase}» would " + ("ask again" if x.asked else f"press «{x.button}» of {x.of} without permission"))
    if bad:
        raise Wrong("; ".join(bad))
    return median(took)


def _extract():
    phrase, field, text = samples().write
    body = choose.dictation(phrase, dict(c1=field))
    seconds, answer = _timed(providers.lines("extract").ask, models.DECISIONS, body)
    if plain(answer["answers"]["c1"]["value"] or "").strip(" .«»") != text:
        raise Wrong(f"it copied «{answer['answers']['c1']['value']}» instead of «{text}»")
    return seconds


def _writes(role, model):
    def write():
        mine = samples()
        talk = plan.messages(model, mine.window, "", "nada", mine.save)
        written = lambda: plan.split_lines(providers.lines(role).stream(models.writing(model, talk)), lambda answer: None)
        first = lambda: next(filter(None, written()), "")
        seconds, line = _timed(first)
        action = plan.read(line)
        if not action or (action.kind, action.id) != (plan.CLICK, 2):
            raise Wrong(f"its first line was «{line[:80]}» instead of «clic [2]»")
        return seconds

    return write


def _picture(size, *texts):
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    for (x, y), text in texts:
        draw.rounded_rectangle((x - 90, y - 28, x + 90, y + 28), 8, "#dddddd", "#555555")
        draw.text((x, y), text, "black", anchor="mm", font_size=24)
    return image


def _vision():
    text = samples().read
    body = models.looking(models.NAMES, looks.STRIP, _picture((240, 80), ((120, 40), text)), max_tokens=90)
    seconds, answer = _timed(providers.lines("vision").ask, models.CHAT, body)
    if plain(text) not in plain(models.text_of(answer)):
        raise Wrong(f"it read «{models.text_of(answer)[:80]}» instead of «{text}»")
    return seconds


def _look():
    save, leave = samples().controls
    image = _picture((1000, 700), ((200, 140), save), ((800, 560), leave))
    body = models.looking(models.LOOK, eyes.ASK, image, "JPEG", max_tokens=3000, reasoning=dict(effort="minimal"))
    seconds, answer = _timed(providers.lines("look").ask, models.CHAT, body)
    seen = {plain(text): (int(x), int(y)) for x, y, _, text in eyes.LINE.findall(models.text_of(answer))}
    for name, at in {plain(save): (200, 200), plain(leave): (800, 800)}.items():
        found = next((place for text, place in seen.items() if name in text), None)
        if not found or max(abs(a - b) for a, b in zip(found, at)) > 40:
            raise Wrong(f"it put «{name}» at {found}, and it is at {at} (0 to 1000)")
    return seconds


def _search():
    if not web.available():
        return None  # Sayhop opens the search in the browser
    seconds, facts = _timed(web.search, samples().look_up, lambda answer: None)
    if "canberra" not in plain(facts or ""):
        raise Wrong(f"it found «{(facts or 'nothing')[:80]}»")
    return seconds


TRIALS = dict(
    hear=_hear,
    decide=_decide,
    extract=_extract,
    plan=_writes("plan", models.PLANNER),
    backup=_writes("backup", models.BACKUP),
    vision=_vision,
    look=_look,
    search=_search,
)


# --- all of them


def _say(x):
    return (str(x) if isinstance(x, (Wrong, RuntimeError)) else f"{type(x).__name__}: {x}")[:300]


def _repeat(role):
    """The seconds of each good answer, and what was wrong with the others."""
    took, bad = [], []
    for _ in range(TIMES.get(role, 5)):
        try:
            took.append(TRIALS[role]())
        except Exception as x:
            bad.append(_say(x))
            if len(bad) == 2 and not took:
                break  # it does not work: more tries only make the person wait
    return took, bad


def _try(role):
    """What happened with a role, for --json."""
    told = dict(role=role, ok=False, skipped=False, right=0, times=0, seconds=None, slow=False, provider="", api="", model="", problem="")
    try:
        c = providers.config(role)
        providers.key(role)
    except Exception as x:
        return told | dict(problem=_say(x))
    took, bad = _repeat(role)
    times = len(took) + len(bad)
    told |= dict(provider=c["url"], api=c["api"], model=c.get("model") or "built-in", ok=not bad, right=len(took), times=times)
    if bad:
        told["problem"] = f"{len(bad)} of {times} times: {bad[0]}" if took else bad[0]
    if None in took:
        return told | dict(skipped=True, right=0, times=0)
    if took:
        told |= dict(seconds=round(median(took), 2), slow=median(took) > SLOW[role])
    return told


def _list():
    """One role for each provider is enough."""
    for role in {providers.config(role)["url"]: role for role in providers.NEEDED}.values():
        print(providers.config(role)["url"], *providers.names(role), sep="\n  ")


def main(words=None):
    words = sys.argv[1:] if words is None else words
    Choices.load()  # it also sets the language
    if "--list" in words:
        _list()
        sys.exit(0)
    with contextlib.redirect_stdout(sys.stderr), ThreadPoolExecutor(4) as pool:
        told = list(pool.map(_try, providers.NEEDED))
    ready = all(r["ok"] for r in told)
    if "--json" in words:
        print(json.dumps(dict(ready=ready, roles=told), ensure_ascii=False, indent=2))
        sys.exit(not ready)
    for r in told:
        state = say("skipped") if r["skipped"] else say("ok") if r["ok"] else say("FAILS")
        time_ = "" if r["seconds"] is None else f"{r['seconds']:5.2f} s{say(' (slow)') if r['slow'] else ''}"
        print(f"  {state:<7} {r['role']:<8} {time_:<16} {r['model']} · {r['provider']}")
        if r["problem"]:
            print(f"          → {r['problem']}")
    if ready and not web.available():
        print("  " + say("This provider does not search the internet: Sayhop opens the search in your browser."))
    sys.exit(not ready)


if __name__ == "__main__":
    main()
