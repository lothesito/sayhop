"""What the planner writes for one window. What the person reads has to be in their language, whatever the language of the screen."""

import time

from engine import plan

from .cases import Result
from .speaks import speaks

READ = (plan.MISSING, plan.ASK)


def ask(desk, case):
    began = time.perf_counter()
    lines = list(plan.Planner(desk.ledger).plan("\n".join(case["shows"]), "", "nada", case["say"]))
    seconds = time.perf_counter() - began
    actions = [action for line in lines if (action := plan.read(line))]
    if not actions:
        return Result(None, "no answer")
    last = actions[-1]
    done = {(a.kind, a.id) for a in actions}
    right = (
        last.kind in case["next"]
        and all(tuple(x) in done for x in case.get("does", ()))
        and not any(tuple(x) in done for x in case.get("never", ()))
    )
    mixed = last.kind in READ and speaks(last.text) not in (None, case["language"])
    return Result(right and not mixed, f"{' / '.join(lines)}{' (another language)' if mixed else ''}", seconds)
