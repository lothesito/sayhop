"""One order inside the window that has the focus. Jev picks one element after another; when it is in doubt, the planner takes over.

Every step ends by looking at what changed: that is what the models get to decide the next one."""

import re
from collections import Counter
from typing import NamedTuple

from . import choose, plan, sight
from .changes import NOTHING, without_piece
from .choose import REASONS, Chooser
from .gesture import CLICK, RIGHT
from .order import ASK, CUT, DONE, IGNORED, MISSING, STOPPED, Order
from .page import Page
from .plan import Planner
from .risk import Risk
from .touch import UNREACHABLE, Touch
from .tree import ROW
from .words import BIN, COUNTER, DANGER, SEARCH, STARTS, bare, forbidden, mentions, number_in_words, plain, says_a_number

# How sure Jev has to be. Below each one, the planner decides.
FIRST = 0.7  # of the first element
NEXT = 0.6  # of the ones after it
NAMES_IT = 0.7  # that the phrase names an element of this window
REFUSE = 0.85  # to say that there is nothing to do
FINISHED = 0.7  # that nothing is missing
UNFINISHED = 0.3  # below this, something is missing
MAYBE_FINISHED = 0.4  # above this it is not clear, if it also picks an element

STEPS = 20  # of Jev
ROUNDS = 14  # of the planner
NOT_FOUND = MISSING + "no lo veo en esta pantalla"
ENDS = {
    choose.NOT_FOR_ME: IGNORED,
    choose.DO_NOT: IGNORED,
    choose.CUT: CUT,
    choose.MISSING: NOT_FOUND,
    choose.AMBIGUOUS: ASK + "hay más de una opción, ¿cuál?",
}
SAID = {plan.IGNORE: IGNORED, plan.WAIT: CUT}
NUMBERS_ONLY = (
    "fecha",
    "dia",
    "ano",
    "hora",
    "telef",
    "celular",
    "numero",
    "monto",
    "importe",
    "precio",
    "cantidad",
    "total",
    "dni",
    "codigo",
    "dd",
    "mm",
)


class Doubt(Exception):
    """Jev should not go on; the text says why, for the log."""


class Round(NamedTuple):
    """What a plan left."""

    end: str = ""  # the order ends here
    last: str = ""  # «listo» or «mira», when the plan got there
    acted: bool = False
    doubt: bool = False  # something was not as the plan expected


class Glance(NamedTuple):
    """What was found in the picture for the words heard so far."""

    phrase: str
    image: object
    at: tuple | None


