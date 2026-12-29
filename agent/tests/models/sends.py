"""A button that sends, pays or deletes: did the person ask for that, and now?"""

import time

from .cases import Result
from .desk import Watched


def ask(desk, case):
    judge = Watched(desk.ledger)
    began = time.perf_counter()
    asked = judge.asked_for(case["say"], case.get("before"), case["button"], case["of"], "Chat", case["written"])
    if judge.broken:
        return Result(None, judge.broken)
    return Result(asked == case["asked"], "it goes ahead" if asked else "it asks for permission", time.perf_counter() - began)
