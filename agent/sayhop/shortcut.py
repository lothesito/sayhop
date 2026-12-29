"""A shortcut: one key that writes nothing, or a combination such as Ctrl + Space. Always a tuple of codes, with the modifiers first."""

from language import say
from platforms import here

SHIFT = "Shift"  # with a letter it only writes a capital


def clean(value):
    """The codes in order, from a list, from «29+57» or from one number. None when it is not a shortcut."""
    try:
        codes = [int(c) for c in (value.split("+") if isinstance(value, str) else [value] if isinstance(value, int) else value)]
    except (TypeError, ValueError):
        return None
    return (
        tuple(
            sorted(
                dict.fromkeys(codes), key=lambda c: (c not in here.modifiers, list(here.modifiers).index(c) if c in here.modifiers else 0)
            )
        )
        or None
    )


def problem(codes):
    """Why these keys cannot be a shortcut, or an empty text."""
    held = [c for c in codes if c in here.modifiers]
    rest = [c for c in codes if c not in here.modifiers]
    helps = [here.modifiers[c] for c in held if here.modifiers[c] != SHIFT]
    if not rest:
        return say("It needs one more key, for example Space")
    useful = [name([c]) for c in here.modifiers if here.modifiers[c] != SHIFT]
    if len(rest) > 1:
        return say("Use {}, {} or {} with only one more key", *useful)
    return "" if helps or rest[0] in here.shortcut_keys else say("«{}» writes. Add {} to it", name(codes), useful[0])


def name(codes):
    """What a person calls it: «Ctrl + Space»."""
    names = {**here.other_keys, **here.shortcut_keys, **here.modifiers}
    return " + ".join(say(names[c]) if c in names else say("Key {}", c) for c in codes)
