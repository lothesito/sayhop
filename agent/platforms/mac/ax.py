"""Elements that macOS programs publish through the accessibility API (AXUIElement), with the role names that the rest of Sayhop uses."""

import ctypes

import ApplicationServices as AS
import objc
import Quartz
from CoreFoundation import CFEqual, CFHash

from ..base import Frame, Gone, Node, NotPublished

TIMEOUT = 1.5  # seconds that a program has to answer
READ = (
    "AXRole",
    "AXSubrole",
    "AXTitle",
    "AXDescription",
    "AXValue",
    "AXEnabled",
    "AXSelected",
    "AXFocused",
    "AXPosition",
    "AXSize",
    "AXPlaceholderValue",
    "AXHelp",
)
ROLES = dict(
    AXButton="button",
    AXMenuButton="button",
    AXDisclosureTriangle="toggle button",
    AXPopUpButton="combo box",
    AXCheckBox="check box",
    AXRadioButton="radio button",
    AXLink="link",
    AXMenuItem="menu item",
    AXMenuBarItem="menu item",
    AXTextField="entry",
    AXTextArea="entry",
    AXComboBox="entry",
    AXStaticText="static",
    AXImage="image",
    AXSlider="slider",
    AXIncrementor="spin button",
    AXHeading="heading",
    AXWebArea="document web",
    AXRow="row",
    AXCell="cell",
)
SUBROLES = dict(
    AXSwitch="switch", AXToggle="toggle button", AXTabButton="page tab", AXSecureTextField="password text", AXSearchField="entry"
)
WINDOW_BUTTONS = dict(
    AXCloseButton="Cerrar ventana",
    AXMinimizeButton="Minimizar ventana",
    AXFullScreenButton="Pantalla completa",
    AXZoomButton="Agrandar ventana",
)  # macOS gives them no name
CONTROLS = {"button", "toggle button", "check box", "radio button", "combo box", "entry", "switch", "slider", "link", "password text"}
LAZY = (
    "chrome",
    "chromium",
    "electron",
    "edge",
    "brave",
    "arc",
    "vivaldi",
    "opera",
    "slack",
    "discord",
    "vscode",
    "spotify",
    "notion",
    "figma",
)

_lib = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
_window_of = _lib._AXUIElementGetWindow  # not in the public headers, and the only way to know which window an element is
_window_of.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]


def window_id(ref):
    n = ctypes.c_uint32()
    return n.value if ref is not None and _window_of(objc.pyobjc_id(ref), ctypes.byref(n)) == 0 else 0


def get(ref, attribute):
    """The value of an attribute, or None when the element does not have it."""
    error, v = AS.AXUIElementCopyAttributeValue(ref, attribute, None)
    if error in (AS.kAXErrorInvalidUIElement, AS.kAXErrorCannotComplete):
        raise Gone(f"{attribute}: {error}")
    return v if error == 0 else None


def application(pid):
    a = AS.AXUIElementCreateApplication(pid)
    AS.AXUIElementSetMessagingTimeout(a, TIMEOUT)
    return a


def _pair(value, kind):
    if value is None:
        return None
    ok, v = AS.AXValueGetValue(value, kind, None)
    return tuple(v) if ok else None


def _box(position, size):
    p, s = _pair(position, AS.kAXValueCGPointType), _pair(size, AS.kAXValueCGSizeType)
    return p and s and (*p, *s)


def place(ref):
    """Where an element is on the desktop."""
    return _box(get(ref, "AXPosition"), get(ref, "AXSize"))


def put(ref, x, y, width, height):
    """Moves and resizes a window. Twice the place: a window that does not fit where it is refuses to grow."""
    place = AS.AXValueCreate(AS.kAXValueCGPointType, Quartz.CGPoint(x, y))
    size = AS.AXValueCreate(AS.kAXValueCGSizeType, Quartz.CGSize(width, height))
    return [AS.AXUIElementSetAttributeValue(ref, a, v) for a, v in (("AXPosition", place), ("AXSize", size), ("AXPosition", place))][
        1:
    ] == [0, 0]


