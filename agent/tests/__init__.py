"""The tests, in folders by what they need. README.md says what each one checks and costs."""

import os

from platforms import here

# In English on every computer, whatever its system speaks. SAYHOP_LANGUAGE=es runs them in Spanish.
os.environ["SAYHOP_LANGUAGE"] = os.environ.get("SAYHOP_LANGUAGE") or "en"
type(here).language = lambda self: os.environ.get("SAYHOP_LANGUAGE", "en")
