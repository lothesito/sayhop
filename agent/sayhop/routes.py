"""Orders that are not about an element of the window: where they go, and how they are carried out."""

import threading
import time
from dataclasses import dataclass, field, replace

from engine.privacy import is_hidden, is_private
from engine.words import bare
from language import say
from platforms import here

from . import questions as Q
from . import site
from .arrange import Arrange
from .settings import MANY, SURE

WAIT = 4  # seconds for an answer
PLAYS = "suena_"  # and the name of the program that plays
CLEAR = 0.9  # which program it is, without a second question
SERVES = 0.5  # an open window is enough for the order, and so are the programs of the last question together
TABS = 80  # open pages, for the model to choose
GROUP = 90  # Jev takes a limited number of options per question, so the programs go in groups


@dataclass(frozen=True)
class Way:
    """Where an order goes."""

    to: str = "aqui"
    sure: float = 0
    more: float = 0  # how likely it is that something is left to do after opening that
    many: float = 0  # how likely it is that it needs several programs
    know: float = 0  # how likely it is that the person wants an answer in words
    about: dict = field(default_factory=dict)  # which window, which workspace and which browser: (choice, certainty)
    follows: float = 0  # how likely it is that it needs what happened before to make sense


def is_window(route):
    return route[0] == "v" and route[1:].isdigit()


def is_program(route):
    return route[0] == "p" and route[1:].isdigit()


def opens_something(route):
    return route == "web" or is_window(route) or is_program(route)


def asks_more(way):
    return way.to == "web" and max(way.more, way.many, way.know) >= MANY


class Thought:
    """What is worked out about a phrase in the background: where it goes and, in case it is a website, its address. Both at once: the second costs almost nothing, and asking it later would be one more wait."""

    def __init__(self, phrase, route, site, whole, tab=None, follows=None):
        self._way = self._ask(route, phrase)
        self._site = self._ask(site, phrase)
        self._whole = self._ask(lambda phrase: self._is_whole(phrase, whole), phrase)
        self._tab = self._ask(lambda phrase: self._open_tab(phrase, tab), phrase) if tab else None
        self._follows = self._ask(follows, phrase) if follows else None

    def _open_tab(self, phrase, tab):
        way = self._answer(self._way, WAIT)
        return way and way.to == "web" and tab(phrase, way)

    def _is_whole(self, phrase, whole):
        way = self._answer(self._way, WAIT)
        return bool(way and asks_more(way) and (url := self.site()) and whole(phrase, url))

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
        """An address may already carry everything that was asked: then nothing is left to do after opening it."""
        way = self._answer(self._way, wait) or Way()
        if self._follows:
            way = replace(way, follows=self._answer(self._follows, wait) or 0)
        return replace(way, more=0, many=0, know=0) if asks_more(way) and self._answer(self._whole, wait) else way

    def site(self, wait=WAIT):
        return self._answer(self._site, wait)

    def tab(self, wait=WAIT):
        """The page that is already open and is the one that the person wants."""
        return self._tab and self._answer(self._tab, wait)


