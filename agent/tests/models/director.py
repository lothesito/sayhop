"""What comes next in an order that crosses programs, or that wants an answer. What the person reads has to be in their language."""

import time

from sayhop.director import NoAnswer, Scene, following

from .cases import Result
from .speaks import speaks

READ = ("responde", "pregunta", "señala")


def ask(desk, case):
    known = {k: case[k] for k in ("about", "before", "found", "done") if k in case}
    scene = Scene(case["say"], case["windows"], case["name"], case["seen"], **known)
    today, near = time.time(), {}
    for name, days in dict(ayer=-1, hoy=0, mañana=1).items():
        near[name] = time.strftime("%d/%m/%Y", time.localtime(today + 86400 * days))
    scene.seen = scene.seen.format(**near) if "{hoy}" in scene.seen else scene.seen
    began = time.perf_counter()
    try:
        what, text = following(scene, desk.ledger.paid)
    except NoAnswer:
        return Result(None, "no answer")
    seconds = time.perf_counter() - began
    right = what in case["next"] and (what == "espera" or case.get("has", "").lower() in text.lower())  # to wait says nothing
    mixed = what in READ and speaks(text) not in (None, case["language"])
    return Result(right and not mixed, f"{what}: {text}{' (another language)' if mixed else ''}", seconds)
