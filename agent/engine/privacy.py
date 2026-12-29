"""Programs that are never read or touched, and windows whose title is told to nobody."""

import os

from platforms import here

EXTRA = tuple(os.environ.get("SAYHOP_BLOCKED", "").lower().replace(",", " ").split())


def is_private(app):
    return any(p in (app or "").lower() for p in (*here.private_apps, *EXTRA))


def is_hidden(title):
    """Is it a window for private browsing? Browsers say so in the title."""
    return any(p in (title or "").lower() for p in here.private_titles)
