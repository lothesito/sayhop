"""A computer that does not exist: its programs, windows and tabs come from cases/<language>/world.json."""

import threading
from types import SimpleNamespace
from unittest import mock

from engine.ledger import Ledger
from platforms import here
from platforms.base import Program, Tab, Window
from sayhop import questions as Q
from sayhop.judge import Judge
from sayhop.routes import Routes

done = lambda *_: True
IN_FRONT = ("assistant", "spotify", "firefox")  # when a case does not say it, from front to back


class Watched(Judge):
    """The product takes a failure as «no». Here it has to be told apart."""

    broken = None

    def ask(self, *a, **k):
        try:
            return super().ask(*a, **k)
        except Exception as x:
            self.broken = type(x).__name__
            raise


class Desk:
    def __init__(self, world):
        self.world, self.names = world, world["programs"]
        self.ledger = Ledger()
        self._one = threading.Lock()

    def _program(self, key):
        """In the file, its name. Or its name and what it is, when many people do not call it by its name."""
        told = self.names[key]
        name, about = (told, "") if isinstance(told, str) else told
        return Program(name, about, key, done)

    def _windows(self, keys):
        shown = [self.world["windows"][k] for k in keys]
        return [Window(i + 1, name.lower().replace(" ", "-"), name, title, 10 - i, (1800, 1000)) for i, (name, title) in enumerate(shown)]

    def _desktop(self, windows):
        offered = {k: done for k in Q.WINDOW}
        return SimpleNamespace(
            windows=lambda: windows,
            focused=lambda: windows[0],
            find=lambda i: next(w for w in windows if w.id == i),
            opener=lambda w: None,
            window_actions=lambda: offered,
            workspace_actions=lambda: {},
            spaces=lambda: [],
        )

    def routes(self, windows=IN_FRONT, few=False, before=None):
        """The routes of the product, on this computer. `few` is one with only what comes with the system."""
        open_ones = self._windows(windows)
        keys = {*self.world["few"], *(set(windows) & set(self.names))} if few else self.names
        browsers = [self._program(k) for k in self.world["browsers"]]
        tabs = [Tab(browsers[0], title, url, done) for title, url in self.world["tabs"].values()]
        with (
            self._one,
            mock.patch.multiple(
                here,
                desktop=self._desktop(open_ones),
                programs=lambda: [self._program(k) for k in keys],
                browsers=lambda: browsers,
                actions=lambda: {k: done for k in Q.SYSTEM},
            ),
        ):
            routes = Routes(Watched(self.ledger), lambda: before or "")
        routes.pages = tabs
        return routes

    def called(self, routes, to):
        """The name that the cases give to a destination."""
        number = int(to[1:]) if to[0] in "pv" and to[1:].isdigit() else None
        if number is None:
            return {"aqui": "here"}.get(to, to).replace("suena_", "music:")
        name = routes.programs[number].app if to[0] == "p" else routes.desktop.find(number).app
        return name


def playing():
    """Spotify can play by itself, on any computer that runs this."""
    return mock.patch.object(here, "players", lambda: {"spotify": done})
