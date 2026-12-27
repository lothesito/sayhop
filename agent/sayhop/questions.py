"""The questions that the product asks Jev. The wording was measured (agent/intencion): change it only with a new measurement."""
import decision_meta as M


def _yes_no(ask, yes, no): return dict(type="noul", instructions=ask, criteria={"true": yes, "false": no})


# A button that sends, pays or deletes is pressed without asking when the person said exactly that.
SAID = _yes_no(
    "La persona maneja su computadora con la voz. El agente está por tocar este botón, que tiene un efecto que no se puede deshacer. ¿La frase pide justo ese efecto, sobre eso mismo y ahora?",
    "Sí: la persona dijo con sus palabras que quiere ese efecto (enviar, pagar, comprar, borrar, publicar, transferir…) sobre eso mismo, aunque lo diga con otras palabras, dé rodeos o lo confirme con «sí, dale» después de haberlo pedido o de que el agente se lo preguntara.",
    "No: pidió otra cosa, solo preparar o revisar, lo pidió para otro elemento, lo negó o lo dejó para después, solo lo comenta, o el efecto sería una consecuencia que no mencionó.")
REPLACE = _yes_no(
    "Una persona dicta texto en un documento que ya tiene contenido. ¿La frase pide borrar o reemplazar todo lo que ya está escrito?",
    "Sí: pide borrar todo, empezar de cero, cambiar todo el texto o dejar solo lo nuevo.",
    "No: solo pide escribir, anotar, poner o agregar algo.")
# «open it» needs a double click on a file and one click almost everywhere else
OPEN = _yes_no(
    "La persona maneja su computadora con la voz. El agente va a tocar este ítem de una lista o carpeta. ¿Hay que abrirlo?",
    "Sí: pide abrirlo, entrar, verlo, leerlo o reproducirlo, o hay que entrar en él para hacer lo que pide.",
    "No: solo quiere elegirlo, seleccionarlo, marcarlo, borrarlo, copiarlo, moverlo o cambiarle el nombre.")
MORE = _yes_no(
    "Una persona maneja su computadora con la voz. ¿Pide dos cosas: abrir o cambiar de programa, ventana o sitio, y además hacer algo dentro de él?",
    "Sí: después de abrirlo hay algo más que hacer dentro, por ejemplo buscar, escribir, calcular o abrir algo.",
    "No: solo pide abrir, mostrar o cambiar, o solo pide hacer algo.")
SITE = dict(type="extract_text", instructions="Nombre o dirección del sitio web que la persona quiere abrir. Nulo si no lo dijo.")

ROUTE = "Una persona maneja su computadora con la voz. ¿A dónde va lo que pide esta frase?"
WHICH = "La persona pide abrir un programa. ¿Cuál de estos es?"
WHICH_FINAL = WHICH + " Si varios sirven, el más común y sencillo."
NONE = "Ninguno de estos es el que pide."

HERE = "Hacer algo dentro de la ventana actual: tocar, abrir, escribir, elegir, marcar o buscar algo que hay en ella. También si la frase no es un pedido, pide NO hacer algo, está cortada o hay dudas."
BUILT_IN = dict(
    web="Abrir un sitio web nuevo por su nombre o dirección, por ejemplo «ve a youtube» o «abre la página de El Comercio».",
    bajar="Solo desplazar la pantalla hacia abajo para ver más.",
    subir="Solo desplazar la pantalla hacia arriba.",
    atras="Volver a la página anterior del navegador, y nada más.",
    enter="Pulsar la tecla Enter, y nada más.")
# What the computer does by itself. Each platform offers the ones it can do (Platform.actions).
SYSTEM = dict(
    cerrar="Cerrar el programa actual entero, o su ventana. No sirve para una ventanita, un aviso, un menú o una pestaña que está dentro de él.",
    cerrar_aviso="Cerrar la ventanita, el aviso o el cuadro de diálogo que está abierto ahora, sin aceptar nada.",
    espacio_abajo="Ir al espacio de trabajo siguiente, el de abajo.",
    espacio_arriba="Ir al espacio de trabajo anterior, el de arriba.",
    ventana_izquierda="Pasar a la ventana de la izquierda.",
    ventana_derecha="Pasar a la ventana de la derecha.",
    ver_todo="Mostrar todas las ventanas abiertas a la vez.",
    volumen_mas="Subir el volumen de la computadora.",
    volumen_menos="Bajar el volumen de la computadora.",
    silencio="Silenciar el sonido de la computadora, o quitarle el silencio.",
    brillo_mas="Subir el brillo de la pantalla.",
    brillo_menos="Bajar el brillo de la pantalla.",
    musica_pausa="Pausar o reanudar la música o el video que suena. No sirve si pide que siga sonando.",
    musica_siguiente="Pasar a la canción siguiente.",
    musica_anterior="Volver a la canción anterior.")
PROGRAM = "Abrir un programa instalado en la computadora, dicho por su nombre o por lo que hace: «abre la calculadora», «ponme el editor de fotos»."


def window(name): return f"Pasar a la ventana de «{name}», que ya está abierta."
def said_body(phrase, before, button, of="", screen=""):
    return dict(model=M.JEV, state=dict(frase=phrase, pidio_antes=before or "nada", boton=button, de=of, pantalla=screen), questions=dict(dicho=SAID))
