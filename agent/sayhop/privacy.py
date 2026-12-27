"""Programs that Sayhop never reads or touches."""
from platforms import here

from .settings import EXTRA_PRIVATE


def is_private(app): return any(p in (app or "").lower() for p in (*here.private_apps, *EXTRA_PRIVATE))
