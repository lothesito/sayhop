"""Orders that are not about an element of the window: where they go, and how they are carried out."""

import re
import threading
import time
from dataclasses import dataclass, field
from urllib.parse import quote

from engine.privacy import is_private
from engine.words import bare
from platforms import here

from . import questions as Q
from .arrange import Arrange
from .settings import MANY, SURE

GROUP = 90  # Jev takes a limited number of options per question, so the programs go in groups


@dataclass(frozen=True)
class Way:
    """Where an order goes."""

    to: str = "aqui"
    sure: float = 0
    more: float = 0  # how likely it is that something is left to do after opening that
    many: float = 0  # how likely it is that it needs several programs
    know: float = 0  # how likely it is that the person wants an answer in words
    about: dict = field(default_factory=dict)  # which window and which workspace: (choice, certainty)


def address(site):
    """«youtube» is a search; «youtube punto com» is an address."""
    site = site.strip()
    u = re.sub(r"^https?://", "", site.lower()).replace(" punto ", ".").replace(" ", "") if "." in site or " punto " in site.lower() else ""
    return (
        ("http://" if site.lower().startswith("http://") else "https://") + u
        if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(/[^\s\"'<>]*)?", u)
        else "https://www.google.com/search?q=" + quote(site)
    )


def is_window(route):
    return route[0] == "v" and route[1:].isdigit()


def is_program(route):
    return route[0] == "p" and route[1:].isdigit()


def opens_something(route):
    return route == "web" or is_window(route) or is_program(route)


class Thought:
    """What is worked out about a phrase in the background: where it goes and, in case it is a website, which one. Both at once: the second costs almost nothing, and asking it later would be one more wait."""

    def __init__(self, phrase, route, site):
        self._way = self._ask(route, phrase)
        self._site = self._ask(site, phrase)

    def _ask(self, what, phrase):
        box = []

        def work():
            try:
                box.append(what(phrase))
            except Exception as x:
                print("thinking:", type(x).__name__, str(x)[:120], flush=True)

        job = threading.Thread(target=work, daemon=True)
        job.start()
        return job, box

    def _answer(self, asked, wait):
        job, box = asked
        job.join(wait)
        return box[0] if box else None

    @property
    def thinking(self):
        return self._way[0].is_alive()

    def way(self, wait):
        return self._answer(self._way, wait) or Way()

    def site(self, wait=4):
        return self._answer(self._site, wait)


class Routes:
    def __init__(self, judge):
        self.judge = judge
        self.desktop = here.desktop
        self.later, self.latest = {}, None
        self.lock = threading.Lock()
        self.arrange = Arrange()
        self.actions = {"cerrar_aviso": self._close_dialog, **here.actions()}
        self.programs = self._programs()
        self.known = {n.lower(): p for p in self.programs for n in (p.alias, p.app) if n}

    def _programs(self):
        names = {}
        for p in here.programs():
            if not is_private(p.app + p.name):
                names.setdefault(p.name, p)
        return list(names.values())

    def called(self, w):
        """How a person calls a window: a program may say «kwrite» of itself and be the text editor for everybody else."""
        p = self.known.get(w.app.lower())
        return w.name if not p else f"{p.name} ({p.about[:60]})" if p.about else p.name

    # --- where does it go
    def options(self):
        """The question of the route and the ones about it."""
        now = self.desktop.focused()
        offered = {k: v for k, v in Q.SYSTEM.items() if k in self.actions}
        if not (now and self.desktop.opener(now)):
            offered.pop("cerrar_aviso", None)
        others = {}
        for w in sorted(self.desktop.windows(), key=lambda w: -w.focused_at):
            if (not now or w.id != now.id) and w.app:
                others.setdefault(w.app, w)
        others = list(others.values())
        options = {
            "aqui": Q.HERE,
            **Q.BUILT_IN,
            **offered,
            **self.arrange.routes(),
            **{f"v{w.id}": Q.window(self.called(w)) for w in others},
            "programa": Q.PROGRAM,
        }
        return now, dict(
            ruta=dict(type="choice", instructions=Q.ROUTE, criteria=options),
            mas=Q.MORE,
            varios=Q.MANY,
            saber=Q.KNOW,
            **self.arrange.questions(now, others, self.called),
        )

    def think(self, phrase):
        """Starts to work out the route of a phrase in the background: the person may still be talking."""
        key = bare(phrase)
        with self.lock:
            if key not in self.later:
                self.later[key] = self.latest = Thought(phrase, self.route, self.judge.site)
            return self.later[key]

    def early(self, phrase):
        """With words that may still change: often they are the last ones. One phrase at a time."""
        if not (self.latest and self.latest.thinking):
            self.think(phrase)

    def answer(self, phrase, wait=4):
        return self.think(phrase).way(wait)

    def reset(self):
        self.later = {}

    def settled(self, phrase):
        """Is it already clear that it is a question, or that the order goes somewhere else, and that nothing is missing?"""
        way = self.answer(phrase)
        if way.know >= 0.9 and way.many < MANY:
            return True
        return (
            way.to != "aqui" and way.sure >= SURE and max(way.more, way.many, way.know) < MANY and not self.arrange.lacks(way.to, way.about)
        )

    def route(self, phrase):
        """Any failure means «this window»."""
        try:
            now, asked = self.options()
            names = [p.name for p in self.programs]
            for g in range(0, len(names), GROUP):
                asked[f"cual{g}"] = dict(
                    type="choice",
                    instructions=Q.WHICH,
                    criteria={**{f"p{i}": n for i, n in enumerate(names[g : g + GROUP], g)}, "ninguno": Q.NONE},
                )
            answers = self.judge.ask(asked, frase=phrase, ventana_actual=self.called(now) if now and now.app else "ninguna")
            route = answers["ruta"]["choice"]
            sure = answers["ruta"]["probabilities"].get(route, 0)
            if route == "programa":
                route, sure = self._program(phrase, answers, sure)
            about = {
                k: (answers[k]["choice"], answers[k]["probabilities"].get(answers[k]["choice"], 0))
                for k in ("sobre", "espacio")
                if k in answers
            }
            if (
                route in self.arrange.does and route != "cerrar"
            ):  # «maximize» and «full screen» share the votes, and so does going to that same window
                p = answers["ruta"]["probabilities"]
                sure = sum(p.get(k, 0) for k in {*self.arrange.does, about["sobre"][0]} - {"cerrar"})
            return Way(route, sure, answers["mas"]["noul"], answers["varios"]["noul"], answers["saber"]["noul"], about)
        except Exception as x:
            print("route:", type(x).__name__, str(x)[:120], flush=True)
            return Way()

    def _program(self, phrase, answers, sure):
        groups = [a for k, a in answers.items() if k.startswith("cual")]
        found = [(a["probabilities"].get(a["choice"], 0), a["choice"]) for a in groups if a["choice"] != "ninguno"]
        p, name = max(found, default=(0, "aqui"))
        if len(found) > 1:
            p, name = self._final(phrase, groups, (p, name))
        if name == "aqui":  # not installed by that name: it is a window
            name, p = max(
                ((k, sure + v) for k, v in answers["ruta"]["probabilities"].items() if is_window(k)), key=lambda x: x[1], default=(name, 0)
            )
        return name, p if is_window(name) else sure if p >= 0.35 else 0  # with two calculators either one will do

    def _final(self, phrase, groups, best):
        """Certainties from different groups do not compare: two calculators in one group share the votes. The best of each group meet in one question."""
        finalists = sorted(((v, k) for a in groups for k, v in a["probabilities"].items() if k != "ninguno" and v >= 0.05), reverse=True)[
            :12
        ]

        def what(k):
            p = self.programs[int(k[1:])]
            return p.name + (f": {p.about[:90]}" if p.about else "")

        a = self.judge.ask(
            dict(cual=dict(type="choice", instructions=Q.WHICH_FINAL, criteria={**{k: what(k) for _, k in finalists}, "ninguno": Q.NONE})),
            frase=phrase,
        )["cual"]
        return (a["probabilities"].get(a["choice"], 0), a["choice"]) if a["choice"] != "ninguno" else best

    # --- do it
    def go(self, way, phrase, hands, screen, allow):
        """Carries it out. Returns what to tell the person, or something false."""
        route = way.to
        if self.arrange.handles(route):
            return self.arrange.go(route, way.about, allow)
        if route in self.actions:
            return self.actions[route]()
        if is_window(route):
            return self.desktop.focus(int(route[1:])) and "Cambié de ventana"
        if is_program(route):
            return self._open(self.programs[int(route[1:])])
        if route == "web":
            if not (site := self.think(phrase).site() or self.judge.site(phrase)):
                return None
            here.open_url(address(site))
            return f"Abrí {site}"
        if not screen:
            return None
        middle = dict(op="scroll", x=screen.w / 2, y=screen.h * 0.6)
        orders = dict(
            bajar={**middle, "dy": 8},
            subir={**middle, "dy": -8},
            atras=dict(op="tecla", teclas=here.back_keys),
            enter=dict(op="tecla", teclas=["enter"]),
        )
        return hands(**orders[route])["ok"] and "Listo"

    def _open(self, program):
        w = next((w for w in self.desktop.windows() if program.owns(w)), None)
        if w:
            return self.desktop.focus(w.id) and f"Pasé a {program.name}"
        return program.launch() and f"Abrí {program.name}"

    def _close_dialog(self):
        if not (w := self.desktop.focused()):
            return None
        before = self.desktop.opener(w)
        done = self.desktop.close(w.id)
        time.sleep(0.3)
        if before and not self.desktop.find(w.id):
            self.desktop.focus(before.id)  # back to where the person was
        return done and "Listo"
