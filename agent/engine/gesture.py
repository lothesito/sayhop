"""How the mouse has to begin: with a click, with the right button, or taking something to another place. Jev says it, while the element is chosen."""

import threading

import providers

from . import models

CLICK, RIGHT, DRAG, LATER = "normal", "derecho", "arrastrar", "despues"
SURE = 0.6
ASK = dict(
    type="choice",
    instructions="La persona maneja su computadora con la voz. ¿Con qué gesto del mouse hay que empezar a hacer lo que pide esta frase?",
    criteria={
        CLICK: "Con un clic normal, escribiendo, o de otra forma: abrir, entrar o meterse en una carpeta, elegir, marcar, pulsar, buscar, cerrar, reproducir, acomodar una ventana entera. También si no pide nada, o si pide no hacerlo.",
        RIGHT: "Con un clic derecho sobre algo. Lo dice así («clic derecho», «botón derecho», «clic secundario»), o pide el menú de opciones de esa cosa. No es esto si habla de un botón que está a la derecha y dice cuál es.",
        DRAG: "Arrastrando algo de un lugar a otro. Lo dice así, o pide mover, llevar, pasar, meter o soltar una cosa en otro lugar de la pantalla: un archivo a una carpeta, una tarjeta a otra columna. Nombra dos cosas: lo que se lleva y el lugar adonde va.",
        LATER: "Pide un clic derecho o arrastrar algo, pero antes hay que hacer otra cosa en la pantalla, como abrir o buscar.",
    },
)


class Gesture:
    """Asks in the background. Without a clear answer it is a click."""

    def __init__(self, order, ledger):
        self.kind = CLICK
        self._job = threading.Thread(target=self._ask, args=(order.phrase, order.before, ledger), daemon=True)
        self._job.start()

    def first(self):
        self._job.join(2)
        return self.kind

    def _ask(self, phrase, before, ledger):
        try:
            state = dict(frase=phrase, pidio_antes=before or "nada")
            answer = providers.lines("decide").ask(models.DECISIONS, dict(model=models.JEV, state=state, questions=dict(gesto=ASK)))
            ledger.paid(answer)
            said = answer["answers"]["gesto"]
            if said["probabilities"].get(said["choice"], 0) >= SURE:
                self.kind = said["choice"]
        except Exception as x:
            ledger.failed("gesture", x)