class Routes:
    pages = None  # the ones that are open, once this order has read them

    def __init__(self, judge, recent=lambda: ""):
        self.judge = judge
        self.recent = recent  # what the person said and what was done just before
        self.browsers = here.browsers()
        self.desktop = here.desktop
        self.later, self.latest = {}, None
        self.reading = threading.Lock()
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

    def named(self, w):
        """The name of the program of a window, for the person to read."""
        p = self.known.get(w.app.lower())
        return p.name if p else w.name

    def called(self, w):
        """How a person calls a window, for a model: a program may say «kwrite» of itself and be the text editor for everybody else."""
        p = self.known.get(w.app.lower())
        return w.name if not p else f"{p.name} ({p.about[:60]})" if p.about else p.name

    def _in_front(self, w):
        """What the person has before their eyes, as far as its title says it."""
        shows = w.title and not is_private(w.app + w.name) and not is_hidden(w.title)
        return Q.in_front(self.called(w), w.title) if shows else self.called(w)

    def _names(self):
        """What can be opened by its name. A program brings its window when it is already open, so a window only goes by itself when no program owns it."""
        alone = {w.app: w for w in self.desktop.windows() if w.app and not any(p.owns(w) for p in self.programs)}
        return [
            *((f"p{i}", p.name) for i, p in enumerate(self.programs)),
            *((f"v{w.id}", Q.window(self.called(w))) for w in alone.values()),
        ]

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
            "mensaje": Q.MESSAGE,  # it is also something to do here, but told apart nobody confuses it with opening a chat
            "nada": Q.NOTHING,
            **Q.BUILT_IN,
            **offered,
            **{PLAYS + name: Q.player(name) for name in here.players()},
            **self.arrange.routes(),
            "programa": Q.PROGRAM,
        }
        return now, dict(
            ruta=dict(type="choice", instructions=Q.ROUTE, criteria=options),
            mas=Q.MORE,
            varios=Q.MANY,
            saber=Q.KNOW,
            **self._which_open(now, others),
            **self._which_browser(),
            **self.arrange.questions(now, others, self.called),
        )

    def _which_open(self, now, others):
        """Which of the other open windows serves. Among a hundred programs the name decides: a message went to «SMS» with a chat open just behind.
        A browser serves for everything, so it is not offered: its pages have their own question."""
        found = {}
        for w in others:
            owner = next((i for i, p in enumerate(self.programs) if p.owns(w)), None)
            same = now and owner is not None and self.programs[owner].owns(now)
            if not (same or is_private(w.app + w.name) or any(b.owns(w) for b in self.browsers)):
                found.setdefault(f"v{w.id}" if owner is None else f"p{owner}", Q.window(self.called(w)))
        return dict(abierta=dict(type="choice", instructions=Q.SERVES, criteria={**found, "ninguna": Q.NOT_OPEN})) if found else {}

    def _which_browser(self):
        if len(self.browsers) < 2:
            return {}
        names = {f"n{i}": b.name for i, b in enumerate(self.browsers)}
        return dict(navegador=dict(type="choice", instructions=Q.BROWSER, criteria={**names, "ninguno": Q.ANY_BROWSER}))

    def _browser(self, way):
        """The one that the person names, or the one in front. None is the usual one."""
        name, sure = way.about.get("navegador", ("ninguno", 0))
        if name != "ninguno" and sure >= MANY:
            return self.browsers[int(name[1:])]
        now = self.desktop.focused()
        return next((b for b in self.browsers if now and b.owns(now)), None)

    def _tab(self, phrase, way):
        """The tab to go to, if what the person asks for is already open."""
        browser = self._browser(way)
        named = way.about.get("navegador", ("ninguno", 0))[0] != "ninguno"
        open_ones = self._tabs([browser] if browser and named else self.browsers)
        return self.judge.tab(phrase, open_ones) if open_ones else None

    def _tabs(self, browsers):
        """The pages that are open. They are read once for each order, and not each time that the person adds a word."""
        with self.reading:
            if self.pages is None:
                self.pages = here.tabs([b for b in self.browsers if not is_private(b.app + b.name)]) if self.browsers else []
        return [t for t in self.pages if t.browser in browsers][:TABS]

    def think(self, phrase):
        """Starts to work out the route of a phrase in the background: the person may still be talking."""
        key = bare(phrase)
        with self.lock:
            if key not in self.later:
                before = self.recent()
                follows = before and (lambda phrase: self.judge.follows(phrase, before))
                self.later[key] = self.latest = Thought(phrase, self.route, self.site, self.judge.whole, self._tab, follows)
            return self.later[key]

    def early(self, phrase):
        """With words that may still change: often they are the last ones. One phrase at a time."""
        if not (self.latest and self.latest.thinking):
            self.think(phrase)

    def answer(self, phrase, wait=WAIT):
        return self.think(phrase).way(wait)

    def site(self, phrase):
        """The address to open, if the phrase asks for one."""
        return site.write(phrase, self.judge.ledger.paid) or (name := self.judge.site(phrase)) and site.address(name)

    def reset(self):
        self.later, self.pages = {}, None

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
            names = self._names()
            for g in range(0, len(names), GROUP):
                asked[f"cual{g}"] = dict(type="choice", instructions=Q.WHICH, criteria={**dict(names[g : g + GROUP]), "ninguno": Q.NONE})
            answers = self.judge.ask(
                asked,
                frase=phrase,
                ventana_actual=self._in_front(now) if now and now.app else "ninguna",
                programas=", ".join(p.name for p in self.programs),
            )
            route = answers["ruta"]["choice"]
            votes = answers["ruta"]["probabilities"]
            sure = votes.get(route, 0)
            if route in ("nada", "mensaje"):
                route = "aqui"
            named = 1
            if route in ("web", "programa"):  # there is something to open either way, so the two do not compete
                if sure < SURE or route == "programa":
                    route, named = self._program(phrase, answers, {k: v for k, v in asked.items() if k == "abierta"})
                sure = named * (votes.get("web", 0) + votes.get("programa", 0))
            about = {
                k: (answers[k]["choice"], answers[k]["probabilities"].get(answers[k]["choice"], 0))
                for k in ("sobre", "espacio", "navegador")
                if k in answers
            }
            if (
                route in self.arrange.does and route != "cerrar"
            ):  # «maximize» and «full screen» share the votes, and so does going to that same window
                sure = sum(votes.get(k, 0) for k in {*self.arrange.does, about["sobre"][0]} - {"cerrar"})
            return Way(route, sure, answers["mas"]["noul"], answers["varios"]["noul"], answers["saber"]["noul"], about)
        except Exception as x:
            print("route:", type(x).__name__, str(x)[:120], flush=True)
            return Way()

    def _serves(self, answers):
        a = answers.get("abierta")
        return a and a["choice"] != "ninguna" and a["probabilities"].get(a["choice"], 0) >= SERVES and a["choice"]

    def _program(self, phrase, answers, asked):
        """Which program or window, and whether it is clear (1 or 0). What is not here may have a website."""
        if serves := self._serves(answers):
            return serves, 1
        votes = [(v, k) for q, a in answers.items() if q.startswith("cual") for k, v in a["probabilities"].items() if k != "ninguno"]
        finalists = [(v, k) for v, k in sorted(votes, reverse=True) if v >= 0.05][:12]
        if not finalists:
            return "web", 1
        if len(finalists) == 1 and finalists[0][0] >= CLEAR:
            return finalists[0][1], 1
        v, k = self._final(phrase, {k: v for v, k in finalists}, asked)
        return ("web", 1) if k == "ninguno" or k[0] == "t" else (k, int(v >= 0.35))  # with two calculators either one will do

    def _final(self, phrase, first, asked):
        """Certainties from different groups do not compare: two calculators in one group share the votes. The best of each group meet in one question,
        with the pages that are open: «abre Signos» is the page of SigNoz and not the program Signal.

        `first`: the votes of each one in its group. With seven text editors nobody has many votes here, and «none» may have more than each of them.
        So what counts is if they have most of them together, and then both questions choose. With the same answers of the model, «open the text editor
        and write…» was right 24 of 24 times, and 7 when the most voted one won; 154 other phrases, 4 times each, 591 and 588 of 616."""
        pages = {f"t{i}": Q.tab(t.title) for i, t in enumerate(self._tabs(self.browsers)[: GROUP - len(first)])}

        def what(k):
            if is_window(k):
                return Q.window(self.called(self.desktop.find(int(k[1:]))))
            p = self.programs[int(k[1:])]
            return p.name + (f": {p.about[:90]}" if p.about else "")

        which = dict(type="choice", instructions=Q.WHICH_FINAL, criteria={**{k: what(k) for k in first}, **pages, "ninguno": Q.NONE})
        answers = self.judge.ask(dict(cual=which, **asked), frase=phrase)
        if serves := self._serves(answers):  # here the names of all the programs do not distract from it
            return 1, serves
        choice, votes = answers["cual"]["choice"], answers["cual"]["probabilities"]
        together = sum(votes.get(k, 0) for k in first)
        if together >= SERVES:
            return together, max(first, key=lambda k: first[k] * votes.get(k, 0))
        return votes.get(choice, 0), choice

    # --- do it
    def go(self, way, phrase, hands, screen, allow):
        """Carries it out. Returns what to tell the person, or something false."""
        route = way.to
        if self.arrange.handles(route):
            return self.arrange.go(route, way.about, allow)
        if route in self.actions:
            return self.actions[route]()
        if is_window(route):
            return self.desktop.focus(int(route[1:])) and say("Switched window")
        if is_program(route):
            return self._open(self.programs[int(route[1:])])
        if route == "web":
            thought = self.think(phrase)
            if (tab := thought.tab()) and tab.show():
                return say("Switched to the tab of {}", site.called(tab.url)) if tab.url else say("Switched to the tab that you had open")
            if not (url := thought.site()):
                return None
            here.open_url(url, self._browser(way))
            return say("Opened {}", site.called(url))
        if route.startswith(PLAYS):
            play = here.players().get(route.removeprefix(PLAYS))
            return play and play()
        if not screen:
            return None
        middle = dict(op="scroll", x=screen.w / 2, y=screen.h * 0.6)
        orders = dict(
            bajar={**middle, "dy": 8},
            subir={**middle, "dy": -8},
            atras=dict(op="tecla", teclas=here.back_keys),
            enter=dict(op="tecla", teclas=["enter"]),
        )
        return hands(**orders[route])["ok"] and say("Done")

    def _open(self, program):
        w = next((w for w in self.desktop.windows() if program.owns(w)), None)
        if w:
            return self.desktop.focus(w.id) and say("Switched to {}", program.name)
        return program.launch() and say("Opened {}", program.name)

    def _close_dialog(self):
        if not (w := self.desktop.focused()):
            return None
        before = self.desktop.opener(w)
        done = self.desktop.close(w.id)
        time.sleep(0.3)
        if before and not self.desktop.find(w.id):
            self.desktop.focus(before.id)  # back to where the person was
        return done and say("Done")
