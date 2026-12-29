"""What Sayhop needs from an operating system. Each system implements this once; the rest of the program only knows these names."""

from __future__ import annotations

import os
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Container, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any, NamedTuple

Box = tuple[float, float, float, float]  # x, y, width, height


class Gone(Exception):
    """An element or its program stopped answering, usually because the screen changed."""


class NotPublished(Exception):
    """The program does not publish its elements."""


@dataclass(frozen=True)
class Window:
    id: int
    app: str  # stable identifier of the program
    name: str  # what a person calls the program
    title: str
    pid: int
    size: tuple[int, int]
    order: int = 0  # grows with each window that opens
    focused_at: float = 0  # grows each time a window takes the focus
    raw: Any = field(default=None, compare=False, repr=False)


class Tab(NamedTuple):
    """A page that is open in a browser."""

    browser: Program
    title: str
    url: str  # nothing when the browser does not say it
    show: Callable[[], bool]  # brings it to the front


@dataclass(frozen=True)
class Output:
    """One monitor, in the coordinates of the desktop."""

    name: str
    x: float
    y: float
    width: float
    height: float
    scale: float = 1.0


@dataclass(frozen=True)
class Space:
    """One workspace."""

    number: int  # as the person counts them, from 1
    focused: bool
    windows: tuple[int, ...] = ()  # ids


@dataclass(frozen=True)
class Program:
    name: str
    about: str
    app: str
    launch: Callable[[], bool] = field(compare=False, repr=False)
    alias: str = ""  # its windows may use another name
    visit: Callable[[str], bool] | None = field(default=None, compare=False, repr=False)  # opens an address with it

    def owns(self, win: Window) -> bool:
        return bool(win.app) and win.app.lower() in (self.app.lower(), self.alias.lower())


class Node:
    """One element of a window. Roles use the AT-SPI names ("button", "check box", "entry"…) on every system.

    States: active, checked, editable, focused, multi_line, pressed, selected, sensitive (it can be used), showing."""

    __slots__ = ()
    role = ""
    name = ""
    floats = False  # drawn outside the window and over everything, like the menus of macOS

    def states(self) -> Container[str]:
        return ()

    def attributes(self) -> dict[str, str]:
        return {}

    def count(self) -> int:
        return 0

    def children(self) -> Iterable[Node]:
        return ()

    def parent(self) -> Node | None:
        return None

    def box(self) -> Box | None:
        """From the corner of the window, in the units of the program."""
        return None

    def at(self, x: float, y: float) -> Node | None:
        return None

    def reveal(self) -> None:
        """Scrolls until the element is visible."""

    def text(self, end: int = -1) -> str:
        raise Gone("no text")

    def caret(self) -> int:
        raise Gone("no text")

    def clickable(self) -> bool:
        return False

    def cells(self) -> Iterable[Node]:
        """The written cells on screen, when this is a table too big to list."""
        return ()

    def refresh(self, deep: bool = True) -> None:
        """Forgets what was read before."""


@dataclass
class Frame:
    """The root of a window, and how to read it."""

    node: Node
    pixels: bool = False  # answers in pixels, not in points
    lazy: bool = False  # builds its tree only after somebody asks


class Popup(Node):
    """A menu that is not in the tree of the window. `size` and `rows`, the (top, height) of its entries, are in points. Its children have a box
    once somebody finds out its `corner`, from the one of the window."""

    __slots__ = ()
    size: tuple[float, float]
    rows: list[tuple[float, float]]
    corner: tuple[float, float] | None
    beside: tuple[float, float, float, float] | None  # the box of the entry that opened it, if it is a submenu


class Popups:
    """The menus that a program opens and leaves out of the tree of its window. This is for the systems where that does not happen."""

    def start(self, node: Node) -> None:
        """Listens to the program of this node from now on. A right click or a drop is about to happen."""

    def open(self) -> list[Popup]:
        """The ones that are on screen now, from the first to the last."""
        return []

    def stop(self) -> None: ...


