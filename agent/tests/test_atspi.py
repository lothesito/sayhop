"""What the Linux programs publish. Without a desktop: the objects of the library are made up."""

import sys
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock


@unittest.skipUnless(sys.platform == "linux", "AT-SPI is of Linux")
class OneAtATime(unittest.TestCase):
    """Two threads that ask at once wait for each other's answer until the library gives up, 20 seconds later."""

    def test_no_two_calls_at_once(self):
        try:
            from platforms.linux.atspi import Element
        except (ImportError, ValueError):
            self.skipTest("PyGObject is not installed")
        now, most = [], []

        def call(*_):
            now.append(1)
            most.append(len(now))
            time.sleep(0.002)
            now.pop()
            return 0

        o = SimpleNamespace(
            **dict.fromkeys(("get_role_name", "get_name", "get_child_count", "do_action", "get_process_id", "clear_cache"), call)
        )

        def ask():
            e = Element(o)
            for _ in range(5):
                e.role, e.name, e.count(), e.press(), e.pid(), e.refresh()

        threads = [threading.Thread(target=ask) for _ in range(4)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual((len(most), max(most)), (120, 1))

    def test_the_tabs_of_a_private_window_are_not_read(self):
        try:
            from platforms import here
            from platforms.linux import atspi
        except (ImportError, ValueError):
            self.skipTest("PyGObject is not installed")
        open_ones = [SimpleNamespace(title=t) for t in ("Noticias — Mozilla Firefox", "Mi banco — Mozilla Firefox Private Browsing")]
        browser = SimpleNamespace(owns=lambda w: True)
        with (
            mock.patch.object(here, "desktop", SimpleNamespace(windows=lambda: open_ones, focus=None)),
            mock.patch.object(atspi, "tabs", lambda browser, w, focus: [w.title]),
        ):
            self.assertEqual(here.tabs([browser]), ["Noticias — Mozilla Firefox"])
