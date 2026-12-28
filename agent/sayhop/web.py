"""Looks something up on the internet. With OpenRouter the search comes in the same request; another provider can do the same if its block in providers.json has "web": true."""

import providers
from engine import models

ASK = "Busca esto y responde solo con los datos que encuentres, con sus cifras y fechas, en cinco líneas como máximo. Di de qué sitio sale cada dato. Si no lo encuentras, dilo.\n\n"
SEARCH = dict(plugins=[dict(id="web", max_results=5)], max_tokens=1200)


def available():
    c = providers.config("search")
    return bool(c.get("openrouter") or c.get("web"))


def search(what, paid):
    """The facts, in a few lines, or None."""
    try:
        answer = providers.lines("search").ask(
            models.CHAT, {**models.writing(models.PLANNER, [dict(role="user", content=ASK + what)], stream=False), **SEARCH}
        )
        paid(answer)
        return models.text_of(answer).strip() or None
    except (providers.Refused, *providers.BROKEN, ValueError, KeyError) as x:
        print("search:", type(x).__name__, str(x)[:80], flush=True)
