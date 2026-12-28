"""The part of a monitor that panels leave free.

Wayland does not tell it. A transparent surface asks for all the free space for an instant, with a dot in its first corner, and a picture says
where the dot is. The surface is a process of its own: GTK must not live inside the agent."""

import json
import subprocess
import sys
import time

from PIL import ImageChops

INK = (253, 2, 251)


def measure(out, shot):
    p = subprocess.Popen([sys.executable, __file__], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        w, h = json.loads(p.stdout.readline() or "[0, 0]")
        t = time.time()
        while w and time.time() - t < 2:
            im = shot((out.x, out.y, out.width, out.height))
            r, g, b = im.split()
            dot = ImageChops.darker(
                ImageChops.darker(r.point(lambda v: 255 * (v > 235)), g.point(lambda v: 255 * (v < 22))), b.point(lambda v: 255 * (v > 235))
            ).getbbox()
            if dot:
                k = im.width / out.width
                return round(dot[0] / k), round(dot[1] / k), w, h
            time.sleep(0.04)
    finally:
        p.stdin.close()
        p.wait()
    return 0, 0, out.width, out.height


def probe():
    from ctypes import CDLL

    CDLL("libgtk4-layer-shell.so.0")
    import threading

    import cairo
    import gi

    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gdk, GLib, Gtk
    from gi.repository import Gtk4LayerShell as Layer

    app = Gtk.Application()

    def start(app):
        css = Gtk.CssProvider()
        css.load_from_data(b"window { background: transparent; }")
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 900)
        w = Gtk.ApplicationWindow(application=app)
        Layer.init_for_window(w)
        Layer.set_namespace(w, "sayhop")
        Layer.set_layer(w, Layer.Layer.OVERLAY)
        Layer.set_keyboard_mode(w, Layer.KeyboardMode.NONE)
        for e in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(w, e, True)
        area = Gtk.DrawingArea(hexpand=True, vexpand=True)
        told = []

        def draw(_, cr, width, height):
            cr.set_source_rgb(*(v / 255 for v in INK))
            cr.rectangle(0, 0, 4, 4)
            cr.fill()
            if not told:
                told.append(1)
                print(json.dumps([width, height]), flush=True)

        area.set_draw_func(draw)
        w.set_child(area)
        w.connect("map", lambda *_: w.get_surface().set_input_region(cairo.Region()))
        w.present()
        threading.Thread(target=lambda: (sys.stdin.read(), GLib.idle_add(app.quit)), daemon=True).start()

    app.connect("activate", start)
    app.run([])


if __name__ == "__main__":
    probe()
