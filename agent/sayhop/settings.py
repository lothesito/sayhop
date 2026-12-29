"""Where things are, what only a variable of the environment changes, and the numbers that were tuned with tests. What a person chooses is in choices.py."""

import os
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent
HANDS = str(AGENT / "sayhop-hands")
PIECE = str(AGENT / "sayhop-ui")
FONTS = str(AGENT.parent / "brand" / "fonts")

SAID = 0.8  # certainty needed to keep what the person told
ALLOWED = float(os.environ.get("SAYHOP_SAID", ".5"))  # certainty needed to press a risky button without asking
TEST = bool(os.environ.get("SAYHOP_TEST"))

HOLD = 0.3  # seconds: a shorter press of the talk key is a tap
SURE = 0.75  # certainty needed to leave the window for a route
MANY = 0.5  # certainty needed to split an order in steps
STEPS = 8  # of an order that crosses programs
SETTLE = 0.4  # seconds before looking at what a step left
ASK_FOR = 20  # seconds waiting for an answer
PATIENCE = 0.6  # seconds that a clear order for another place waits for a window that is slow to read
