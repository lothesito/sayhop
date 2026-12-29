"""The questions that the product asks Jev. The wording was measured (agent/tests/models): change it only with a new measurement."""

TITLE = 80  # letters of the title of a page or window that a model sees


def _yes_no(ask, yes, no):
    return dict(type="noul", instructions=ask, criteria={"true": yes, "false": no})


# A button that sends, pays or deletes is pressed without asking when the person said exactly that. 84 made-up orders, 10 times in each language:
# all 1680 right, and 10 of 2466 wrong in other runs. Without «de» and without the verbs, 94 of 100: it deleted Rosa's chat when the person said
# «delete Thomas's chat». Without the last sentence, «write to Thomas that the meeting is at five, I'll send it» was sent 8 of 10 times
SAID = _yes_no(
    "La persona maneja su computadora con la voz. El agente está por tocar este botón, que tiene un efecto que no se puede deshacer. En «escrito» está lo que el agente escribió y dónde. En «de» está a quién o a qué le pasaría. ¿La frase pide justo ese efecto, sobre eso mismo y ahora?",
    "Sí: la persona dijo con sus palabras que quiere ese efecto (enviar, pagar, comprar, borrar, publicar, transferir…) sobre eso mismo, aunque lo diga con otras palabras, dé rodeos o lo confirme con «sí, dale» después de haberlo pedido o de que el agente se lo preguntara. Si dijo que le da igual a quién o cuál («a cualquiera», «al primero», «al que sea»), vale el que eligió el agente. «Escríbele», «dile» o «avísale» piden enviarlo.",
    "No: pidió otra cosa, solo preparar o revisar, lo pidió para otro elemento o para otra persona, lo escrito dice otra cosa, lo negó, lo dejó para después, quiere revisarlo, terminarlo o enviarlo ella misma, solo lo comenta, o el efecto sería una consecuencia que no mencionó. «Déjalo escrito», «ve escribiéndole» o «prepárale un mensaje» piden escribir, no enviar. Tampoco lo pide quien solo empieza un correo («escribe un correo para Ana con el asunto viaje») o solo dicta una parte, como el asunto, el cuerpo o la firma, sin decir que lo mande. «Yo lo mando», «yo le doy enviar» o «déjamelo a mí» es que lo hará ella: tampoco.",
)
REPLACE = _yes_no(
    "Una persona dicta texto en un documento que ya tiene contenido. ¿La frase pide borrar o reemplazar todo lo que ya está escrito?",
    "Sí: pide borrar todo, empezar de cero, cambiar todo el texto o dejar solo lo nuevo.",
    "No: solo pide escribir, anotar, poner o agregar algo.",
)
# «open it» needs a double click on a file and one click almost everywhere else
OPEN = _yes_no(
    "La persona maneja su computadora con la voz. El agente va a tocar este ítem de una lista o carpeta. ¿Hay que abrirlo?",
    "Sí: pide abrirlo, entrar, verlo, leerlo o reproducirlo, o hay que entrar en él para hacer lo que pide.",
    "No: solo quiere elegirlo, seleccionarlo, marcarlo, borrarlo, copiarlo, moverlo o cambiarle el nombre.",
)
MORE = _yes_no(
    "Una persona maneja su computadora con la voz. Si la computadora solo abre o muestra el programa, la ventana o el sitio que hace falta, ¿queda algo por hacer?",
    "Sí: hay algo que hacer dentro, por ejemplo buscar, escribir, calcular, abrir algo o mandarle un mensaje a alguien, aunque la frase no nombre el programa.",
    "No: solo pide abrir, mostrar o cambiar de programa, ventana o sitio, o algo de la computadora, como el volumen, la música o una ventana.",
)
MANY = _yes_no(
    "Una persona maneja su computadora con la voz. ¿Hay que trabajar en dos programas distintos, uno después del otro, para cumplir lo que pide?",
    "Sí: nombra o necesita dos programas y hay algo que hacer en cada uno, por ejemplo leer un dato en uno y escribirlo en otro. También si pide algo para dos ventanas a la vez, o abrir un programa y después acomodar su ventana.",
    "No: basta con un programa, aunque haya que abrirlo antes, tenga varios pasos o tenga que exportar, mover, compartir o enviar algo desde él. Tampoco si solo pide pasar a una ventana, moverla o cerrarla, sin nada más, o algo de la computadora como el volumen, o si no es un pedido.",
)
KNOW = _yes_no(
    "Una persona maneja su computadora con la voz. ¿Le pide a la computadora que le diga algo: que responda, cuente, busque o explique?",
    "Sí: lo único que quiere es saber algo que la computadora puede mirar, buscar o explicar: qué hay en su calendario o en un correo, si tiene pendientes, qué dice la pantalla, cuánto cuesta algo, dónde o cómo se hace algo. También «revisa mi calendario» o «mira si me escribieron»: espera que le cuenten qué hay.",
    "No: pide hacer algo, como abrir, mostrar, escribir, exportar, filtrar, cerrar, mover o poner música, aunque lo diga como pregunta («¿puedes abrir el calendario?», «¿esto se puede pasar a PDF?») o además quiera ver algo. Tampoco si habla con otra persona, piensa en voz alta o no pide nada.",
)
TOLD = _yes_no(
    "Un agente quiere guardar este dato sobre la persona para otra vez. ¿La persona lo dijo con sus palabras?",
    "Sí: lo dijo en esta frase o al responder la pregunta del agente, aunque el dato esté redactado de otra forma o complete la dirección de un sitio conocido.",
    "No: la persona no lo dijo, o el dato agrega algo que ella no mencionó.",
)
WHOLE = _yes_no(
    "Una persona maneja su computadora con la voz. La computadora ya abrió en el navegador la dirección que está en «hecho», y la persona ve esa página. ¿Con eso quedó hecho todo lo que pide la frase?",
    "Sí: pedía ir a ese sitio, buscar eso o ver esos resultados, y nada más.",
    "No: falta algo, como elegir, abrir o reproducir un resultado, escribir, comprar, hacer algo en un programa, o que la computadora le diga con palabras lo que encontró.",
)
FOLLOWS = _yes_no(
    "Una persona maneja su computadora con la voz. En «antes» está lo último que pidió y lo que hizo la computadora. ¿La frase nueva depende de eso para saber qué hay que hacer?",
    "Sí: corrige, rechaza, cambia o continúa lo anterior, o señala algo que solo se sabe por lo anterior: «no, en el otro», «ábrelo desde ahí», «no quería eso», «y ahora mándalo».",
    "No: es un pedido nuevo que se entiende solo, aunque sea en el mismo programa, o no es un pedido.",
)
# With the microphone open. 194 of 196 made-up phrases were right, and no talk left an order half done
MEANWHILE = dict(
    type="choice",
    instructions="El micrófono de una computadora que se maneja con la voz está abierto, y oye también lo que la persona conversa con otros. En «haciendo» está lo que la computadora hace ahora mismo. Mientras tanto se oye esta frase, escrita por un transcriptor que se equivoca con los nombres. ¿Qué es?",
    criteria=dict(
        cambia="Otro pedido para la computadora, o una corrección de lo que está haciendo: algo que se hace en ella, como abrir, buscar, escribir, mostrar, tocar música o responder una pregunta.",
        sigue="Un agregado a lo que está haciendo: «y…», «también», «después», «cuando termines».",
        nada="Nada para ella: una conversación, un comentario sobre lo que hace, algo que solo puede hacer una persona, una palabra suelta, o lo mismo que ya está haciendo, repetido o para apurarla.",
    ),
)
TAB = "La persona pide abrir un sitio web, y ya tiene abiertas estas pestañas en su navegador. ¿Con cuál queda hecho todo lo que pide, solo con pasar a ella? La frase viene de un transcriptor que escribe los nombres como le suenan: compara cómo suenan."
NEW_TAB = "Con ninguna: pide buscar algo que no se ve en estas pestañas, aunque el sitio ya esté abierto, o pide otro sitio, la portada de un buscador, una pestaña nueva, u otra página, video, producto o cuenta."
SITE = dict(type="extract_text", instructions="Nombre o dirección del sitio web que la persona quiere abrir. Nulo si no lo dijo.")

