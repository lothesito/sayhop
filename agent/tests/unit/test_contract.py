"""Every desktop does the same, or says why it does not. No screen, no models.   python3 -m unittest tests.unit.test_contract

A new action goes into sayhop/questions.py. From then on this fails for each desktop that neither does it nor has it in `lacks`: that is how a feature
made on one system reaches the others. The same file fails when the rest of the program starts to know which system it runs on."""

import ast
import inspect
import re
import sys
import unittest
from pathlib import Path

from platforms import here
from platforms.base import Desktop, Platform
from sayhop import questions as Q

HERE = Path(__file__).resolve().parents[2]
OF_THE_SESSION = {"cerrar", "mandar", "cerrar_aviso"}  # done with `close`, `send_to_space` and the Esc key
if sys.platform == "darwin":
    from platforms.mac.windows import MacDesktop

    DESKTOPS = [MacDesktop]
else:
    from platforms.linux.hyprland import Hyprland
    from platforms.linux.niri import Niri
    from platforms.linux.sway import Sway

    DESKTOPS = [Niri, Sway, Hyprland]
SECRETS = re.compile(
    r"sys\.platform|platform\.system\(|here\.name|\b(niri|swaymsg|hyprctl|osascript|AppKit|Quartz|xdg-open|busctl|grim|wpctl)\b"
)

OURS = {"sayhop", "engine", "platforms", "providers", "dialects", "language", "tests"}
KNOWS = {
    "sayhop": {"sayhop", "engine", "platforms", "providers", "language"},
    "engine": {"engine", "platforms", "providers", "language"},
    "platforms": {"platforms", "language"},
    "language": set(),
    "providers.py": {"dialects"},
    "dialects.py": set(),
}


def imports(file):
    """The first name of everything that a file imports, except from its own folder."""
    found = set()
    for node in ast.walk(ast.parse(file.read_text())):
        if isinstance(node, ast.Import):
            found |= {name.name.split(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            found.add(node.module.split(".")[0])
    return found


class Contract(unittest.TestCase):
    def each(self):
        for kind in DESKTOPS:
            with self.subTest(kind.__name__):
                yield kind, kind.__new__(kind)

    def complete(self, wanted, offered, lacks):
        self.assertEqual(
            (sorted(wanted - offered - set(lacks)), sorted(offered & set(lacks))),
            ([], []),
            "(missing and not said, said to be missing but done)",
        )

    def test_what_is_done_to_a_window(self):
        for _, d in self.each():
            self.complete(set(Q.WINDOW) - OF_THE_SESSION, set(d.window_actions()), {k: v for k, v in d.lacks.items() if k in Q.WINDOW})

    def test_what_the_computer_does(self):
        for kind, d in self.each():
            offered = set(self.system()) | set(d.workspace_actions() if hasattr(d, "workspace_actions") else ())
            self.complete(set(Q.SYSTEM) - OF_THE_SESSION, offered, {k: v for k, v in d.lacks.items() if k in Q.SYSTEM})

    def test_workspaces(self):
        for kind, d in self.each():
            for name in ("spaces", "go_to_space", "send_to_space"):
                self.assertNotEqual("spaces" in d.lacks, getattr(kind, name) is not getattr(Desktop, name), name)

    def test_nothing_is_offered_without_a_question(self):
        for _, d in self.each():
            self.assertEqual(set(d.window_actions()) - set(Q.WINDOW), set())

    def test_reasons_are_written(self):
        for _, d in self.each():
            self.assertTrue(all(isinstance(why, str) and len(why) > 10 for why in d.lacks.values()))

    def test_keys(self):
        every = {**here.other_keys, **here.shortcut_keys, **here.modifiers}
        self.assertTrue(here.modifiers and set(here.talk_key) | set(here.stop_key) <= set(every))
        self.assertNotEqual(here.talk_key, here.stop_key)
        self.assertEqual(sum(len(k) == 1 and k.isalnum() for k in here.other_keys.values()), 36, "the letters and the numbers")
        self.assertFalse((set(here.modifiers) | set(here.other_keys)) & set(here.shortcut_keys))
        self.assertEqual(len(set(every.values())), len(every), "two keys with one name")

    def test_only_the_platforms_know_the_system(self):
        found = [
            f"{p.relative_to(HERE)}:{n}"
            for p in [*HERE.glob("*.py"), *(HERE / "sayhop").glob("*.py"), *(HERE / "engine").glob("*.py")]
            for n, line in enumerate(p.read_text().splitlines(), 1)
            if SECRETS.search(line.split("#")[0])
        ]
        self.assertEqual(found, [])

    def test_each_part_only_knows_what_is_under_it(self):
        for part, may in KNOWS.items():
            files = [HERE / part] if part.endswith(".py") else sorted((HERE / part).rglob("*.py"))
            self.assertTrue(files, part)
            for file in files:
                self.assertLessEqual(imports(file) & OURS, may, file.relative_to(HERE))

    def test_the_signatures_are_the_same(self):
        for kind, base in [(type(here), Platform), *((d, Desktop) for d in DESKTOPS)]:
            for name, f in inspect.getmembers(base, inspect.isfunction):
                if not name.startswith("_"):
                    self.assertEqual(
                        list(inspect.signature(getattr(kind, name)).parameters),
                        list(inspect.signature(f).parameters),
                        f"{kind.__name__}.{name}",
                    )

    @staticmethod
    def system():
        """All the actions, also those of a tool that this computer has not installed."""
        from unittest import mock

        with mock.patch("shutil.which", lambda tool: tool):
            if sys.platform == "darwin":
                from platforms.mac import system
            else:
                from platforms.linux import system
            return system.actions()


if __name__ == "__main__":
    unittest.main()