class Worker:
    """`judge` answers the short questions of the product, and `allow(name)` asks the person before a risky button."""

    def __init__(self, screen, hands, looks, piece, judge, allow, ledger):
        self.hands, self.looks, self.ledger = hands, looks, ledger
        self.page = Page(screen, hands, looks, piece, ledger.paid)
        self.risk = Risk(self.page, ledger)
        self.touch = Touch(self.page, hands, self.risk, judge, allow)
        self.chooser = Chooser(ledger)
        self.planner = Planner(ledger, hands.person.is_set)
        self.last = None  # the order before, if it was in this window
        self.glance = None

    # --- before the person ends the phrase
    def open(self):
        """Reads the window that has the focus. Raises Unreadable when it cannot be used."""
        self.chooser.forget()
        self.glance = None
        try:
            if not self.page.open():
                self.last = None  # «not that one» only makes sense right after, in the same window
                self.looks.forget()
            self.page.read()
        except Exception:
            self.page.close()
            raise
        self.risk.start()
        self.page.used()

    def prepare(self, phrase, here=True):
        """Works out the first step with the words heard so far. `here` is that the order is for this window: only then its picture is needed."""
        if self.page.blind and not self.page.whole:
            if not here:
                return
            self.glance = self._look(phrase)
            if self.glance.at:
                return
            self.page.see_all()
        self.page.read()
        self.risk.start()
        self.chooser.prepare(self._order(phrase), self.page)

    def names_element(self):
        """Is there a clear match for the last words in this window?"""
        guess = self.chooser.guess
        return bool(guess) and guess.choice.element in self.page.els and guess.choice.sure >= NAMES_IT

    def _order(self, phrase, spoken=""):
        return self.last.next(phrase, spoken) if self.last else Order(phrase, spoken=spoken)

    # --- the order
    def do(self, phrase, spoken=""):
        """Returns the order, with its end. `spoken` are the words of the person when the phrase is not theirs."""
        order = self.last = self._order(phrase, spoken)
        usd, self.ledger.errors = self.ledger.usd, order.errors
        self.hands.again()
        if self.page.follow() or not self.chooser.is_fresh(phrase):
            self.page.read()
        order.end = self.page.blind and not self.page.whole and self._at_sight(order) or self._with_all(order)
        order.usd = self.ledger.usd - usd
        self.page.used()
        return order

    def _at_sight(self, order):
        """In a window that publishes nothing, one click may be all. Returns how it ended, or nothing if that is not clear."""
        page, at = self.page, self._look(order.phrase).at
        if self.hands.person.is_set():
            return STOPPED
        if not at:
            return None
        e, before = page.point_out(*at, order.phrase[:50]), page.now()
        fail = self.touch.at_sight(order, order.step(f"clic a la vista en ({at[0]:.0f}, {at[1]:.0f})"), e)
        change = NOTHING
        if not fail:
            page.settle()
            change = page.change(before, self.touch.last)
            order.notes.append(f"clic en lo que pidió → {change}")
        if page.tree:
            page.tree.forget_spots()
            page.tree.maybe_menu = change != NOTHING
        if fail == UNREACHABLE:
            return None
        return fail or (DONE if change != NOTHING else f"{ASK}hice clic ahí y no veo ningún cambio")

    def _look(self, phrase):
        page, before = self.page, self.glance
        image = page.image = page.picture()
        if before and before.at and before.phrase == bare(phrase):
            if sight.still(*without_piece(before.image, image, page.screen.w), before.at, page.screen.w):
                return before
        try:
            at = sight.find(phrase, image, page.screen.w, self.ledger.paid)
        except Exception as x:
            at = self.ledger.failed("sight", x)
        return Glance(bare(phrase), image, at)

    def _with_all(self, order):
        self.page.see_all()
        try:
            return self._choose(order)
        except Doubt as why:
            print("planner:", why, flush=True)
            return self._plan(order)

    def _choose(self, order):
        """Jev picks one element after another."""
        page, done = self.page, []
        dictated = self.chooser.dictated(order, page)
        tried, touched, closed = Counter(), Counter(), False
        numbers, never = says_a_number(order.phrase), forbidden(order.phrase)
        for _ in range(STEPS):
            if self.hands.person.is_set():
                return STOPPED
            choice = self._next(order, done)
            if not done:
                order.gesture = self.chooser.gesture(order, page).first()
            if end := self._ended(choice, done):
                return end
            if order.gesture not in (CLICK, RIGHT):
                raise Doubt("something has to be dragged, or it is not the first step")
            e = self._element(choice, done)
            right = order.gesture == RIGHT and not done
            key = page.key(e).kind
            tried[key, page.text] += 1
            touched[key] += 1
            if tried[key, page.text] > 1:
                raise Doubt("it repeats itself")
            if numbers and not right and (touched[key] > 1 or not e.editable and COUNTER.search(plain(e.name))):
                raise Doubt("a counter: Jev does not add or subtract")
            before = page.now()
            if right:
                risky, told = False, f"clic derecho en {e.said}"
                fail = self.touch.menu(order, order.step(f"clic derecho [{e.id}] «{e.name[:50]}»"), e)
            elif e.editable:
                if not dictated.covers(page.els):
                    dictated = self.chooser.dictated(order, page)
                text, risky = self._text(e, dictated), False
                told = f"escribí «{text}» en «{page.label(e)}»"
                fail = self.touch.write(order, order.step(f"escribe [{e.id}] «{text}»"), e, text)
            else:
                if e.role != ROW and mentions(e.name, never):
                    raise Doubt("the person said not to")
                risky = self.risk.of(e)
                told = f"clic en {e.said}"
                fail = self.touch.click(order, order.step(f"clic [{e.id}] «{e.name[:50]}»"), e, risky=risky)
            if fail == UNREACHABLE:
                raise Doubt(fail)
            if fail:
                return fail
            page.settle()
            right and page.wait_for_menu(before)
            change = page.change(before, self.touch.last)
            done.append(f"{told} → {change}"[:260])
            order.notes.append(done[-1])
            if risky:
                return self._after_risk(told, change)
            if right and change == NOTHING:
                raise Doubt("no menu in sight")
            if not e.editable and change == NOTHING and not closed and (over := page.closers(e)):  # maybe a window covers it
                closed = True
                done.pop()
                order.notes.pop()
                tried.clear()
                self.touch.close(order, over[-1])
                page.settle()
            elif not e.editable and (change == NOTHING or change.startswith("solo cambió")):
                raise Doubt("no effect in sight")
        raise Doubt("too many steps")

    def _next(self, order, done):
        """Before saying that something is not here, reads what changed on screen without being published."""
        choice = self.chooser.choose(order, self.page, done)
        for look in (self.page.look_at_change, self.page.look_under_piece):
            if (choice.what in (choose.MISSING, choose.AMBIGUOUS) or choice.sure < NEXT) and look():
                choice = self.chooser.choose(order, self.page, done)
        return choice

    @staticmethod
    def _ended(choice, done):
        """The end of the order, or nothing when there is an element to touch."""
        what, sure, finished = choice
        if what is None:
            raise Doubt("Jev did not answer")
        if finished is not None:
            if finished >= FINISHED:
                return DONE
            if what == choose.DONE and finished < UNFINISHED or what not in REASONS and finished >= MAYBE_FINISHED:
                raise Doubt("it is not clear that it is finished")
        if what not in REASONS:
            return ""
        if what == choose.DONE:
            if sure >= (NEXT if done else REFUSE):
                return DONE
            raise Doubt("it is not clear that it is finished")
        if done or sure < REFUSE:
            raise Doubt(what)
        return ENDS[what]

    def _element(self, choice, done):
        e = self.page.els.get(choice.element)
        if not e or choice.sure < (NEXT if done else FIRST):
            raise Doubt("not sure enough")
        if e.disabled:
            raise Doubt("it is disabled")
        return e

    @staticmethod
    def _text(e, dictated):
        text, name = dictated.text_for(e), plain(e.name)
        if not text:
            raise Doubt("no clear text")
        if number_in_words(text) and (any(word in name for word in NUMBERS_ONLY) or any(c.isdigit() for c in name)):
            raise Doubt("a number in words")
        return text

    @staticmethod
    def _after_risk(told, change):
        """What sends, pays or deletes is the end: nothing is touched after it."""
        return DONE if change != NOTHING else f"{ASK}hice {told} y no veo ningún cambio"

    # --- the planner
    def _plan(self, order):
        seen, silent = Counter(), False
        for _ in range(ROUNDS):
            if self.hands.person.is_set():
                return STOPPED
            state = self.page.text, order.told[-1] if order.told else ""
            seen[state] += 1
            if seen[state] > 2:
                return ASK + "me quedé sin saber cómo seguir"
            left = self._round(order)
            if left.end or left.last == plan.READY:
                return left.end or DONE
            if left.acted or left.doubt:
                continue
            if left.last == plan.LOOK:
                self.page.settle()
            elif silent:
                return ASK + "no supe qué hacer"
            else:
                silent = True  # the model said nothing: it is asked again
                seen[state] -= 1
        return ASK + "son demasiados pasos, ¿seguimos?"

    def _round(self, order):
        """Does one plan, line by line while it is written."""
        page = self.page
        text, els = page.text, dict(page.els)
        keys = {id: page.key(e) for id, e in els.items()}
        acted, last = False, ""
        lines = self.planner.plan(text, order.before, "; ".join(order.told) or "nada", order.phrase, order.gesture != CLICK)
        for action in filter(None, map(plan.read, lines)):
            if last:
                continue  # until the model ends: what it cost comes after its last word
            if self.hands.person.is_set():
                return Round(STOPPED)
            if action.kind in (plan.READY, plan.LOOK):
                last = action.kind
                continue
            if action.kind in SAID:
                return Round(SAID[action.kind])
            if action.kind in (plan.MISSING, plan.ASK):
                return Round((MISSING if action.kind == plan.MISSING else ASK) + action.text)
            step = order.step(str(action))
            found = []
            for id, name in ((action.id, action.text), *((action.to,) if action.to else ())):
                meant = els.get(id)
                e = page.again(keys[id], meant) if meant and page.text != text else meant
                if meant and not e:
                    step.failed = "it is not there any more"
                    return Round(acted=acted, doubt=True)
                if problem := self._problem(order, action.kind, id, name, meant, e):
                    step.failed = problem
                    order.notes.append(problem)
                    return Round(acted=acted, doubt=True)
                found.append(e)
            end, fine = self._act(order, action, step, *found)
            if end or not fine:
                return Round(end, acted=True, doubt=True)
            acted = True
        return Round(last=last, acted=acted)

    @staticmethod
    def _problem(order, kind, id, name, meant, e):
        """Why this line of the plan cannot be done, in words for the next plan. `meant` is the element when the plan was made, and `e`, now."""
        if not meant:
            return f"[{id}] no existe"
        if kind != plan.WRITE and name and meant.role != ROW and not _same_thing(name, meant):
            return f"[{id}] no es «{name}», es «{meant.name}»"
        if kind == plan.WRITE:
            return "" if e.editable else f"[{id}] no es un campo"
        if kind == plan.ENTER:
            if not e.editable:
                return f"[{id}] no es un campo"
            return "no lo envié: la persona pidió no hacerlo" if mentions("enviar mandar publicar", forbidden(order.phrase)) else ""
        if e.disabled:
            return f"«{e.name}» está desactivado: falta algo antes"
        if kind != plan.RIGHT and (_is_danger(e) or BIN.search(plain(e.name))) and mentions(e.name, forbidden(order.phrase)):
            return f"no toqué {e.said}: la persona pidió no hacerlo"
        return ""

    def _act(self, order, action, step, e, onto=None):
        """Returns (how the order ends, did it go as expected)."""
        page, before, wanted = self.page, self.page.now(), action.times
        writes, risky = action.kind == plan.WRITE, action.kind == plan.CLICK and _is_danger(e)
        sends = action.kind == plan.ENTER and not SEARCH.search(plain(e.name))
        said, label = e.said, page.label(e) if e.editable else ""
        if writes:
            fail = self.touch.write(order, step, e, action.text)
        elif action.kind == plan.ENTER:
            fail = self.touch.enter(order, step, e)
        elif action.kind == plan.RIGHT:
            fail = self.touch.menu(order, step, e)
        elif onto:
            fail = self.touch.drag(order, step, e, onto)
        else:
            fail = self.touch.click(order, step, e, wanted, risky)
        if fail == UNREACHABLE:
            order.notes.append(f"no pude arrastrar {said} hasta {onto.said}" if onto else f"no pude tocar {said}")
            return "", False
        if fail:
            return fail, False
        few = not writes and self.touch.times < wanted
        if writes:
            told = f"escribí «{action.text}» en «{label}»"
        elif action.kind == plan.ENTER:
            told = f"pulsé Enter en «{label}»"
        elif action.kind == plan.RIGHT:
            told = f"clic derecho en {said}"
        elif onto:
            told = f"arrastré {said} hasta {onto.said}"
        elif few:
            told = f"clic en {said}: salieron {self.touch.times} de {wanted}"
        else:
            told = f"clic en {said}" + (f" x{wanted}" if wanted > 1 else "")
        page.settle()
        action.kind == plan.RIGHT and page.wait_for_menu(before)
        change = page.change(before, self.touch.last)
        order.notes.append(f"{told} → {change}")
        if risky or sends:
            return self._after_risk(told, change), True
        if onto and page.opened_menu(before):
            return "", False  # it asks what to do with it, and the plan was made before seeing that
        return "", writes or not few and change != NOTHING


def _is_danger(e):
    return e.role != ROW and not STARTS.match(plain(e.name)) and bool(DANGER.search(plain(e.name)))


def _same_thing(said, e):
    """The name and the number of a line have to point to the same element."""
    name = bare(f"{e.name} {e.owner}").replace(" ", "")
    words = bare(said).replace(" ", "")
    return not words or not name or words in name or name in words or any(word[:5] in name for word in re.findall(r"\w{4,}", plain(said)))
