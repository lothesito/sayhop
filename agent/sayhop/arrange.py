"""Orders about whole windows and workspaces: any of them, not only the one that has the focus."""

import time

from engine.privacy import is_private
from language import say
from platforms import here

from . import questions as Q

CLEAR = 0.6  # certainty needed to know which window or which workspace
CLEAR_TO_CLOSE = 0.8  # the wrong window may lose something
CLOSES = 2  # seconds that a window has to close


class Unclear(Exception):
    "The order is understood, but it cannot be finished. The text is for the person."


class Arrange:
    def __init__(self):
        self.desktop = here.desktop
        self.does = {
            "cerrar": self._close,
            **{k: lambda w, f=f: f(w) and say("Done") for k, f in (self.desktop.window_actions() if self.desktop else {}).items()},
        }
        self.many = bool(self.desktop and self.desktop.spaces())  # workspaces that can be chosen by number
        if self.many:
            self.does["mandar"] = None

    def handles(self, route):
        return route in self.does or route == "ir_espacio"

    def lacks(self, route, about):
        """An order about workspaces that names none was not about workspaces."""
        return route in ("mandar", "ir_espacio") and about.get("espacio", ("ninguno",))[0] == "ninguno"

    # --- what it offers
    def routes(self):
        return {**{k: v for k, v in Q.WINDOW.items() if k in self.does}, **({"ir_espacio": Q.GO_TO_SPACE} if self.many else {})}

    def questions(self, now, others, called):
        """Which window, and which workspace. They travel with the question of the route, so they cost no time."""
        asked = dict(
            sobre=dict(type="choice", instructions=Q.TARGET, criteria={"esta": Q.THIS, **{f"v{w.id}": Q.target(called(w)) for w in others}})
        )
        if self.many:
            names = {w.id: called(w) for w in (*others, *([now] if now else []))}
            asked["espacio"] = dict(
                type="choice",
                instructions=Q.SPACE,
                criteria={
                    **Q.SPACES,
                    **{
                        f"e{s.number}": Q.space(s.number, sorted({names[i] for i in s.windows if names.get(i)}))
                        for s in self.desktop.spaces()
                    },
                },
            )
        return asked

    # --- do it
    def go(self, route, about, allow):
        """`about`: the answers to `questions`. `allow(question)` asks the person. Returns what to tell them."""
        if route == "ir_espacio":
            return self.desktop.go_to_space(self._space(about)) and say("Done")
        w = self._window(about, CLEAR_TO_CLOSE if route == "cerrar" else CLEAR)
        if route == "mandar":
            return self.desktop.send_to_space(w, self._space(about)) and say("Sent {}", w.name)
        if route == "cerrar" and is_private(w.app) and not allow(say("Do I close «{}»?", w.name)):
            return say("I did not close it")  # a terminal may be in the middle of something
        return self.does[route](w)

    def _window(self, about, enough):
        choice, sure = about["sobre"]
        if sure < enough:
            raise Unclear(say("I did not understand which window"))
        w = self.desktop.focused() if choice == "esta" else self.desktop.find(int(choice[1:]))
        if not w:
            raise Unclear(say("There is no window in front" if choice == "esta" else "That window is not there any more"))
        return w

    def _space(self, about):
        choice, sure = about.get("espacio", ("ninguno", 0))
        if choice == "ninguno" or sure < CLEAR:
            raise Unclear(say("I did not understand which workspace"))
        now = next((s.number for s in self.desktop.spaces() if s.focused), 1)
        return max(1, {"siguiente": now + 1, "anterior": now - 1}.get(choice) or int(choice[1:]))

    def _close(self, w):
        """Asking a window to close is not closing it: it may want to save something first."""
        if not self.desktop.close(w.id):
            return ""
        end = time.time() + CLOSES
        while self.desktop.find(w.id):
            if time.time() > end:
                raise Unclear(say("{} is still open: look if it asks something", w.name))
            time.sleep(0.05)
        return say("Closed {}", w.name)
