"""Turns the end of an order into a few words for the person: (state of the piece, text, seconds)."""

IGNORED = "stop", "Eso no parecía un pedido", 2


def report(r):
    end = r["fin"]; done = sum(p["estado"] == "ok" for p in r["pasos"])
    if end.startswith("listo"): return ("ok", f"Listo · {done} paso{'s' if done != 1 else ''}") if done else ("ok", "Ya estaba así")
    if end == "ignorado": return IGNORED
    if end == "sin permiso": return "stop", "No lo toqué"
    if end == "parado": return "stop", "Me detuve"
    if end.startswith("espera"): return "stop", "Me faltó el final de la frase. Dímela de nuevo", 5
    what = end.split(": ", 1)[-1][:140]
    if end.startswith("no está"): return "stop", f"No veo aquí: {what}", 6
    if end.startswith("pregunta"): return "stop", what, 6
    return "stop", "No pude: " + end[:120], 6
