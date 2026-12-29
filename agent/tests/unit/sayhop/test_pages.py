"""Addresses, browsers and tabs."""

import threading
import unittest
from types import SimpleNamespace
from unittest import mock

from engine import privacy
from platforms import here
from platforms.base import Program, Tab, Window
from sayhop import site
from sayhop.judge import Judge
from sayhop.routes import Routes, Thought, Way
from sayhop.site import address


class NothingLeft(unittest.TestCase):
    """«busca en Google cómo hacer pan»: the address already carries the search, so opening it is all there is to do."""

    def way(self, way, whole):
        self.asked = mock.Mock(return_value=whole)
        return Thought("x", lambda phrase: way, lambda phrase: "https://a.com/?q=pan", self.asked).way(1)

    def test_opening_the_address_was_everything(self):
        self.assertEqual(self.way(Way("web", 0.9, 0.9, 0, 0.9), True), Way("web", 0.9))
        self.asked.assert_called_once_with("x", "https://a.com/?q=pan")

    def test_something_is_left(self):
        way = Way("web", 0.9, 0.9)
        self.assertEqual(self.way(way, False), way)

    def test_a_phrase_that_seemed_to_need_two_programs(self):
        self.assertEqual(self.way(Way("web", 0.9, 0, 0.6), True), Way("web", 0.9))

    def test_only_an_address_is_asked_about(self):
        way = Way("p1", 0.9, 0.9)
        self.assertEqual(self.way(way, True), way)
        self.asked.assert_not_called()


class Browsers(unittest.TestCase):
    """Which browser opens a page, and what happens when the page was already open."""

    def setUp(self):
        self.did = []
        visit = lambda name: lambda url: self.did.append((name, url)) or True
        self.programs = [Program(n, "", n.lower(), None, visit=visit(n)) for n in ("Firefox", "Chromium")]
        self.front = Window(1, "chat", "Chat", "", 1, (9, 9))
        r = self.routes = Routes.__new__(Routes)
        r.lock, r.reading, r.later, r.latest, r.recent = threading.Lock(), threading.Lock(), {}, None, lambda: ""
        r.arrange, r.actions, r.browsers = SimpleNamespace(handles=lambda route: False), {}, self.programs
        r.desktop = SimpleNamespace(focused=lambda: self.front)
        r.site = lambda phrase: "https://web.whatsapp.com"
        r.judge = SimpleNamespace(tab=lambda phrase, tabs: next((t for t in tabs if "WhatsApp" in t.title), None), whole=lambda *a: False)
        self.tabs, self.named = [], "ninguno"
        r.route = lambda phrase: Way("web", 0.9, about=dict(navegador=(self.named, 0.9)))
        open_url = lambda url, browser=None: self.did.append((browser and browser.name, url))
        for p in (
            mock.patch.object(here, "open_url", open_url),
            mock.patch.object(here, "tabs", lambda browsers: [t for t in self.tabs if t.browser in browsers]),
        ):
            p.start()
            self.addCleanup(p.stop)

    def tab(self, browser, title, url=""):
        return Tab(self.programs[browser], title, url, lambda: self.did.append(title) or True)

    def go(self):
        self.said = self.routes.go(self.routes.answer("abre whatsapp"), "abre whatsapp", None, None, None)
        return self.did

    def test_the_default_one(self):
        self.assertEqual(self.go(), [(None, "https://web.whatsapp.com")])

    def test_the_one_that_the_person_names(self):
        self.named = "n1"
        self.assertEqual(self.go(), [("Chromium", "https://web.whatsapp.com")])

    def test_the_one_in_front(self):
        self.front = Window(2, "chromium", "Chromium", "", 1, (9, 9))
        self.assertEqual(self.go(), [("Chromium", "https://web.whatsapp.com")])

    def test_a_page_that_is_open_is_brought_to_the_front(self):
        self.tabs = [self.tab(0, "Noticias", "https://noticias.pe/"), self.tab(0, "(3) WhatsApp", "https://web.whatsapp.com/")]
        self.assertEqual(self.go(), ["(3) WhatsApp"])
        self.assertEqual(self.said, "Switched to the tab of web.whatsapp.com")

    def test_the_address_may_be_wrong_when_the_ear_wrote_another_name(self):
        self.tabs = [self.tab(0, "WhatsApp")]
        for wrong in ("https://www.guasap.com", None):
            self.did.clear()
            self.routes.later, self.routes.site = {}, lambda phrase: wrong
            self.assertEqual(self.go(), ["WhatsApp"])

    def test_the_tabs_of_a_blocked_browser_are_told_to_nobody(self):
        self.tabs = [self.tab(0, "WhatsApp")]
        with mock.patch.object(privacy, "EXTRA", ("firefox",)):
            self.assertEqual(self.go(), [(None, "https://web.whatsapp.com")])

    def test_only_an_order_for_a_website_looks_at_the_tabs(self):
        self.routes.judge.tab = mock.Mock()
        self.tabs, self.routes.route = [self.tab(0, "WhatsApp")], lambda phrase: Way("aqui", 0.9)
        self.assertFalse(self.routes.think("dale play").tab())
        self.routes.judge.tab.assert_not_called()

    def test_the_tabs_are_read_once_for_each_order(self):
        read = mock.Mock(return_value=[self.tab(0, "WhatsApp")])
        with mock.patch.object(here, "tabs", read):
            for words in ("abre", "abre wasap", "abre wasap ya"):  # it thinks again with each new word
                self.routes.think(words).tab()
            self.assertEqual(read.call_count, 1)
            self.routes.reset()
            self.routes.think("abre wasap").tab()
            self.assertEqual(read.call_count, 2)

    def test_not_in_another_browser_than_the_named_one(self):
        self.tabs, self.named = [self.tab(0, "WhatsApp", "https://web.whatsapp.com/")], "n1"
        self.assertEqual(self.go(), [("Chromium", "https://web.whatsapp.com")])

    def test_the_person_wants_another_one(self):
        self.tabs = [self.tab(0, "WhatsApp", "https://web.whatsapp.com/")]
        self.routes.judge.tab = lambda *a: None
        self.assertEqual(self.go(), [(None, "https://web.whatsapp.com")])

    def test_a_tab_that_is_gone_is_opened_again(self):
        self.tabs = [self.tab(0, "WhatsApp", "https://web.whatsapp.com/")._replace(show=lambda: False)]
        self.assertEqual(self.go(), [(None, "https://web.whatsapp.com")])

    def test_a_model_sees_the_titles_and_not_the_addresses(self):
        judge, asked = Judge(None), []
        answer = dict(pestana=dict(choice="t1", probabilities=dict(t1=0.8, ninguna=0.2)))
        judge.ask = lambda questions, **state: asked.append((questions, state)) or answer
        tabs = [self.tab(0, "Noticias", "https://noticias.pe/?clave=1"), self.tab(0, "SigNoz | Services")]
        self.assertEqual(judge.tab("abre signos", tabs), tabs[1])
        self.assertIn("SigNoz | Services", str(asked))
        self.assertNotIn("noticias.pe", str(asked))
        answer["pestana"]["probabilities"]["t1"] = 0.4  # a wrong page is worse than a new one
        self.assertIsNone(judge.tab("abre signos", tabs))


