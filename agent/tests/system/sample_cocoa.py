"""A window with one control of each kind, for the platform test. Argument: its title."""

import sys

import AppKit as K
import objc


class Piece(K.NSButton):
    """It can be dragged to the box, and it notices the right button."""

    def mouseDown_(self, event):
        self.moves = 0

    def mouseDragged_(self, event):
        self.moves += 1

    def mouseUp_(self, event):
        if self.moves > 5 and K.NSPointInRect(event.locationInWindow(), self.box.frame()):
            self.count.setStringValue_("Ficha en Caja")

    def rightMouseDown_(self, event):
        self.count.setStringValue_("Clic derecho")


class Sample(K.NSObject):
    def applicationDidFinishLaunching_(self, _):
        self.n = 0
        self.win = K.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((300, 300), (420, 320)),
            K.NSWindowStyleMaskTitled | K.NSWindowStyleMaskClosable | K.NSWindowStyleMaskResizable,
            K.NSBackingStoreBuffered,
            False,
        )
        self.win.setTitle_(sys.argv[1])
        self.count = K.NSTextField.labelWithString_("Cuenta: 0")
        entry = K.NSTextField.alloc().initWithFrame_(((20, 60), (300, 24)))
        entry.setAccessibilityLabel_("Nombre")
        color = K.NSPopUpButton.alloc().initWithFrame_pullsDown_(((20, 20), (160, 26)), False)
        color.addItemsWithTitles_(["Rojo", "Verde"])
        color.setAccessibilityLabel_("Color")
        button = K.NSButton.buttonWithTitle_target_action_("Contar", self, b"add:")
        check = K.NSButton.checkboxWithTitle_target_action_("Acepto", None, None)
        off = K.NSButton.buttonWithTitle_target_action_("Apagado", None, None)
        off.setEnabled_(False)
        off.setFrame_(((230, 170), (150, 30)))
        self.win.contentView().addSubview_(off)
        for v, y in ((self.count, 220), (button, 170), (check, 120)):
            v.setFrame_(((20, y), (200, 30)))
            self.win.contentView().addSubview_(v)
        piece = Piece.buttonWithTitle_target_action_("Ficha", None, None)
        piece.box = K.NSButton.buttonWithTitle_target_action_("Caja", None, None)
        piece.count = self.count
        for v, x in ((piece, 20), (piece.box, 280)):
            v.setFrame_(((x, 270), (100, 30)))
            self.win.contentView().addSubview_(v)
        for v in (entry, color):
            self.win.contentView().addSubview_(v)
        self.win.makeKeyAndOrderFront_(None)
        K.NSApp.activateIgnoringOtherApps_(True)

    @objc.typedSelector(b"v@:@")
    def add_(self, _):
        self.n += 1
        self.count.setStringValue_(f"Cuenta: {self.n}")

    @objc.typedSelector(b"v@:@")
    def reset_(self, _):
        self.n = 0
        self.count.setStringValue_("Cuenta: 0")

    def applicationShouldTerminateAfterLastWindowClosed_(self, _):
        return True


def menu_bar(target):
    bar = K.NSMenu.alloc().init()
    for title, entries in (("Muestra", ()), ("Edición", ()), ("Prueba", (("Reiniciar", b"reset:"),))):
        item = bar.addItemWithTitle_action_keyEquivalent_(title, None, "")
        menu = K.NSMenu.alloc().initWithTitle_(title)
        item.setSubmenu_(menu)
        if title == "Edición":
            menu.addItemWithTitle_action_keyEquivalent_("Seleccionar todo", b"selectAll:", "a")  # without it Command+A does nothing
        for name, action in entries:
            menu.addItemWithTitle_action_keyEquivalent_(name, action, "").setTarget_(target)
    return bar


app = K.NSApplication.sharedApplication()
app.setActivationPolicy_(K.NSApplicationActivationPolicyRegular)
sample = Sample.alloc().init()
app.setDelegate_(sample)
app.setMainMenu_(menu_bar(sample))
app.run()
