"""What the person told Sayhop about how they work, such as where their calendar is. A text file with one fact per line, that they can also write by hand."""

from .choices import FILE as CHOICES

NAME = "about.txt"
MOST = 2000  # letters


def _file():
    return CHOICES.with_name(NAME)


def read():
    try:
        return "; ".join(line.strip() for line in _file().read_text().splitlines() if line.strip())[:MOST]
    except OSError:
        return ""


def add(fact):
    fact = " ".join(fact.split())[:200]
    if fact and fact not in read():
        _file().parent.mkdir(parents=True, exist_ok=True)
        with _file().open("a") as f:
            f.write(fact + "\n")
