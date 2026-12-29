"""With which browser, in which tab, and whether a phrase needs the one before to make sense."""

import time

from sayhop.settings import MANY
from sayhop.steps import Finished

from .cases import Result


def ask(desk, case):
    before = str(Finished(case["before"][0], "", case["before"][1], 0)) if "before" in case else None
    routes = desk.routes(("assistant", "firefox"), before=before)
    began = time.perf_counter()
    thought = routes.think(case["say"])
    way = thought.way(20)
    if before:
        got = Result((way.follows >= MANY) == case["follows"], f"it depends {way.follows:.2f}", time.perf_counter() - began)
    else:
        named, sure = way.about.get("navegador", ("ninguno", 0))
        browser = routes.browsers[int(named[1:])].app if named != "ninguno" and sure >= MANY else None
        tab = thought.tab(20)
        tab = next((key for key, (title, _) in desk.world["tabs"].items() if tab and tab.title == title), None)
        to = desk.called(routes, way.to)
        there = to == "web" or to == case["browser"] and max(way.more, way.many) >= MANY  # going to that browser first is also right
        right = there and (browser, tab) == (case["browser"], case["tab"])
        got = Result(right, f"{to}, browser {browser}, tab {tab}", time.perf_counter() - began)
    return Result(None, routes.judge.broken) if routes.judge.broken else got
