"""A window with one control of each kind, for the platform test. Argument: its title."""

import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, Gtk


def fill(app):
    win = Gtk.ApplicationWindow(application=app, title=sys.argv[1], default_width=420, default_height=320)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=70, margin_bottom=20, margin_start=20, margin_end=20)
    count = Gtk.Label(label="Cuenta: 0")
    button = Gtk.Button(label="Contar")
    n = [0]

    def add(_):
        n[0] += 1
        count.set_label(f"Cuenta: {n[0]}")

    button.connect("clicked", add)
    check = Gtk.CheckButton(label="Acepto")
    off = Gtk.Button(label="Apagado", sensitive=False)
    entry = Gtk.Entry()
    entry.update_property([Gtk.AccessibleProperty.LABEL], ["Nombre"])
    for w in (count, button, off, check, entry):
        box.append(w)
    win.set_child(box)
    win.present()


app = Gtk.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", fill)
app.run()