class Desktop(ABC):
    """Windows, monitors and pictures."""

    bar_in_pictures = True  # our own piece shows in the pictures of a window
    focus_follows_pointer = True  # crossing another window with the pointer may give it the focus
    lacks: dict[str, str] = {}  # the same as Platform.lacks, for this desktop

    @abstractmethod
    def focused(self) -> Window | None: ...
    @abstractmethod
    def windows(self) -> list[Window]: ...
    @abstractmethod
    def focus(self, id: int) -> bool: ...
    @abstractmethod
    def close(self, id: int) -> bool: ...
    @abstractmethod
    def output(self) -> Output:
        """The monitor that has the focus."""

    @abstractmethod
    def free_area(self, out: Output) -> Box:
        """What panels leave free, from the corner of the monitor. May be slow."""

    @abstractmethod
    def corner(self, win: Window, area: Box, out: Output) -> tuple[float, float]:
        """Top left corner of the window, from the corner of the monitor."""

    @abstractmethod
    def layout(self, win: Window) -> Any:
        """A value that changes when something moves or resizes the window."""

    @abstractmethod
    def picture(self, win: Window, box: Box):
        """The window as an RGB picture. `box` is its place on the desktop."""

    def window_actions(self) -> dict[str, Callable[[Window], bool]]:
        """What can be done to any window, open or behind others. Closing is `close`."""
        return {}

    def spaces(self) -> list[Space]:
        """The workspaces of the monitor that has the focus. Empty when they cannot be chosen."""
        return []

    def go_to_space(self, number: int) -> bool:
        return False

    def send_to_space(self, win: Window, number: int) -> bool:
        return False

    def full_screen(self) -> bool:
        """Does the window that has the focus take its whole monitor? Then our own piece goes away while it has nothing to say, like every bar."""
        w = self.focused()
        if not w:
            return False
        o = self.output()
        return w.size[0] >= o.width and w.size[1] >= o.height

    def changes(self) -> Iterator[None]:
        """One value each time that the windows may have changed. A desktop that can tell it should not be asked all the time."""
        while True:
            yield
            time.sleep(1)

    def settled(self, win: Window) -> Window:
        """Waits until the window stops sliding into place."""
        return win

    def find(self, id: int) -> Window | None:
        return next((w for w in self.windows() if w.id == id), None)

    def opener(self, win: Window) -> Window | None:
        """The window of the same program that was there before this one: `win` is probably its dialog."""
        return max((w for w in self.windows() if w.pid == win.pid and w.order < win.order), key=lambda w: w.order, default=None)


class Platform(ABC):
    name = ""
    talk_key: tuple[int, ...] = ()  # codes of the keys that people hold to talk
    stop_key: tuple[int, ...] = ()  # two taps stop everything
    shortcut_keys: dict[
        int, str
    ] = {}  # the keys that can be a shortcut by themselves, because they write nothing, and what a person calls them
    modifiers: dict[int, str] = {}  # the ones of the left side that make a combination with any other key
    other_keys: dict[int, str] = {}  # names of the keys that only serve in a combination
    mouse_buttons: tuple[int, ...] = ()  # the ones that always mean a click
    back_keys: list[str] = []  # previous page in a browser
    private_apps: tuple[str, ...] = ()  # they show passwords or run what you type
    private_titles = ("private browsing", "navegación privada", "navegação privativa", "incognito", "incógnito", "anônima", "inprivate")
    lacks: dict[str, str] = {}  # what this system cannot do → why. tests/contract.py fails when something is missing and is not here
    desktop: Desktop

    @abstractmethod
    def frame(self, win: Window) -> Frame:
        """The elements of a window. Raises NotPublished."""

    @abstractmethod
    def frame_by_title(self, title: str) -> Frame: ...

    def popups(self) -> Popups:
        return Popups()

    @abstractmethod
    def accessibility(self, on: bool | None = None) -> bool:
        """Reads or sets the switch that makes programs publish their elements."""

    def opened_too_early(self, win: Window) -> bool:
        """The window publishes nothing: would it, if its program was opened again now?"""
        return False

    @abstractmethod
    def actions(self) -> dict[str, Callable[[], str | bool | None]]:
        """What this computer can do by itself. Each action answers what to tell the person, or something false."""

    def players(self) -> dict[str, Callable[[], str | bool | None]]:
        """The programs that can play something right now, and what makes each one play. Not every system says it."""
        return {}

    @abstractmethod
    def programs(self) -> list[Program]: ...
    @abstractmethod
    def open_url(self, url: str, browser: Program | None = None) -> None:
        """Opens a page in that browser or in the usual one, and brings its window to the front."""

    def browsers(self) -> list[Program]:
        """The ones that are installed."""
        return []

    def tabs(self, browsers: list[Program]) -> list[Tab]:
        """The pages that are open in them. Not every system says it."""
        return []

    @abstractmethod
    def recorder(self, hands: str, microphone: str = "") -> list[str]:
        """Command that writes the microphone to stdout: raw, 16 bits, 24 kHz, mono."""

    def microphones(self) -> list[tuple[str, str]]:
        """(identifier for `recorder`, name). Empty when only the settings of the system can choose."""
        return []

    def language(self) -> str:
        """The one in which the person reads, as the system writes it: «es_MX.UTF-8», «en-US»."""
        return next((told for name in ("LC_ALL", "LC_MESSAGES", "LANG") if (told := os.environ.get(name))), "")

    def missing_permissions(self, hands: str, ask: bool = False) -> list[str]:
        """Names of what the person still has to allow in the settings of the system. With `ask`, the system shows its own questions."""
        return []

    @abstractmethod
    def checks(self, hands: str) -> Iterator[tuple[bool, str, str]]:
        """(is it fine, what, how to fix it)"""
