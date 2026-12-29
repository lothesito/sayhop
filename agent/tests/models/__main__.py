"""Asks the real models questions whose answer is known, in each language, with the code of the product. Everything in them is invented.

    python3 -m tests.models                                  every group, in every language
    python3 -m tests.models --language en routes messages    some of them
    python3 -m tests.models --rounds 3                       each question three times: a model does not always say the same
    python3 -m tests.models --json                           for a program

It needs the key, a few cents, and about a minute for each round. The groups are the files of cases/en."""

import argparse
import contextlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from statistics import median

import language

from . import browsers, director, hearing, plan, routes, sends, window
from .cases import LANGUAGES, load
from .desk import Desk, playing

GROUPS = dict(routes=routes, messages=routes, browsers=browsers, sends=sends, window=window, plan=plan, director=director, hearing=hearing)
AT_ONCE = 8


def cases(spoken, group):
    """The questions of a group. Messages are asked twice: with many programs installed, and with a few. A window, once in each language:
    many people have their programs in another one."""
    found = load(spoken, group)
    if group == "window":
        found = [dict(case, shows=load(shown, group)["shows"]) for shown in LANGUAGES for case in found["cases"]]
    if group == "messages":
        found = [dict(case, few=few) for case in found for few in (False, True)]
    return [dict(case, language=spoken) for case in found]


def talk(spoken, desk, groups, rounds):
    """Everything that is asked in one language. The product speaks one at a time."""
    language.use(spoken)
    work = [(group, case) for group in groups for case in cases(spoken, group) for _ in range(rounds)]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        results = list(pool.map(lambda job: GROUPS[job[0]].ask(desk, job[1]), work))
    done = [(group, case, result) for (group, case), result in zip(work, results)]
    return [summary(spoken, group, [(case, r) for _, case, r in asked]) for group, asked in groupby(done, key=lambda d: d[0])]


def summary(spoken, group, asked):
    results = [r for _, r in asked]
    answered = [r for r in results if r.right is not None]
    failed = {}
    for case, r in asked:
        if r.right is False:
            failed.setdefault(case["id"], dict(id=case["id"], say=case["say"], times=0, got=r.got))["times"] += 1
    seconds = sorted(r.seconds for r in answered) or [0]
    return dict(
        language=spoken,
        group=group,
        right=sum(r.right for r in answered),
        of=len(answered),
        unanswered=len(results) - len(answered),
        median=round(median(seconds), 2),
        slowest=round(seconds[-1], 2),
        failed=list(failed.values()),
    )


def show(s):
    lost = f" · {s['unanswered']} without an answer" if s["unanswered"] else ""
    print(f"{s['language']}  {s['group']:<9} {s['right']:>3} of {s['of']:<3} · half in {s['median']} s, slowest {s['slowest']} s{lost}")
    for f in s["failed"]:
        print(f"      ✗×{f['times']} {f['id']}: «{f['say'][:70]}» → {f['got'][:150]}")


def main():
    parser = argparse.ArgumentParser(prog="tests.models", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("groups", nargs="*", metavar="group", help=", ".join(GROUPS))
    parser.add_argument("--language", choices=LANGUAGES, action="append")
    parser.add_argument("--rounds", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args()
    if unknown := set(options.groups) - set(GROUPS):
        parser.error(f"no group is called {', '.join(sorted(unknown))}: {', '.join(GROUPS)}")
    desks = {spoken: Desk(load(spoken, "world")) for spoken in options.language or LANGUAGES}
    with playing(), contextlib.redirect_stdout(sys.stderr):
        told = [s for spoken, desk in desks.items() for s in talk(spoken, desk, options.groups or GROUPS, options.rounds)]
    usd = sum(d.ledger.usd for d in desks.values())
    if options.json:
        return print(json.dumps(dict(groups=told, usd=round(usd, 4)), ensure_ascii=False, indent=2))
    for s in told:
        show(s)
    print(f"US$ {usd:.3f}")


if __name__ == "__main__":
    main()
