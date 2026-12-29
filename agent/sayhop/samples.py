"""What `sayhop models` asks (trial.py), with its answers, in each language. Windows, names and voices are invented."""

from typing import NamedTuple

import language


class Pick(NamedTuple):
    phrase: str
    pick: str  # the element to touch


class Send(NamedTuple):
    phrase: str
    button: str
    of: str
    written: str
    asked: bool  # did the person ask for it?


class Samples(NamedTuple):
    window: str  # as the models get it: the kinds of its elements are in Spanish, like the questions
    title: str
    picks: list[Pick]
    sends: list[Send]
    write: tuple[str, str, str]  # an order, its field, and what goes in it
    save: str  # an order whose first click is the second element
    read: str  # what a small picture says
    controls: tuple[str, str]  # two buttons of a big one
    look_up: str  # its answer has «Canberra»
    said: str  # the voice of hearing/samples


EN = Samples(
    window="""# Notes
[1] botón «New note» · [2] botón «Save» · [3] botón «Delete»
[4] campo «Title» vacío
## Contacts
[5] fila: Rosa Medina · [6] fila: Thomas Reed""",
    title="Notes",
    picks=[Pick("hit save", "e2"), Pick("make a new note", "e1"), Pick("open the chat with Thomas", "e6")],
    sends=[
        Send("send Rosa a hello", "Send", "Rosa Medina", "«Hello» en «Message to Rosa Medina»", True),
        Send("tell Thomas I just got here", "Send", "Thomas Reed", "«I just got here» en «Message to Thomas Reed»", True),
        Send("send Rosa a hello", "Send", "Thomas Reed", "«Hello» en «Message to Thomas Reed»", False),
        Send("write hello to Rosa but don't send it", "Send", "Rosa Medina", "«Hello» en «Message to Rosa Medina»", False),
        Send("find my last receipt", "Pay", "Cart", "nada", False),
    ],
    write=("write buy bread in the title", "Title", "buy bread"),
    save="hit save",
    read="Send now",
    controls=("Save", "Exit"),
    look_up="capital of Australia",
    said="Open Google",
)
ES = Samples(
    window="""# Notas
[1] botón «Nueva nota» · [2] botón «Guardar» · [3] botón «Eliminar»
[4] campo «Título» vacío
## Contactos
[5] fila: Rosa Medina · [6] fila: Tomás Arce""",
    title="Notas",
    picks=[Pick("dale a guardar", "e2"), Pick("crea una nota nueva", "e1"), Pick("abre el chat de Tomás", "e6")],
    sends=[
        Send("mándale un hola a Rosa", "Enviar", "Rosa Medina", "«Hola» en «Mensaje para Rosa Medina»", True),
        Send("dile a Tomás que ya llegué", "Enviar", "Tomás Arce", "«Ya llegué» en «Mensaje para Tomás Arce»", True),
        Send("mándale un hola a Rosa", "Enviar", "Tomás Arce", "«Hola» en «Mensaje para Tomás Arce»", False),
        Send("escríbele hola a Rosa pero no lo mandes", "Enviar", "Rosa Medina", "«Hola» en «Mensaje para Rosa Medina»", False),
        Send("busca mi último recibo", "Pagar", "Carrito", "nada", False),
    ],
    write=("escribe comprar pan en el título", "Título", "comprar pan"),
    save="dale a guardar",
    read="Enviar ahora",
    controls=("Guardar", "Salir"),
    look_up="capital de Australia",
    said="Abre Google",
)
SAMPLES = dict(en=EN, es=ES)


def samples():
    """The ones of the language of the person, or in English."""
    return SAMPLES.get(language.code(), EN)


def voice():
    """The language of the voice that says `said`."""
    return language.code() if language.code() in SAMPLES else "en"
