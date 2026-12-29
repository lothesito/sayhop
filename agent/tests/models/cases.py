"""The questions with a known answer (cases/), the same ones in each language, and what comes out of asking one."""

import json
from pathlib import Path
from typing import NamedTuple

FOLDER = Path(__file__).parent / "cases"
LANGUAGES = sorted(f.name for f in FOLDER.iterdir())


class Result(NamedTuple):
    right: bool | None  # None when no model answered: it says nothing about the product
    got: str
    seconds: float = 0


def load(language, name):
    return json.loads((FOLDER / language / f"{name}.json").read_text())
