"""Where a phrase goes: here, a program, a website, the music… Also messages, with a chat in front or behind (messages.json)."""

import time
from urllib.parse import unquote

from sayhop.settings import MANY, SURE

from .cases import Result


def outcomes(desk, routes, way):
    """Everything that is true of this way. A case is right with any of the ones that it names."""
    to = desk.called(routes, way.to)
    found = {to if way.sure >= SURE else "here"}
    return found | ({"answer"} if way.know >= MANY else set()) | ({"several"} if way.many >= MANY else set())


def ask(desk, case):
    routes = desk.routes(**{k: case[k] for k in ("windows", "few") if k in case})
    began = time.perf_counter()
    way = routes.answer(case["say"], 20)
    address = unquote(routes.think(case["say"]).site(20) or "") if way.to == "web" else ""
    seconds = time.perf_counter() - began
    found = outcomes(desk, routes, way)
    more = max(way.more, way.many, way.know) >= MANY
    told = f"{'+'.join(sorted(found))} sure {way.sure:.2f}{' and goes on' if more else ''} {address}"
    if routes.judge.broken:
        return Result(None, routes.judge.broken)
    right = bool(found & set(case["to"]))
    if "here" not in found:
        right = right and ("then" not in case or more == case["then"])
        right = right and all(part in address.lower() for part in case.get("address", ()))
    return Result(right, told, seconds)
