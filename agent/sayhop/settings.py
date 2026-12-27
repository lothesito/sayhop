"""What a person can change with environment variables, and the numbers that were tuned with tests."""
import os
from pathlib import Path

from platforms import here

AGENT = Path(__file__).resolve().parent.parent
HANDS = str(AGENT / "sayhop-hands")
PIECE = str(AGENT / "sayhop-ui")
FONTS = str(AGENT.parent / "brand" / "fonts")

KEY = int(os.environ.get("SAYHOP_KEY", here.talk_key))
SAID = float(os.environ.get("SAYHOP_SAID", ".8"))  # certainty needed to press a risky button without asking
MUTE = float(os.environ.get("SAYHOP_MUTE", "180"))  # seconds without orders before the microphone closes
TEST = bool(os.environ.get("SAYHOP_TEST"))
EXTRA_PRIVATE = tuple(os.environ.get("SAYHOP_BLOCKED", "").lower().replace(",", " ").split())

HOLD = .3  # seconds: a shorter press of the talk key is a tap
FORGET = 60  # seconds that «not that one» makes sense
SURE = .75  # certainty needed to leave the window for a route
ASK_FOR = 20  # seconds waiting for an answer

os.environ.setdefault("NUBE", "deepseek/deepseek-v4.1-flash-1214")  # the planner
os.environ.setdefault("ESFUERZO", "low")