class Written(unittest.TestCase):
    """The address that a model writes. It is opened as it comes, so nothing but a page may get through."""

    def test_an_address_with_its_search(self):
        self.assertEqual(
            site.clean("`https://www.google.com/search?q=cómo+hacer pan`"), "https://www.google.com/search?q=c%C3%B3mo+hacer%20pan"
        )
        self.assertEqual(site.clean("https://youtube.com"), "https://youtube.com")

    def test_anything_else_is_nothing(self):
        for bad in (
            "",
            "youtube",
            "javascript:alert(1)",
            "file:///etc/passwd",
            "https://localhost/x",
            "https://a.com\nhttps://b.com",
            'https://a.com/"x',
            "https://yo@a.com",
        ):
            self.assertIsNone(site.clean(bad), bad)

    def test_without_the_model_the_name_is_enough(self):
        r = Routes.__new__(Routes)
        r.judge = mock.Mock(site=lambda phrase: "youtube punto com")
        with mock.patch.object(site, "write", return_value=None):
            self.assertEqual(r.site("abre youtube punto com"), "https://youtube.com")
            r.judge.site = lambda phrase: ""
            self.assertFalse(r.site("abre"))


class Address(unittest.TestCase):
    def test_an_address(self):
        self.assertEqual(address("youtube punto com"), "https://youtube.com")
        self.assertEqual(address("https://es.wikipedia.org/wiki/Perú"), "https://es.wikipedia.org/wiki/perú")

    def test_a_name_is_a_search(self):
        self.assertEqual(address("receta de ceviche"), "https://www.google.com/search?q=receta%20de%20ceviche")

    def test_never_another_scheme(self):
        for bad in ("javascript:alert(1).com", "file:///etc/passwd", 'a.com/"onclick', "a.com/<b>"):
            self.assertTrue(address(bad).startswith("https://www.google.com/search?q="), bad)


if __name__ == "__main__":
    unittest.main()
