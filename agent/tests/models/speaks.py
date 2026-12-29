"""In which language a model answered. By its most common words: it is only to tell English from Spanish."""

import re

COMMON = dict(
    en=set("the a an is are was you your do does where what which it its in on at to of and have has there i not need sign please".split()),
    es=set("el la los las un una es son está están tu tus dónde qué cuál en de del y tienes hay no que se por para hace falta con".split()),
)


def speaks(text):
    """The language of a sentence, or None when it is too short to know."""
    words = re.findall(r"\w+", text.lower())
    seen = {language: sum(w in common for w in words) for language, common in COMMON.items()}
    best = max(seen, key=seen.get)
    return best if seen[best] > min(seen.values()) else None
