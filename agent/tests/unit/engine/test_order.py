"""What an order remembers, tells the models and costs."""

import threading
import unittest

from engine import choose
from engine.ledger import Ledger
from engine.order import Order


class Orders(unittest.TestCase):
    def test_the_next_one_remembers(self):
        first = Order("pon jazz", notes=["a"])
        second = first.next("no, el otro")
        second.notes.append("b")
        self.assertEqual((second.before, second.earlier, second.next("ese").told), ("pon jazz", ["a"], ["a", "b"]))

    def test_only_what_was_done_counts(self):
        order = Order("x")
        order.step("a").failed = "no"
        order.step("b")
        self.assertEqual(order.done, 1)


class AsData(unittest.TestCase):
    """The text of the window, for Jev."""

    def test_what_it_says_of_each_element(self):
        found, loose = choose.as_data(
            "# Radio\n[1] botón «Encender» (marcado)\n[4] fila: Jazz · 98.1 · [5] botón «☆» de Jazz\n98 canciones"
        )
        self.assertEqual(
            (found[1]["nombre"], found[1]["seccion"], found[5]["tipo"], loose), ("Encender", "Radio", "botón", ["Radio", "98 canciones"])
        )


class Bill(unittest.TestCase):
    def test_many_threads_pay(self):
        ledger = Ledger()
        threads = [threading.Thread(target=lambda: [ledger.paid(dict(usage=dict(cost=1))) for _ in range(500)]) for _ in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(ledger.usd, 4000)


if __name__ == "__main__":
    unittest.main()
