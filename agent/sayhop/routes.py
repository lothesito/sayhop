"""Orders that are not about an element of the window: where they go, and how they are carried out."""
import re
import threading
import time
from urllib.parse import quote

from platforms import here

from . import questions as Q
from .privacy import is_private

GROUP = 90  # Jev takes a limited number of options per question, so the programs go in groups
STAY = ("aqui", 0, 0)


def address(site):
    """«youtube» is a search; «youtube punto com» is an address."""
    site = site.strip(); u = re.sub(r"^https?://", "", site.lower()).replace(" punto ", ".").replace(" ", "") if "." in site or " punto " in site.lower() else ""
    return "https://" + u if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+(/[^\s\"'<>]*)?", u) else "https://www.google.com/search?q=" + quote(site)


def is_window(route): return route[0] == "v" and route[1:].isdigit()
def is_program(route): return route[0] == "p" and route[1:].isdigit()
def opens_something(route): return route == "web" or is_window(route) or is_program(route)


class Routes:
    def __init__(self, judge):
        self.judge = judge; self.desktop = here.desktop; self.later = {}
        self.actions = {"cerrar": self._close, "cerrar_aviso": self._close_dialog, **here.actions()}
        self.programs = self._programs()

    def _programs(self):
        names = {}
        for p in here.programs():
            if not is_private(p.app + p.name): names.setdefault(p.name, p)
        return list(names.values())

    # --- where does it go
    def options(self):
        now = self.desktop.focused(); offered = {k: v for k, v in Q.SYSTEM.items() if k in self.actions}
        if not (now and self.desktop.opener(now)): offered.pop("cerrar_aviso", None)
        options = {"aqui": Q.HERE, **Q.BUILT_IN, **offered}; seen = set()
        for w in sorted(self.desktop.windows(), key=lambda w: -w.focused_at):
            if (not now or w.id != now.id) and w.app and w.app not in seen: seen.add(w.app); options[f"v{w.id}"] = Q.window(w.name)
        return {**options, "programa": Q.PROGRAM}

    def think(self, phrase):
        """Starts to work out the route of a phrase in the background: the person may still be talking."""
        if not phrase or phrase in self.later: return
        box = {}; job = threading.Thread(target=lambda: box.update(r=self.route(phrase)), daemon=True); self.later[phrase] = (job, box); job.start()
    def answer(self, phrase, wait=4): self.think(phrase); job, box = self.later[phrase]; job.join(wait); return box.get("r", STAY)
    def reset(self): self.later = {}

    def route(self, phrase):
        """(option, certainty, how likely it is that something else must be done after). Any failure means «this window»."""
        try:
            asked = dict(ruta=dict(type="choice", instructions=Q.ROUTE, criteria=self.options()), mas=Q.MORE); names = [p.name for p in self.programs]
            for g in range(0, len(names), GROUP):
                asked[f"cual{g}"] = dict(type="choice", instructions=Q.WHICH, criteria={**{f"p{i}": n for i, n in enumerate(names[g:g + GROUP], g)}, "ninguno": Q.NONE})
            now = self.desktop.focused(); answers = self.judge.ask(asked, frase=phrase, ventana_actual=now.name if now and now.app else "ninguna")
            route = answers["ruta"]["choice"]; sure = answers["ruta"]["probabilities"].get(route, 0)
            if route == "programa": route, sure = self._program(phrase, answers, sure)
            return route, sure, answers["mas"]["noul"]
        except Exception as x: print("route:", type(x).__name__, str(x)[:120], flush=True); return STAY

    def _program(self, phrase, answers, sure):
        groups = [a for k, a in answers.items() if k.startswith("cual")]
        found = [(a["probabilities"].get(a["choice"], 0), a["choice"]) for a in groups if a["choice"] != "ninguno"]; p, name = max(found, default=(0, "aqui"))
        if len(found) > 1: p, name = self._final(phrase, groups, (p, name))
        if name == "aqui":  # not installed by that name: it is a window
            name, p = max(((k, sure + v) for k, v in answers["ruta"]["probabilities"].items() if is_window(k)), key=lambda x: x[1], default=(name, 0))
        return name, p if is_window(name) else sure if p >= .35 else 0  # with two calculators either one will do

    def _final(self, phrase, groups, best):
        """Certainties from different groups do not compare: two calculators in one group share the votes. The best of each group meet in one question."""
        finalists = sorted(((v, k) for a in groups for k, v in a["probabilities"].items() if k != "ninguno" and v >= .05), reverse=True)[:12]
        def what(k): p = self.programs[int(k[1:])]; return p.name + (f": {p.about[:90]}" if p.about else "")
        a = self.judge.ask(dict(cual=dict(type="choice", instructions=Q.WHICH_FINAL, criteria={**{k: what(k) for _, k in finalists}, "ninguno": Q.NONE})), frase=phrase)["cual"]
        return (a["probabilities"].get(a["choice"], 0), a["choice"]) if a["choice"] != "ninguno" else best

    # --- do it
    def go(self, route, phrase, hands, screen):
        """Carries out a route. Returns what to tell the person, or something false."""
        if route in self.actions: return self.actions[route]()
        if is_window(route): return self.desktop.focus(int(route[1:])) and "Cambié de ventana"
        if is_program(route): return self._open(self.programs[int(route[1:])])
        if route == "web":
            if not (site := self.judge.site(phrase)): return None
            here.open_url(address(site)); return f"Abrí {site}"
        if not screen: return None
        middle = dict(op="scroll", x=screen.w / 2, y=screen.h * .6)
        orders = dict(bajar={**middle, "dy": 8}, subir={**middle, "dy": -8}, atras=dict(op="tecla", teclas=here.back_keys), enter=dict(op="tecla", teclas=["enter"]))
        return hands(**orders[route])["ok"] and "Listo"

    def _open(self, program):
        w = next((w for w in self.desktop.windows() if w.app and w.app.lower() == program.app.lower()), None)
        if w: return self.desktop.focus(w.id) and f"Pasé a {program.name}"
        return program.launch() and f"Abrí {program.name}"
    def _close(self): return (w := self.desktop.focused()) and self.desktop.close(w.id) and "Listo"
    def _close_dialog(self):
        if not (w := self.desktop.focused()): return None
        before = self.desktop.opener(w); done = self.desktop.close(w.id); time.sleep(.3)
        if before and not self.desktop.find(w.id): self.desktop.focus(before.id)  # back to where the person was
        return done and "Listo"
