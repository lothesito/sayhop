"""A window that says nothing about what it shows and never stays still, like a chat that is working. Argument: its title."""

import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk

LABELS = [("Proyectos", 40, 120), ("Sesiones", 40, 170), ("Buscar", 40, 220), ("Enviar", 520, 420)]


def fill(app):
    win = Gtk.ApplicationWindow(application=app, title=sys.argv[1], default_width=700, default_height=500)
    area = Gtk.DrawingArea(hexpand=True, vexpand=True)
    n = [0]

    def draw(_, c, w, h):
        c.set_source_rgb(1, 1, 1)
        c.paint()
        c.set_font_size(20)
        for text, x, y in LABELS:
            c.set_source_rgb(0.85, 0.88, 1)
            c.rectangle(x - 12, y - 24, 130, 36)
            c.fill()
            c.set_source_rgb(0.3, 0.3, 0.35)
            c.move_to(x, y)
            c.show_text(text)
        for i in range(6):
            c.set_source_rgb(0.95, 0.6 + 0.06 * i, 0.5)
            c.rectangle(240 + (n[0] * 7 + i * 60) % 380, 120 + 40 * i, 50, 22)
            c.fill()

    area.set_draw_func(draw)
    win.set_child(area)
    win.present()
    GLib.timeout_add(80, lambda: n.__setitem__(0, n[0] + 1) or area.queue_draw() or True)


app = Gtk.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", fill)
app.run()
