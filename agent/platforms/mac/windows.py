"""Windows, monitors and pictures on macOS."""

import os
import subprocess
import tempfile

import AppKit
import Quartz
from PIL import Image

from ..base import Desktop, Gone, Output, Window
from . import ax

MODAL = 8  # level of the dialogs that block their program; normal windows are 0, floating panels 3 and our own piece 25
MIN_SIDE = 40  # smaller ones are not windows that a person sees


def _listed():
    """Windows on screen, from front to back."""
    found = (
        Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements, Quartz.kCGNullWindowID
        )
        or ()
    )
    return [
        w
        for w in found
        if 0 <= w["kCGWindowLayer"] <= MODAL and min(w["kCGWindowBounds"]["Width"], w["kCGWindowBounds"]["Height"]) >= MIN_SIDE
    ]


class MacDesktop(Desktop):
    bar_in_pictures = False  # each window is photographed alone, whatever is over it
    focus_follows_pointer = False

    def _window(self, w, depth=0):
        pid, b = w["kCGWindowOwnerPID"], w["kCGWindowBounds"]
        app = AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
        name = w.get("kCGWindowOwnerName") or ""
        return Window(
            w["kCGWindowNumber"],
            app and app.bundleIdentifier() or name,
            app and app.localizedName() or name,
            w.get("kCGWindowName") or "",
            pid,
            (round(b["Width"]), round(b["Height"])),
            w["kCGWindowNumber"],
            -depth,
            (b["X"], b["Y"]),
        )

    def windows(self):
        return [self._window(w, i) for i, w in enumerate(_listed())]

    def focused(self):
        """The same rule as hands/internal/host/host_darwin.m: both must agree on which window it is."""
        listed = _listed()
        front = next((w for w in listed if w["kCGWindowLayer"] == 0), None)
        if not front:
            return None
        app = ax.application(front["kCGWindowOwnerPID"])
        id = front["kCGWindowNumber"]
        try:
            if ax.get(app, "AXFrontmost") is False:
                return None  # the active program has no windows
            id = ax.window_id(ax.get(app, "AXFocusedWindow")) or id
        except Gone:
            pass
        return next((self._window(w, i) for i, w in enumerate(listed) if w["kCGWindowNumber"] == id), None)

    def _reference(self, id):
        w = self.find(id)
        if not w:
            return None, None
        app = ax.application(w.pid)
        return app, next((r for r in ax.get(app, "AXWindows") or () if ax.window_id(r) == id), None)

    def focus(self, id):
        app, ref = self._reference(id)
        if ref is None:
            return False
        ax.AS.AXUIElementPerformAction(ref, "AXRaise")
        ax.AS.AXUIElementSetAttributeValue(ref, "AXMain", True)
        return ax.AS.AXUIElementSetAttributeValue(app, "AXFrontmost", True) == 0

    def close(self, id):
        ref = self._reference(id)[1]
        button = ref is not None and (ax.get(ref, "AXCloseButton") or ax.get(ref, "AXCancelButton"))
        return bool(button) and ax.AS.AXUIElementPerformAction(button, "AXPress") == 0

    lacks = dict(
        flotar="every window of macOS floats",
        spaces="macOS has no public way to choose a desktop by its number",
        ventana_izquierda="the windows of macOS have no order",
        ventana_derecha="the windows of macOS have no order",
    )

    def window_actions(self):
        def full(w):
            ref = self._reference(w.id)[1]
            return ref is not None and ax.AS.AXUIElementSetAttributeValue(ref, "AXFullScreen", not ax.get(ref, "AXFullScreen")) == 0

        def put(place):
            """`place`: from the free area of its monitor and the window now, to the new window. All as (x, y, width, height)."""

            def do(w):
                ref = self._reference(w.id)[1]
                out = self._output(self._screen(w))
                x, y, width, height = self.free_area(out)
                return ref is not None and ax.put(ref, *place((out.x + x, out.y + y, width, height), (*w.raw, *w.size)))

            return do

        def wider(k):
            return lambda a, w: (max(a[0], min(w[0], a[0] + a[2] - (n := min(a[2], w[2] + k * a[2])))), w[1], n, w[3])

        return dict(
            maximizar=put(lambda a, w: a),
            pantalla_completa=full,
            mitad=put(lambda a, w: (min(w[0], a[0] + a[2] / 2), a[1], a[2] / 2, a[3])),
            mas_ancha=put(wider(0.15)),
            mas_angosta=put(wider(-0.15)),
            mover_izquierda=put(lambda a, w: (a[0], a[1], a[2] / 2, a[3])),
            mover_derecha=put(lambda a, w: (a[0] + a[2] / 2, a[1], a[2] / 2, a[3])),
        )

    def _screen(self, w=None):
        """The monitor that shows most of a window, by default the focused one."""
        screens = list(AppKit.NSScreen.screens())
        w = w or self.focused()
        if not w:
            return screens[0]

        def shared(s):
            o = self._output(s)
            return max(0, min(o.x + o.width, w.raw[0] + w.size[0]) - max(o.x, w.raw[0])) * max(
                0, min(o.y + o.height, w.raw[1] + w.size[1]) - max(o.y, w.raw[1])
            )

        return max(screens, key=shared)

    def _output(self, s):
        """AppKit counts from the bottom of the main monitor; everything else here, from its top."""
        f = s.frame()
        top = AppKit.NSScreen.screens()[0].frame().size.height
        return Output(
            str(s.deviceDescription()["NSScreenNumber"]),
            f.origin.x,
            top - f.origin.y - f.size.height,
            f.size.width,
            f.size.height,
            s.backingScaleFactor(),
        )

    def output(self):
        return self._output(self._screen())

    def free_area(self, out):
        s = next(s for s in AppKit.NSScreen.screens() if self._output(s) == out)
        f, v = s.frame(), s.visibleFrame()
        return v.origin.x - f.origin.x, f.origin.y + f.size.height - v.origin.y - v.size.height, v.size.width, v.size.height

    def full_screen(self):
        """Beside the camera of some screens there is no window, so the size does not tell it."""
        w = self.focused()
        ref = w and self._reference(w.id)[1]
        try:
            return bool(ref is not None and ax.get(ref, "AXFullScreen"))
        except Gone:
            return False

    def corner(self, win, area, out):
        return win.raw[0] - out.x, win.raw[1] - out.y

    def layout(self, win):
        return (w := self.find(win.id)) and (w.raw, w.size)

    def picture(self, win, box):
        """Only this window, without what covers it. The file never outlives the call."""
        fd, path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        try:
            subprocess.run(["screencapture", "-x", "-o", "-l", str(win.id), path], check=True, timeout=5)
            with Image.open(path) as im:
                return im.convert("RGB")
        finally:
            os.unlink(path)
