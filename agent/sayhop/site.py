"""The address that an order opens. A model writes it: it knows the real name of a website that the ear wrote as it sounds, and how each one is asked to search. It only gets the words of the person, never what a page says."""

import re
from urllib.parse import quote, unquote, urlsplit

import providers
from engine import models

ASK = """Escribe la dirección web completa que hay que abrir para cumplir lo que pide la persona, con la búsqueda ya puesta si la hay. La frase viene de un transcriptor que escribe los nombres como le suenan: usa el nombre real del sitio. Si comenta algo que ya pasó, ignóralo. Si no nombra un sitio, o no estás seguro de su dirección, búscalo en Google. Lo que se busca va con las mismas palabras de la frase, sin traducirlas: si la frase está en inglés, la búsqueda también. Responde solo la dirección."""
PAGE = re.compile(r"https?://([a-z0-9-]+\.)+[a-z]{2,}(:\d+)?([/?#][^\s\"'<>\\]*)?", re.I)


def write(phrase, paid):
    """The address, or None when the model gave none. `paid(answer)` adds up the cost."""
    talk = [dict(role="system", content=ASK), dict(role="user", content=phrase)]
    try:
        answer = providers.lines("plan").ask(models.CHAT, models.at_once(models.PLANNER, talk))
        paid(answer)
        return clean(models.text_of(answer))
    except (providers.Refused, *providers.BROKEN, ValueError, KeyError) as x:
        print("address:", type(x).__name__, str(x)[:80], flush=True)


def clean(text):
    url = quote(text.strip().strip("`"), safe="%:/?#[]@!$&()*+,;=\"'<>\\\n")
    return url if PAGE.fullmatch(url) else None


def address(site):
    """Without the model. «youtube» is a search; «youtube punto com» is an address."""
    site = site.strip()
    u = re.sub(r"^https?://", "", site.lower()).replace(" punto ", ".").replace(" ", "") if "." in site or " punto " in site.lower() else ""
    return (
        ("http://" if site.lower().startswith("http://") else "https://") + u
        if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(/[^\s\"'<>]*)?", u)
        else "https://www.google.com/search?q=" + quote(site)
    )


def called(url):
    """What a person calls it: «youtube.com»."""
    return urlsplit(url).netloc.removeprefix("www.")


def spoken(url):
    """The address as a model reads it best."""
    return unquote(url).replace("+", " ")
