"""Orders about whole windows and workspaces."""

import unittest
from types import SimpleNamespace
from unittest import mock

from platforms import here
from platforms.base import Space, Window
from sayhop import arrange


class AnyWindow(unittest.TestCase):
    """Orders on whole windows, on a desktop that only keeps what it was told."""

    def setUp(self):
        self.done = []
        self.open = {1: Window(1, "editor", "Editor", "", 1, (9, 9)), 2: Window(2, "org.example.terminal", "Terminal", "", 2, (9, 9))}

        def tell(name):
            return lambda *a: self.done.append((name, *(getattr(x, "id", x) for x in a))) or True

        self.desktop = SimpleNamespace(
            focused=lambda: self.open.get(1),
            find=lambda id: self.open.get(id),
            windows=lambda: list(self.open.values()),
            window_actions=lambda: dict(mitad=tell("half")),
            close=lambda id: self.closes(id),
            spaces=lambda: [Space(1, True, (1,)), Space(2, False, (2,))],
            go_to_space=tell("go"),
            send_to_space=tell("send"),
        )
        self.closes = lambda id: bool(self.open.pop(id))
        for p in (mock.patch.object(here, "desktop", self.desktop), mock.patch.object(arrange, "CLOSES", 0.1)):
            p.start()
            self.addCleanup(p.stop)
        self.arrange = arrange.Arrange()

    def go(self, route, window=("esta", 1), space=("ninguno", 1), allow=lambda q: True):
        return self.arrange.go(route, dict(sobre=window, espacio=space), allow)

    def test_offers_only_what_this_desktop_does(self):
        self.assertEqual(set(self.arrange.routes()), {"cerrar", "mitad", "mandar", "ir_espacio"})

    def test_another_window(self):
        self.assertTrue(self.go("mitad", ("v2", 0.9)))
        self.assertEqual(self.done, [("half", 2)])

    def test_the_next_workspace(self):
        self.go("mandar", ("v2", 0.9), ("siguiente", 0.9))
        self.go("ir_espacio", space=("e2", 0.9))
        self.assertEqual(self.done, [("send", 2, 2), ("go", 2)])

    def test_does_nothing_when_it_is_not_clear(self):
        for a in (
            ("mitad", ("v2", 0.3)),
            ("cerrar", ("v2", 0.7)),
            ("mitad", ("v9", 1)),
            ("mandar", ("v2", 1), ("e2", 0.3)),
            ("ir_espacio",),
        ):
            self.assertRaises(arrange.Unclear, self.go, *a)
        self.assertEqual(self.done, [])

    def test_a_terminal_closes_only_with_a_yes(self):
        self.go("cerrar", ("v2", 1), allow=lambda q: False)
        self.assertIn(2, self.open)
        self.go("cerrar", ("v2", 1))
        self.assertNotIn(2, self.open)

    def test_a_window_that_stays_is_not_closed(self):
        self.closes = lambda id: True
        self.assertRaises(arrange.Unclear, self.go, "cerrar")


if __name__ == "__main__":
    unittest.main()
