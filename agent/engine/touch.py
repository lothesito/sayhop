"""The only place that uses the mouse and the keyboard. Before touching it checks that the element is there and in view, that nothing covers it and that it has permission."""

import re
import time
from dataclasses import replace
from typing import NamedTuple

from language import say
from platforms.base import Gone

from .order import DENIED, DONE, STOPPED, Step
from .tree import ITEM, MENU, ROW
from .words import BIN, SEARCH, plain

UNREACHABLE = "no se puede tocar"
NO_TEXT = "takes no text"  # what the hands say
WIDEST = 1900  # points: of something wider, the middle may be off screen


class Last(NamedTuple):
    """What was touched, as it was before."""

    role: str
    name: str
    owner: str
    checked: bool


def aim(e, box):
    """Where to touch it. The buttons of a row are on the right: the row itself is touched on the left."""
    x, y, w, h = box
    return x + (min(w * 0.3, 260) if e.role == ROW else min(w, WIDEST) / 2), y + h / 2


def sending(name, owner):
    """What the person reads before Enter is pressed in that field."""
    where = name or owner
    return say("Send what is written in «{}»", where) if where else say("Send what is written")


def in_one_line(text):
    return re.sub(r"\s*\n\s*", " ", text.strip())


def addition(old, new):
    """The planner may write the whole document again with something more at the end. Only that is new."""
    return new[len(old) :].strip() if old and new.startswith(old + " ") else ""


