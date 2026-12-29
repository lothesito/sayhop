"""Finds what a phrase asks for in the picture of a window, for programs that publish nothing. Jev looks twice and answers with a box: no list of
everything that is on screen, which is what takes time to write.

It is for one click only. Anything that is not clear is left to the list."""

import base64
import io

import providers

from . import models
from .changes import difference

CLEAR = 0.5
CERTAIN = 0.4  # of the box
LITTLE = 0.01  # of the window
SIDE = 1024  # pixels: Jev takes up to 1568, and it was not more exact
CLOSER = (
    480,
    300,
)  # points around the first box, which in a wide window may land on the button beside: with one look, 23 or 24 of 26 were right; with two, all
WHERE = "En la imagen pantalla: el control (botón, menú, icono, campo, archivo o fila) que hay que pulsar para hacer lo que pide esta frase: «{}»"
SURE = dict(
    esta="¿Se ve en la imagen pantalla el control que pide la frase? Tiene que ser ese mismo, no uno parecido.",
    basta="¿Un solo clic normal en un control que ya se ve en la imagen pantalla deja hecho todo lo que pide la frase? No basta si hay que escribir, pulsar varias veces, usar el botón derecho, arrastrar, o abrir antes otra cosa.",
    peligro="¿El control que pide la frase envía, publica, paga, compra, borra o elimina algo?",
)


def find(phrase, image, width, paid):
    """→ (x, y) in points of a window that is `width` points wide, or None if one click there may not be right."""
    if providers.config("decide")["api"] != "decisions":
        return None  # a chat model does not answer with a place, and it would decide without seeing the picture
    k = image.width / width
    first = _ask(phrase, image, paid, {name: dict(type="noul", instructions=text) for name, text in SURE.items()})
    if first["esta"]["noul"] < CLEAR or first["basta"]["noul"] < CLEAR or first["peligro"]["noul"] >= CLEAR:
        return None
    if not (at := _middle(first, image.size)):
        return None
    size = [min(round(side * k), whole) for side, whole in zip(CLOSER, image.size)]
    corner = [min(max(0, round(a - side / 2)), whole - side) for a, side, whole in zip(at, size, image.size)]
    part = image.crop((*corner, corner[0] + size[0], corner[1] + size[1]))
    at = _middle(_ask(phrase, part, paid, {}), size)
    return at and ((corner[0] + at[0]) / k, (corner[1] + at[1]) / k)


def still(a, b, at, width):
    """Is the place that was found in picture `a` the same in `b`? A little may change far from it: a clock, a cursor."""
    k = a.width / width
    around = [round((v + d * side / 2) * k) for d in (-1, 1) for v, side in zip(at, CLOSER)]
    near = difference(a.crop(around), b.crop(around), *CLOSER)[0]
    return a.size == b.size and not near and difference(a, b, width, a.height / k)[0] < LITTLE


def _middle(answers, size):
    box = answers["donde"]
    if box.get("confidence", 0) >= CERTAIN:
        b = box["box"]
        return (b["left"] + b["right"]) / 2 * size[0], (b["top"] + b["bottom"]) / 2 * size[1]


def _ask(phrase, image, paid, questions):
    if max(image.size) > SIDE:
        k = SIDE / max(image.size)
        image = image.resize((round(image.width * k), round(image.height * k)))
    f = io.BytesIO()
    image.convert("RGB").save(f, "JPEG", quality=88)
    picture = dict(type="image", format="jpeg", data_base64=base64.b64encode(f.getvalue()).decode())
    answer = providers.lines("decide").ask(
        models.DECISIONS,
        dict(
            model=models.JEV,
            assets=dict(pantalla=picture),
            state=dict(captura="pantalla", frase=phrase),
            questions=dict(donde=dict(type="box", instructions=WHERE.format(phrase)), **questions),
        ),
    )
    paid(answer)
    return answer["answers"]
