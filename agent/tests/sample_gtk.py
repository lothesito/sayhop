"""A window with one control of each kind, for the platform test. Argument: its title."""

import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GObject, Gtk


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
    right = Gtk.GestureClick(button=3)
    right.connect("pressed", lambda *_: count.set_label("Clic derecho"))
    button.add_controller(right)
    check = Gtk.CheckButton(label="Acepto")
    off = Gtk.Button(label="Apagado", sensitive=False)
    entry = Gtk.Entry()
    entry.update_property([Gtk.AccessibleProperty.LABEL], ["Nombre"])
    pair = Gtk.Box(spacing=120)
    for name in ("Ficha", "Caja"):
        pair.append(Gtk.Button(label=name))
    piece, place = pair.get_first_child(), pair.get_last_child()
    drag = Gtk.DragSource()
    drag.connect("prepare", lambda *_: Gdk.ContentProvider.new_for_value("Ficha"))
    piece.add_controller(drag)
    drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.COPY)
    drop.connect("drop", lambda _, what, *at: count.set_label(f"{what} en Caja") or True)
    place.add_controller(drop)
    for w in (count, button, off, check, entry, pair):
        box.append(w)
    win.set_child(box)
    win.present()


app = Gtk.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", fill)
app.run()
