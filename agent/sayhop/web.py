"""Looks something up on the internet. With OpenRouter the search comes in the same request; another provider can do the same if its block in providers.json has "web": true."""
import json

import agente_arq as core
import nube

ASK = "Busca esto y responde solo con los datos que encuentres, con sus cifras y fechas, en cinco líneas como máximo. Di de qué sitio sale cada dato. Si no lo encuentras, dilo.\n\n"


def available(): c = nube.config("search"); return bool(c.get("openrouter") or c.get("web"))


def search(what, paid):
    """The facts, in a few lines, or None."""
    try:
        r = nube.pedir(nube.conexion("search"), "POST", "/api/v1/chat/completions", dict(model=core.MOD, temperature=0, max_tokens=1200, usage=dict(include=True), reasoning=dict(effort="low"), provider=dict(sort="latency"),
                       plugins=[dict(id="web", max_results=5)], messages=[dict(role="user", content=ASK + what)])); d = json.loads(r.read())
        if r.status != 200: print("search:", r.status, flush=True); return None
        paid(d); return (d["choices"][0]["message"].get("content") or "").strip() or None
    except (OSError, ValueError, KeyError) as x: print("search:", type(x).__name__, flush=True)