class Context:
    """What the elements of one window share: the program and the corner of the window."""

    def __init__(self, app, window):
        self.app, self.window = app, window
        self.move()

    def move(self):
        b = place(self.window)
        self.corner = b[:2] if b else (0, 0)


class Element(Node):
    """Reads several attributes in one question, because each question goes to another process."""

    __slots__ = ("ref", "where", "_read")

    def __init__(self, ref, where):
        self.ref, self.where, self._read = ref, where, None

    def __eq__(self, other):
        return isinstance(other, Element) and bool(CFEqual(self.ref, other.ref))

    def __hash__(self):
        return CFHash(self.ref)

    def _get(self, attribute):
        if self._read is None:
            error, values = AS.AXUIElementCopyMultipleAttributeValues(self.ref, READ, 0, None)
            if error:
                raise Gone(str(error))
            self._read = {
                k: None if type(v).__name__ == "AXValueRef" and AS.AXValueGetType(v) == AS.kAXValueAXErrorType else v
                for k, v in zip(READ, values)
            }
        return self._read.get(attribute)

    def _actions(self):
        error, names = AS.AXUIElementCopyActionNames(self.ref, None)
        return tuple(names or ()) if not error else ()

    @property
    def role(self):
        role = SUBROLES.get(self._get("AXSubrole")) or ROLES.get(self._get("AXRole"), self._get("AXRole") or "")
        if role == "row" and not self._has_control():
            return "list item"  # a plain row is one thing to choose
        if role in ("image", "AXGroup") and "AXOpen" in self._actions():
            return "icon"  # a file in the Finder
        return role

    @property
    def name(self):
        own = self._get("AXTitle") or self._get("AXDescription") or WINDOW_BUTTONS.get(self._get("AXSubrole"))
        role = self._get("AXRole")
        if role == "AXPopUpButton" and own and self._value():
            return f"{own}: {self._value()}"  # the choice of now
        if own:
            return str(own)
        if role == "AXStaticText":
            return self._value()
        if role == "AXRow" or role in ("AXImage", "AXGroup") and "AXOpen" in self._actions():
            return " · ".join(self._words())[:120]
        label = get(self.ref, "AXTitleUIElement") if role in ("AXTextField", "AXComboBox", "AXPopUpButton", "AXSlider") else None
        if label is not None:
            return Element(label, self.where).name
        return self._value() if role == "AXPopUpButton" else str(self._get("AXHelp") or "")  # the help of an icon says what it does

    def _value(self):
        v = self._get("AXValue")
        return v if isinstance(v, str) else ""

    def _inside(self, depth=4):
        for c in self.children():
            yield c
            if depth:
                yield from c._inside(depth - 1)

    def _has_control(self):
        return any(c._get("AXRole") not in ("AXTextField", "AXStaticText") and c.role in CONTROLS for c in self._inside(2))

    def _words(self):
        """The texts of a row. File names are fields that can be edited."""
        return [
            w
            for c in self._inside()
            if c._get("AXRole") in ("AXStaticText", "AXTextField") and (w := (c._value() or str(c._get("AXTitle") or "")).strip())
        ]

    @property
    def floats(self):
        return self._get("AXRole") in ("AXMenuItem", "AXMenuBarItem")

    def states(self):
        s = {"showing"}
        if self._get("AXEnabled") is not False:
            s.add("sensitive")
        if self._get("AXSelected"):
            s.add("selected")
        if self._get("AXFocused"):
            s.add("focused")
        role = self._get("AXRole")
        if role in ("AXCheckBox", "AXRadioButton") and self._get("AXValue") == 1:
            s.add("checked")
        if role in ("AXTextField", "AXTextArea", "AXComboBox"):
            s.add("editable")
        if role == "AXTextArea":
            s.add("multi_line")
        if role == "AXMenuItem" and get(self.ref, "AXMenuItemMarkChar"):
            s.add("checked")
        return s

    def attributes(self):
        p = self._get("AXPlaceholderValue")
        return {"placeholder-text": str(p)} if p else {}

    def _children(self):
        return get(self.ref, "AXChildren") or ()

    def count(self):
        return len(self._children())

    def children(self):
        return [Element(c, self.where) for c in self._children()]

    def parent(self):
        p = get(self.ref, "AXParent")
        return Element(p, self.where) if p is not None else None

    def box(self):
        fresh = self._read is None  # the first time it comes with the rest; after that it may have moved
        try:
            b = _box(self._get("AXPosition"), self._get("AXSize")) if fresh else place(self.ref)
        except Gone:
            return None
        return b and (b[0] - self.where.corner[0], b[1] - self.where.corner[1], b[2], b[3])

    def at(self, x, y):
        error, e = AS.AXUIElementCopyElementAtPosition(self.where.app, x + self.where.corner[0], y + self.where.corner[1], None)
        return Element(e, self.where) if not error and e is not None else None

    def reveal(self):
        AS.AXUIElementPerformAction(self.ref, "AXScrollToVisible")

    def text(self, end=-1):
        v = get(self.ref, "AXValue")
        if not isinstance(v, str):
            raise Gone("no text")
        return v if end < 0 else v[:end]

    def caret(self):
        r = _pair(get(self.ref, "AXSelectedTextRange"), AS.kAXValueCFRangeType)
        if not r:
            raise Gone("no caret")
        return r[0]

    def clickable(self):
        return self._get("AXRole") == "AXRow" or "AXPress" in self._actions()

    def cells(self):
        return [c for r in get(self.ref, "AXVisibleRows") or () for c in Element(r, self.where)._inside(1) if c._value()]

    def refresh(self, deep=True):
        self._read = None


