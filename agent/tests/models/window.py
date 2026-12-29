"""The first step in a window: which element, or why none."""

import time

import providers
from engine import choose, models

from .cases import Result


def ask(desk, case):
    body = choose.question("\n".join(case["shows"]), case["say"], "", [], [])
    began = time.perf_counter()
    try:
        answer = providers.lines("decide").ask(models.DECISIONS, body)
    except (providers.Refused, *providers.BROKEN) as x:
        return Result(None, type(x).__name__)
    desk.ledger.paid(answer)
    got = choose.read(answer["answers"])
    return Result(got.what in case["pick"], f"{got.what} sure {got.sure:.2f}", time.perf_counter() - began)