class Touch:
    """`judge` answers the short questions, and `allow(name)` asks the person. What fails is returned in words; None is that it went well."""

    def __init__(self, page, hands, risk, judge, allow):
        self.page, self.hands, self.risk, self.judge, self.allow = page, hands, risk, judge, allow
        self.last = None
        self.times = 0  # how many clicks of the last ones were given
        self._menu = None  # the entry of a menu that the pointer is on
        self._wrote = None  # the last text that was written: it can be replaced

    def click(self, order, step, e, times=1, risky=False):
        return self._do(order, step, e, dict(op="clic"), times, risky)

    def at_sight(self, order, step, e):
        """What was found in the picture. It is already known that it does not send, pay or delete anything."""
        return self._do(order, step, e, dict(op="clic"), safe=True)

    def write(self, order, step, e, text):
        where = self.page.label(e)
        op, erased = self._keep_text(order, e, in_one_line(text))
        fail = self._do(order, step, e, op)
        if fail and NO_TEXT in fail:
            return self._not_a_field(order, step, e)
        if not fail and erased and self._still_there(e, erased, op["s"]):
            fail = self._do(order, step, e, op)
        if not fail:
            order.written[where] = in_one_line(text)
        if not fail and SEARCH.search(plain(e.name)) and SEARCH.search(plain(order.phrase)):
            self.hands(op="tecla", teclas=["enter"])
        return fail

    def enter(self, order, step, e):
        """Presses Enter in a field. In a chat that sends what is written, so it needs the permission of a button that sends. In a search it does not."""
        sends, key = not SEARCH.search(plain(e.name)), ("enter", e.name, e.owner)
        if sends and key in order.fired:
            return DONE
        as_button = replace(e, name=sending(e.name, e.owner))
        if sends and not self._may(order, as_button):
            order.asked, step.failed = as_button.name, DENIED
            return DENIED
        if fail := self._do(order, step, e, dict(op="clic")):
            return fail
        self.hands(op="tecla", teclas=["enter"])
        if sends:
            order.fired.add(key)
            order.written.clear()
        return None

    def menu(self, order, step, e):
        """Its options, with the right button. Seeing them does nothing, so it needs no permission."""
        return self._do(order, step, e, dict(op="clic", boton="derecho"), safe=True)

    def drag(self, order, step, e, onto):
        """Takes it to another element and lets it go there. Both have to be in sight at the same time."""
        self._begin(e)
        fail = self._drag(order, self._uncover(order, e), onto)
        self.times = int(not fail)
        step.failed = fail or ""
        return fail

    def _drag(self, order, e, onto):
        tree = self.page.tree
        self._place(onto)  # reaching one may have moved the other
        start = e and self._place(e)
        box = tree.box(onto.node)
        if not start or not box or not tree.in_view(onto, box) or not tree.reachable(onto, *(end := aim(onto, box))):
            return UNREACHABLE
        if BIN.search(plain(onto.name)) and not self._may(order, onto):
            order.asked = onto.name
            return DENIED
        self.page.at = end
        return self._send(order, start, dict(op="arrastrar", hasta=list(end)))

    def point(self, e):
        """Puts the mouse on it, without a click."""
        x, y, w, h = e.box
        return self.hands(op="mover", x=x + w / 2, y=y + h / 2)["ok"]

    def _do(self, order, step, e, op, times=1, risky=False, safe=False):
        op.update(self._way(e))
        self._begin(e)
        e = self._uncover(order, e)
        fail = self._repeat(order, step, e, op, times, not safe and (risky or self.risk.of(e))) if e else UNREACHABLE
        step.failed = "" if fail == DONE else fail or ""
        return fail

    def _begin(self, e):
        self._menu = e if e.role == MENU else None
        self.page.tree.touched, self.page.tree.maybe_menu = e.node, False
        self.last = Last(e.role, e.name, e.owner, e.checked)
        self.times = 0

    def _way(self, e):
        """How the pointer goes there when a menu is open: it must not cross the entry next to it, which would open another menu."""
        if self.page.tree.popup or self.page.tree.maybe_menu:
            return dict(salta=True)  # read from a picture: only the words have a place, not the menu
        return dict(menu=[e.box[0], e.box[0] + e.box[2]]) if self._menu and e.role == MENU and e.box else {}

    # --- reaching it
    def _uncover(self, order, e):
        """The element, once it is there and nothing covers it. A window that covers it is closed without accepting anything."""
        page = self.page
        if not page.tree.bring(e):  # the window was drawn again and this element no longer lives
            key = page.key(e)
            page.read(picture=False)
            e = page.find(key)
        for _ in range(2):
            if not e or not (box := page.tree.bring(e)) or not self._is_covered(e, aim(e, box)):
                break
            free = [x for x in page.closers(e) if x.box and not self._is_covered(x, (x.box[0] + x.box[2] / 2, x.box[1] + x.box[3] / 2))]
            if not free:
                break
            key, old = page.key(e), e
            self.close(order, free[-1], at=-1)
            page.settle()
            e = page.again(key, old)
        return e

    def close(self, order, e, at=None):
        """Closes what covers the window. It goes before the step that found it."""
        step = Step(f"cierra lo que tapa: «{e.name}»")
        order.steps.insert(len(order.steps) if at is None else at, step)
        step.failed = self._press(order, e, dict(op="clic"), False) or ""

    def _is_covered(self, e, point):
        self.page.tree.covering(e, *point)
        time.sleep(0.03)
        return self.page.tree.covering(e, *point)  # the first answer of a browser is the one of the question before

    # --- touching it
    def _repeat(self, order, step, e, op, times, risky):
        """The clicks are given and counted one by one: the row may move after the first one."""
        page = self.page
        self.last = Last(e.role, e.name, e.owner, e.checked)
        key = page.key(e) if times > 1 else None
        while self.times < times:
            if self.times:
                time.sleep(0.05)
                page.read(picture=False)
                e = page.again(key, e) or page.beside(e)
                if not e:
                    return None  # whoever asked sees that some are missing
            if fail := self._press(order, e, op, risky):
                return fail
            self.times += 1
        return None

    def _press(self, order, e, op, risky):
        if not (point := self._place(e)):
            return UNREACHABLE
        self.page.at = point
        key = e.role, e.name, e.owner
        if risky:
            if key in order.fired:
                return DONE
            if not self._may(order, e):
                order.asked = e.name
                return DENIED
        if (
            op == dict(op="clic")
            and e.role == ITEM
            and not self.page.tree.popup
            and self.judge.opens(order.phrase, e.name, self.page.tree.win.name)
        ):
            op = {**op, "n": 2}
        fail = self._send(order, point, op)
        if risky and not fail:
            order.fired.add(key)
            order.written.clear()
        return fail

    def _send(self, order, point, op):
        order.first_click = order.first_click or time.time()
        if "boton" in op or "hasta" in op or self._menu and self._menu.node.floats:  # after a drop, some programs ask what to do with it
            self.page.expect_menu()
        answer = self.hands(x=point[0], y=point[1], **op)
        if answer["ok"]:
            return None
        return STOPPED if answer["err"] in ("parar", "persona") else "error: " + answer["err"]

    def _place(self, e):
        """Where to touch it, once it stopped moving."""
        tree = self.page.tree
        box = tree.bring(e)
        for _ in range(12):
            before, box = box, box and tree.box(e.node)
            if not box or box == before and tree.in_view(e, box):
                break
            time.sleep(0.03)
        if not box:
            return None
        point = aim(e, box)
        return point if tree.reachable(e, *point) else None

    def _may(self, order, e):
        """Yes when the person asked for exactly this, or says so now. Only what the agent wrote goes with the question: what the screen says could pass for the permission."""
        about = self.risk.about(e)
        return self.judge.asked_for(
            order.spoken or order.phrase,
            order.before,
            about["boton"],
            about["de"],
            about["pantalla"],
            "; ".join(f"«{text}» en «{where}»" for where, text in order.written.items()),
        ) or self.allow(e.name or say("without a name"))

    # --- writing
    def _keep_text(self, order, e, text):
        """A document keeps what it has: the new text goes at the cursor or at the end, unless the person asked to replace it.
        Never a new line: in a chat that key sends the message.

        Returns the order for the hands, and the text that has to disappear."""
        replace = dict(op="texto", s=text, limpiar=True)
        try:
            states, now, caret = e.node.states(), e.node.text(), e.node.caret()
        except Gone:
            return replace, None
        old = now.strip()
        if "multi_line" not in states or not old or old == self._wrote:
            self._wrote = text
            return replace, None
        added = addition(in_one_line(old), text)
        if not added and self.judge.replaces(order.phrase):
            self._wrote = text
            return replace, old
        at_cursor = not added and "focused" in states and 0 < caret <= len(now)
        before = now[caret - 1] if at_cursor else now[-1]
        return dict(
            op="texto", s=("" if before.isspace() else " ") + (added or text), limpiar=False, aqui=at_cursor, fin=not at_cursor
        ), None

    def _still_there(self, e, erased, text):
        """The text may arrive before the selection: then the old text is still there, and writing again fixes it."""
        time.sleep(0.15)
        try:
            return erased in e.node.text() and erased not in text
        except Gone:
            return False

    def _not_a_field(self, order, step, e):
        """The display of a calculator looks like a field. The planner gets another chance, now without it."""
        self.page.tree.forget_field(e)
        order.notes.append(f"«{e.name}» no acepta texto: no es un campo, usa los botones")
        step.failed = UNREACHABLE
        return UNREACHABLE