class Root(Element):
    """A window and the menu bar of its program. On macOS the menus are not inside the window, but people do not make that difference."""

    __slots__ = ()

    def children(self):
        return [*super().children(), *self._popup(), *self._menus()]

    def count(self):
        return len(self.children())

    def refresh(self, deep=True):
        super().refresh(deep)
        self.where.move()

    def _menus(self):
        bar = get(self.where.app, "AXMenuBar")
        for item in Element(bar, self.where).children()[1:] if bar is not None else ():  # the first one is the Apple menu
            yield item
            yield from self._open(item)

    def _popup(self):
        """The entries of a contextual menu or of the list of a pop-up button. It opens under the pointer or has the focus."""
        p = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
        error, under = AS.AXUIElementCopyElementAtPosition(self.where.app, p.x, p.y, None)
        for e in (under if not error else None, get(self.where.app, "AXFocusedUIElement")):
            if (menu := self._menu_of(e)) is None:
                continue
            for entry in Element(menu, self.where).children():
                if entry._get("AXTitle"):
                    yield entry
                    yield from self._open(entry)
            return

    def _menu_of(self, e):
        """The menu that has this element, unless it hangs from the menu bar: that one is already listed."""
        for _ in range(3):
            if e is None:
                return None
            if get(e, "AXRole") == "AXMenu":
                up = get(e, "AXParent")
                return None if up is not None and get(up, "AXRole") in ("AXMenuBarItem", "AXMenuItem") else e
            e = get(e, "AXParent")

    def _open(self, item):
        """The entries of a menu that is open now, and of its open submenus."""
        if not item._get("AXSelected"):
            return
        for menu in item.children():
            for entry in menu.children():
                if entry._get("AXTitle"):
                    yield entry
                    yield from self._open(entry)


def frame(win):
    app = application(win.pid)
    windows = [w for w in get(app, "AXWindows") or () if window_id(w) == win.id]
    ref = windows[0] if windows else next((w for w in (get(app, "AXFocusedWindow"),) if window_id(w) == win.id), None)
    if ref is None:
        raise NotPublished(win.name)
    lazy = any(k in (win.app + win.name).lower() for k in LAZY)
    if lazy:  # programs made with Chromium publish the page only when somebody says that it is needed
        AS.AXUIElementSetAttributeValue(app, "AXManualAccessibility", True)
        AS.AXUIElementSetAttributeValue(app, "AXEnhancedUserInterface", True)
    return Frame(Root(ref, Context(app, ref)), lazy=lazy)