HEARD = " La frase viene de un transcriptor que se equivoca y escribe los nombres como le suenan."
ROUTE = f"Una persona maneja su computadora con la voz.{HEARD} Si comenta algo que ya pasó y después pide otra cosa, vale lo que pide. ¿A dónde va lo que pide esta frase?"
WHICH = f"La persona necesita un programa de su computadora.{HEARD} ¿Cuál de estos? Si lo nombra, el que suena igual o parecido en voz alta. Si no lo nombra, el que sirve para lo que pide: para una carpeta, el de archivos."
WHICH_FINAL = WHICH + " Si varios sirven, el más común y sencillo."
SERVES = f"La persona necesita un programa de su computadora.{HEARD} Ya tiene abiertas estas ventanas. ¿Con cuál se puede hacer lo que pide? Vale una que ya está abierta aunque otro programa instalado también sirva."
NOT_OPEN = "Ninguna: la frase nombra otro programa o un sitio web, o con estas ventanas no se puede hacer."
NONE = "Ninguno: nombra otro que no está en esta lista, o lo que pide es un sitio web."

HERE = "Hacer algo dentro de la ventana actual: tocar, abrir, escribir, elegir, marcar o buscar algo que hay en ella."
MESSAGE = "Decirle, escribirle o mandarle algo a una persona, sin abrir ni nombrar otro programa, y la ventana actual es de un chat o de correo. No sirve si pide un correo y la ventana actual es de un chat."
NOTHING = "Nada: la frase no es un pedido para la computadora, o pide NO hacer algo."
BUILT_IN = dict(
    web="Abrir un sitio web, o buscar algo en internet y ver los resultados, aunque diga con qué navegador: «ve a youtube», «abre la página de El Comercio», «busca en Google cómo hacer pan». No sirve para buscar algo de la persona: una carpeta, un archivo, un correo, un chat, o algo que está en la ventana actual.",
    bajar="Solo desplazar la pantalla hacia abajo para ver más.",
    subir="Solo desplazar la pantalla hacia arriba.",
    atras="Volver a la página anterior del navegador, y nada más.",
    enter="Pulsar la tecla Enter, y nada más.",
)
# What the computer does by itself. Each platform offers the ones it can do (Platform.actions).
SYSTEM = dict(
    cerrar_aviso="Cerrar la ventanita, el aviso o el cuadro de diálogo que está abierto ahora, sin aceptar nada.",
    espacio_abajo="Ir al espacio de trabajo siguiente, el de abajo.",
    espacio_arriba="Ir al espacio de trabajo anterior, el de arriba.",
    ventana_izquierda="Pasar a la ventana de la izquierda.",
    ventana_derecha="Pasar a la ventana de la derecha.",
    ver_todo="Mostrar todas las ventanas abiertas a la vez.",
    captura="Hacer una captura de toda la pantalla.",
    bloquear="Bloquear la computadora para que pida la contraseña.",
    volumen_mas="Subir el volumen de la computadora.",
    volumen_menos="Bajar el volumen de la computadora.",
    silencio="Silenciar el sonido de la computadora, o quitarle el silencio.",
    brillo_mas="Subir el brillo de la pantalla.",
    brillo_menos="Bajar el brillo de la pantalla.",
    musica_pausa="Pausar o reanudar la música o el video que suena. No sirve si pide que siga sonando.",
    musica_siguiente="Pasar a la canción siguiente.",
    musica_anterior="Volver a la canción anterior.",
)
# What is done to a whole window, this one or another. Each desktop offers the ones it can do (Desktop.window_actions).
WINDOW = dict(
    cerrar="Cerrar un programa entero, o su ventana. No sirve para una ventanita, un aviso, un menú o una pestaña que está dentro de él.",
    maximizar="Agrandar una ventana hasta que ocupe todo el ancho, o devolverla a como estaba.",
    pantalla_completa="Poner una ventana en pantalla completa, o sacarla de ahí.",
    mitad="Hacer que una ventana ocupe la mitad de la pantalla.",
    mas_ancha="Hacer una ventana un poco más ancha.",
    mas_angosta="Achicar una ventana, hacerla un poco más angosta.",
    mover_izquierda="Mover una ventana de lugar: pasarla al lado izquierdo.",
    mover_derecha="Mover una ventana de lugar: pasarla al lado derecho.",
    flotar="Hacer que una ventana flote encima de las otras, o devolverla a su lugar.",
    mandar="Mandar una ventana entera a otro espacio de trabajo del escritorio.",
)
GO_TO_SPACE = "Ir a un espacio de trabajo que la persona dice por su número o por lo que tiene."
TARGET = "La persona pide algo sobre una ventana entera de su computadora. ¿Sobre cuál?"
BROWSER = "La persona pide abrir un sitio web. ¿Dice con qué navegador? El transcriptor escribe los nombres como le suenan."
ANY_BROWSER = "No dice con cuál."
THIS = "La ventana actual, o no dijo cuál."
SPACE = "La persona nombra un espacio de trabajo de su computadora. ¿Cuál es?"
SPACES = dict(siguiente="El siguiente, el de abajo, o uno nuevo.", anterior="El anterior, el de arriba.", ninguno="No nombra ninguno.")
PROGRAM = "Abrir uno de los programas instalados, o pasar a él si ya está abierto, aunque su nombre esté escrito como suena y aunque después haya algo más que hacer en él. También si no lo nombra pero lo que pide está en uno de ellos, como una carpeta, un documento, un chat o la papelera: «abre la calculadora», «ponme el editor de fotos», «Spotify», «abre Slack y escríbele a Ana»."


def target(name):
    return f"La ventana de «{name}»."


def space(number, names):
    return f"El espacio {number}" + (", el que tiene " + ", ".join(names) if names else ", que está vacío") + "."


def player(name):
    return f"Poner música en «{name}» sin decir cuál, o reanudar la que estaba: «pon algo», «dale play». No sirve si nombra una canción, un artista o una lista."


def tab(title):
    return f"Pasar a la pestaña «{title[:TITLE]}», que ya está abierta en el navegador."


def in_front(name, title):
    return f"{name}, con «{title[:TITLE]}»"


def window(name):
    return f"Pasar a la ventana de «{name}», que ya está abierta."
