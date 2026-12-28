"""Reads the elements of a real window. What the program does not publish is read from its picture.

Everything here is measured from the corner of the window."""
import time

from PIL import Image, ImageChops, ImageDraw

from arbol import Arbol
from platforms import here
from platforms.base import Gone, Node, NotPublished

from . import eyes
from .screen import Moved, Unreadable

WEB = "document web"
PIECE = "piece"  # where our own piece was, in the notes of a picture


class Blank(Node):
    """Root of a window that publishes nothing."""
    role = "blank"
    def states(self): return ("showing",)
class Spot(Node):
    """Something found in the picture: only its place is known."""
    def __init__(self, x, y): self.place = (x - 10, y - 10, 20, 20)


def without_piece(a, b, w):
    """Our own piece grows with the words, over the window. What it covers in either picture is not a change of the program."""
    boxes = {i.info[PIECE] for i in (a, b) if i and PIECE in i.info}
    if len(boxes) < 2 and all(not i or PIECE in i.info for i in (a, b)): return a, b  # the same place in both
    def hide(i):
        if not i: return i
        i, k = i.copy(), i.width / w
        for x, y, bw, bh in boxes: ImageDraw.Draw(i).rectangle([int(v * k) for v in (x, y, x + bw, y + bh)], fill=0)
        return i
    return hide(a), hide(b)


def fits(box, area):
    """The box is inside the area. Of one that is bigger than the area, it is enough that it starts there and fills it."""
    x, y, w, h = box; left, top, right, bottom = area
    return x >= left and y >= top and x + min(w, right - left - 20) <= right + 1 and y + min(h, bottom - top - 10) <= bottom + 1


def small_change(a, b, w, x, y, away=70):
    """Something as small as one digit changed, not near (x, y). A text cursor that blinks does not count."""
    k = a.width / w; z = ImageChops.difference(a, b).convert("L").point(lambda v: 255 * (v > 24)); ImageDraw.Draw(z).rectangle([int(v * k) for v in (x - away, y - away, x + away, y + away)], fill=0)
    q = z.getbbox(); return bool(q) and q[2] - q[0] > 3 * k


def difference(a, b, w, h):
    """How much changed between two pictures of a w × h window, where, and the map of changes."""
    if not b: return 0, None, None
    z = ImageChops.difference(a, b).convert("L").point(lambda v: 255 * (v > 24)).resize((480, 300), Image.BOX).point(lambda v: 255 * (v > 40)); q = z.getbbox(); k, j = w / 480, h / 300
    if not q: return 0, None, z
    x, y = max(0, q[0] * k - 12), max(0, q[1] * j - 12); return sum(z.histogram()[1:]) / 144000, (x, y, min(w, q[2] * k + 12) - x, min(h, q[3] * j + 12) - y), z


