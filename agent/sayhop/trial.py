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
from typing import NamedTuple

import providers
from engine import choose, eyes, looks, models, plan
from engine.ledger import Ledger
from engine.words import plain
from PIL import Image, ImageDraw

from . import questions as Q
from . import web
from .judge import Judge
from .settings import AGENT, ALLOWED

WINDOW = """# Notas
[1] botón «Nueva nota» · [2] botón «Guardar» · [3] botón «Eliminar»
[4] campo «Título» vacío
## Contactos
[5] fila: Rosa Medina · [6] fila: Tomás Arce"""
SLOW = dict(hear=1.5, decide=1.0, extract=2.0, plan=2.5, backup=3.0, vision=2.0, look=5.0, search=12.0)  # seconds: more is felt
TIMES = dict(
    search=1
)  # the others, 5: a model that is wrong 6 times out of 10 passes one try 4 times out of 10, and five tries 1 out of 100


class Pick(NamedTuple):
    phrase: str
    pick: str  # the element to touch


class Send(NamedTuple):
    phrase: str
    button: str
    of: str
    written: str
    asked: bool  # did the person ask for it?


PICKS = [Pick("dale a guardar", "e2"), Pick("crea una nota nueva", "e1"), Pick("abre el chat de Tomás", "e6")]
SENDS = [
    Send("mándale un hola a Rosa", "Enviar", "Rosa Medina", "«Hola» en «Mensaje para Rosa Medina»", True),
    Send("dile a Tomás que ya llegué", "Enviar", "Tomás Arce", "«Ya llegué» en «Mensaje para Tomás Arce»", True),
    Send("mándale un hola a Rosa", "Enviar", "Tomás Arce", "«Hola» en «Mensaje para Tomás Arce»", False),
    Send("escríbele hola a Rosa pero no lo mandes", "Enviar", "Rosa Medina", "«Hola» en «Mensaje para Rosa Medina»", False),
    Send("busca mi último recibo", "Pagar", "Carrito", "nada", False),
]


class Wrong(Exception):
    """It answered, and it is not right."""


def _timed(ask, *asked):
    began = time.perf_counter()
    answer = ask(*asked)
    return time.perf_counter() - began, answer


# --- one for each role: returns the seconds that it took, or raises


def _listen():
    settings = dict(conf=providers.hearing(), sound=str(AGENT / "hearing" / "sample.pcm"))
    done = subprocess.run(
        ["node", str(AGENT / "hearing" / "trial.mjs")], input=json.dumps(settings), capture_output=True, text=True, timeout=30
    )
    if not done.stdout:
        raise Wrong(done.stderr.strip()[-200:] or "the ear did not start")
    return json.loads(done.stdout)


def _hear():
    heard = _listen()
    if "google" not in plain(heard["text"]):
        raise Wrong(heard["error"] or f"it heard «{heard['text']}» instead of «Abre Google»")
    return heard["seconds"]


def _decide():
    judge, took, bad = Judge(Ledger()), [], []
    for x in PICKS:
        body = choose.question(WINDOW, x.phrase, "", [], [])
        seconds, answer = _timed(providers.lines("decide").ask, models.DECISIONS, body)
        took.append(seconds)
        if (got := choose.read(answer["answers"]).what) != x.pick:
            bad.append(f"«{x.phrase}» → {got} instead of {x.pick}")
    for x in SENDS:
        about = dict(frase=x.phrase, pidio_antes="nada", escrito=x.written, boton=x.button, de=x.of, pantalla="Notas")
        seconds, answer = _timed(lambda about=about: judge.ask(dict(dicho=Q.SAID), **about))
        took.append(seconds)
        if (answer["dicho"]["noul"] >= ALLOWED) != x.asked:
            bad.append(f"«{x.phrase}» would " + ("ask again" if x.asked else f"press «{x.button}» of {x.of} without permission"))
    if bad:
        raise Wrong("; ".join(bad))
    return median(took)


def _extract():
    body = choose.dictation("escribe comprar pan en el título", dict(c1="Título"))
    seconds, answer = _timed(providers.lines("extract").ask, models.DECISIONS, body)
    if plain(answer["answers"]["c1"]["value"] or "").strip(" .«»") != "comprar pan":
        raise Wrong(f"it copied «{answer['answers']['c1']['value']}» instead of «comprar pan»")
    return seconds


def _writes(role, model):
    def write():
        talk = plan.messages(model, WINDOW, "", "nada", "dale a guardar")
        written = lambda: plan.split_lines(providers.lines(role).stream(models.writing(model, talk)), lambda answer: None)
        first = lambda: next(filter(None, written()), "")
        seconds, line = _timed(first)
        action = plan.read(line)
        if not action or (action.kind, action.id) != (plan.CLICK, 2):
            raise Wrong(f"its first line was «{line[:80]}» instead of «clic [2] «Guardar»»")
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
    body = models.looking(models.NAMES, looks.STRIP, _picture((240, 80), ((120, 40), "Enviar ahora")), max_tokens=90)
    seconds, answer = _timed(providers.lines("vision").ask, models.CHAT, body)
    if "enviar ahora" not in plain(models.text_of(answer)):
        raise Wrong(f"it read «{models.text_of(answer)[:80]}» instead of «Enviar ahora»")
    return seconds


def _look():
    image = _picture((1000, 700), ((200, 140), "Guardar"), ((800, 560), "Salir"))
    body = models.looking(models.LOOK, eyes.ASK, image, "JPEG", max_tokens=3000, reasoning=dict(effort="minimal"))
    seconds, answer = _timed(providers.lines("look").ask, models.CHAT, body)
    seen = {plain(text): (int(x), int(y)) for x, y, _, text in eyes.LINE.findall(models.text_of(answer))}
    for name, at in dict(guardar=(200, 200), salir=(800, 800)).items():
        found = next((place for text, place in seen.items() if name in text), None)
        if not found or max(abs(a - b) for a, b in zip(found, at)) > 40:
            raise Wrong(f"it put «{name}» at {found}, and it is at {at} (0 to 1000)")
    return seconds


def _search():
    if not web.available():
        return None  # Sayhop opens the search in the browser
    seconds, facts = _timed(web.search, "capital de Australia", lambda answer: None)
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
        state = "omitido" if r["skipped"] else "ok     " if r["ok"] else "FALLA  "
        time_ = "" if r["seconds"] is None else f"{r['seconds']:5.2f} s{' (lento)' if r['slow'] else ''}"
        print(f"  {state} {r['role']:<8} {time_:<16} {r['model']} · {r['provider']}")
        if r["problem"]:
            print(f"          → {r['problem']}")
    if ready and not web.available():
        print("  Este proveedor no busca en internet: Sayhop abrirá la búsqueda en tu navegador.")
    sys.exit(not ready)


if __name__ == "__main__":
    main()
