"""A shortcut: one key that writes nothing, or a combination such as Ctrl + Space. Always a tuple of codes, with the modifiers first."""

from platforms import here

SHIFT = "Mayús"  # with a letter it only writes a capital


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
        return "Falta una tecla más, por ejemplo Espacio"
    if len(rest) > 1:
        return f"Usa {list(here.modifiers.values())[0]}, {list(here.modifiers.values())[1]} o {list(here.modifiers.values())[2]} con una sola tecla más"
    return "" if helps or rest[0] in here.shortcut_keys else f"«{name(codes)}» escribe. Súmale {list(here.modifiers.values())[0]}"


def name(codes):
    """What a person calls it: «Ctrl + Espacio»."""
    names = {**here.other_keys, **here.shortcut_keys, **here.modifiers}
    return " + ".join(names.get(c, f"Tecla {c}") for c in codes)
