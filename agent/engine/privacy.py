"""Programs that are never read or touched."""

import os

from platforms import here

EXTRA = tuple(os.environ.get("SAYHOP_BLOCKED", "").lower().replace(",", " ").split())


def is_private(app):
    return any(p in (app or "").lower() for p in (*here.private_apps, *EXTRA))
