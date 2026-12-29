"""The languages of Sayhop. English is the source: `say("Closed {}", name)` gives that text in the language of the person.

Each language is one file here, with its texts (`TEXTS`) and with what some words mean in it (`WORDS`). The words of every language count at the same time:
somebody who talks in Spanish may have a program in English in front. The words of the screens are in ../ui/words.blood."""

from . import en, es

LANGUAGES = dict(en=en, es=es)
QUESTIONS = "es"  # the language that the models are asked in: it was measured with phrases in both (../tests/models)
_now = "en"


def use(told):
    """`told` is a language as the system says it: «es_MX.UTF-8», «pt-BR». Nothing, or «C», is English."""
    global _now
    found = (told or "").replace("-", "_").split(".")[0].split("_")[0].lower()
    _now = found if len(found) in (2, 3) else "en"  # «C» and «POSIX» are not languages


def code():
    """Two letters. It may be a language without texts here: the ear understands it, and the screens are in English."""
    return _now


def say(text, *names):
    """`text`, written in English in the code, in the language of the person. `names` fill its {}."""
    known = LANGUAGES.get(_now, en).TEXTS.get(text, text)
    return known.format(*names) if names else known


def for_models():
    """What goes at the end of a question whose answer the person reads. The questions are in Spanish, so in Spanish there is nothing to say."""
    return (
        ""
        if _now == QUESTIONS
        else f"\nIDIOMA DE LA PERSONA: {_now}. Lo que ella va a leer lo escribes en ese idioma, aunque la pantalla esté en otro."
    )


def words(kind):
    """One regular expression with the words of that kind in every language. See words.py for the kinds."""
    return "|".join(getattr(one.WORDS, kind) for one in LANGUAGES.values())