class Live(Arbol):
    full = False  # it publishes something besides its bars
    parent = None  # the window that opened this one
    def __init__(self, win, screen, picture, aside):
        """`picture` takes the window, with our own piece in black. `aside` makes that piece small, and says whether it could."""
        super().__init__(win.title, 1.0); self.win, self.screen, self.picture, self.aside = win, screen, picture, aside
        self.lazy = self.popup = self.covered = False; self.seen = self.base = self.touched = self.tree = self.unseen = None; self.spots = []; self.parts = {}; self.born = time.time(); self.spent = 0

    # --- the tree
    def _page(self, o, n=0):
        """The visible web page inside the frame, if there is one. Browsers keep the hidden tabs too."""
        role = o.role
        if role == WEB: return o if "showing" in o.states() else None
        for c in (o.children() if n < 25 and not role.startswith("document") and o.count() <= 500 else ()):  # a spreadsheet has billions of children
            if (p := self._page(c, n + 1)): return p
    def _raiz(self):
        if self.raiz is None:
            try: f = here.frame(here.desktop.find(self.win.id) or self.win)
            except NotPublished: self.raiz = Blank(); return self.raiz
            self.lazy = f.lazy; self.k = self.screen.scale if f.pixels else 1.0; page = self._page(f.node)
            for _ in range(30 if f.lazy and not page else 0):
                for c in (f.node, *f.node.children()): c.attributes(); self.caja(c)  # it only starts when asked for details
                time.sleep(.05); f.node.refresh(); page = self._page(f.node)
                if page: break
            self.raiz = page or f.node
        return self.raiz
    def leer(self):
        """The page may have changed since the last read, and a lazy program shows an empty page while it builds the tree."""
        try:
            if self.raiz: self.raiz.refresh(deep=False); self.raiz = self.raiz if "showing" in self.raiz.states() else None
        except Gone: self.raiz = None
        t = time.time(); r = super().leer()
        while self.lazy and not r[1] and time.time() - t < 2.5: time.sleep(.05); self.raiz = None; r = super().leer()
        return r
    def published(self): return not isinstance(self.raiz, Blank)
    def caja(self, o): return o.place if isinstance(o, Spot) else super().caja(o)
    def encima(self, e, x, y): return None if isinstance(e.o, Spot) or not self.published() else super().encima(e, x, y)
    def _shown_area(self):
        """Left, top, right and bottom of what the window shows. In a browser that is the page: a row scrolled up hides behind the toolbar."""
        w, h = self.screen.w, self.screen.h; root = self._raiz(); b = root.role == "document web" and self.caja(root)
        return (max(0, b[0]), max(0, b[1]), min(w, b[0] + b[2]), min(h, b[1] + b[3])) if b and b[2] > 0 and b[3] > 0 else (0, 0, w, h)
    def _cabe(self, c): return fits(c, self._shown_area())
    def _hijos(self, o):
        """Native programs also publish what they hide, and a spreadsheet publishes every possible cell. In long lists, only what is on screen or
        at most one screen away: reading 1500 rows takes seconds."""
        n = o.count()
        if n > 5000: return o.cells()
        H = o.children()
        if self.raiz.role != WEB: H = [c for c in H if "showing" in c.states()]
        if n <= 40: return H
        def near(c): b = self.caja(c); return not b or b[3] <= 0 or b[1] < 2 * self.screen.h and b[1] + b[3] > -self.screen.h
        return (c for c in H if near(c))
    def _ver(self, o):
        if o is not self.raiz: return super()._ver(o)
        L = super()._ver(o) if self.published() else []; self.full = self.middle(L); return L + self._from_picture(L)
    def middle(self, L):
        """Does the program publish something besides its bars?"""
        W, H = self.screen.w, self.screen.h; return any(b and b[2] > 0 and b[0] + b[2] > .2 * W and b[0] < .97 * W and .12 * H < b[1] + b[3] / 2 < .93 * H for _, b, _ in L)

    # --- the picture
    def _moved(self, a, b): return difference(*without_piece(a, b, self.screen.w), self.screen.w, self.screen.h)
    def _from_picture(self, L):
        """What the tree does not say is read from the picture: nothing published, an empty middle, or a change that the tree does not show."""
        tree = [[p if isinstance(p, str) else (p.nombre, p.valor, p.marcado) for p in P] for P, _, _ in L]
        im = self.picture(); moved, looked = self._watch(im, tree), False
        if self.popup:
            self.unseen = None
            if not self.spots or moved > .004: im = self._look(True); looked = True
        elif self.middle(L): self.spots = []
        elif not self.spots or moved > .0005: im = self._look(); looked = True
        self.seen, self.tree = im if looked or time.time() - self.born > .8 else None, tree  # a window that just opened is still being drawn: that is not a change
        return self._lines()
    def _watch(self, im, tree):
        """Notices a menu or a dialog that the tree does not mention. Returns how much of the picture changed."""
        moved, box, z = self._moved(im, self.seen); hides = 0; changed = box and tree == self.tree and moved > .004
        if box: hides = sum(1 for e in self.els.values() if e.caja and e.nombre and e.caja[2] < .6 * self.screen.w and e.o != self.touched and self._changed(z, e.caja))
        if self.popup: self.popup = tree == self.tree and self._moved(im, self.base)[0] > .004  # back to how it was: the menu closed
        elif changed and time.time() - self.born > 1 and (hides or moved > .08): self.popup, self.base, self.spots = True, self.seen, []  # it covers other controls
        elif changed: self.unseen = self.unseen or self.seen  # something changed that nobody has read
        elif tree != self.tree: self.unseen = None
        return moved
    def _lines(self):
        """The finds of the picture, as lines of the tree, without what the tree already has with its state."""
        known = [(e.caja, e.nombre) for e in self.els.values() if e.caja and e.nombre and e.caja[2] < .6 * self.screen.w]; out = []
        for role, name, x, y in self.spots:
            if any(b[0] <= x <= b[0] + b[2] and b[1] <= y <= b[1] + b[3] and (not self.popup or n == name) for b, n in known): continue
            e = self._nuevo(Spot(x, y), role, name, editable=role == "campo")
            if out and abs(out[-1][1][1] + 10 - y) < 9: out[-1][0].append(e)
            else: out.append(([e], e.caja, False))
        return out
    def answered(self, before, after, x, y):
        """A click on (x, y) wrote something small in another place, such as a digit on the display of a calculator."""
        return not self.published() and small_change(*without_piece(before, after, self.screen.w), self.screen.w, x, y)
    def forget_field(self, e): self.spots = [s for s in self.spots if s[:2] != ("campo", e.nombre)]
    def _look(self, popup=False):
        """Waits until the picture is still and reads it: all of it, or the menu or dialog that just appeared. Returns the picture it read."""
        self.covered = not self.aside(); a = self.picture(); t = time.time()
        while time.time() - t < 1.2:
            time.sleep(.05); b = self.picture(); still = self._moved(a, b)[0] < .0002; a = b  # a text cursor blinks
            if still: break
        if (here.desktop.focused() or self.win).id != self.win.id: raise Moved  # what appeared is a window, with its own buttons to read
        self.spots, cost = eyes.look(a, self.screen.w, self.screen.h, self._moved(a, self.base)[1] if popup else None, self.parts); self.spent += cost; return a
    def look_again(self):
        """Something is missing, and our own piece was over the window while the person talked."""
        self.seen = self._look(self.popup)
    def _changed(self, z, b):
        k, j = 480 / self.screen.w, 300 / self.screen.h; q = z.crop((int(b[0] * k), int(b[1] * j), int((b[0] + b[2]) * k) + 1, int((b[1] + b[3]) * j) + 1)); return sum(q.histogram()[1:]) > .25 * q.width * q.height

    # --- between orders
    def keep(self, old):
        """The same window, one order later: a menu may still be open."""
        self.seen, self.tree, self.spots, self.popup, self.base, self.parts, self.unseen = old.seen, old.tree, old.spots, old.popup, old.base, old.parts, old.unseen
        if self.unseen: self.read_unseen()  # there is time to read it while the person talks
    def read_unseen(self): self.popup, self.base, self.unseen, self.spots = True, self.unseen, None, []
