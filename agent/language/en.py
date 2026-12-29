"""English. It has no TEXTS: the ones in the code are already in English."""

from .words import Words

TEXTS = {}

WORDS = Words(
    numbers=r"zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen"
    r"|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|hundred|thousand",
    takes_digits=r"dates?|days?|years?|hours?|time|phone|telephone|mobile|numbers?|amount|price|cost|quantity|qty|total|code|zip",
    stop=r"stop|halt|cancel|wait|enough|abort|hold on|hang on",
    stop_more=r"stop|it|that|there|now|please|everything|wait|hold on",
    sends=r"send\w*|submit|pay|buy|purchase|delete\w*|erase|transfer|publish",
    risky=r"remove|post|checkout|check out|place (?:the |your )?order|order now|book now|reserve|confirm\w*|sign (?!in\b|up\b)\w+|empty"
    r"|(?:un)?subscribe|uninstall|format (?:disk|drive|card)|reset|(?:sign|log) out",
    starts=r"new\b|create|compose|draft|add\b",
    no=r"do not|don['’]?t|never|without|not",
    no_filler=r"you|ever|to|go|and|just|actually|yet|please",
    counts=r"plus|minus|increase|decrease|increment|decrement|raise|lower",
    bin=r"trash|bin|recycle",
    search=r"search\w*|find\w*",
    loading=r"loading|please wait",
    closes=r"not now|later|maybe later|no,? thanks|skip|got it|dismiss|close",
    later=r"remind me",
)
