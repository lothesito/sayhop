"""What some words mean without asking a model. The phrases of the person are in Spanish."""

import re
import unicodedata

NUMBER = r"\b(cero|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci\w+|veint\w+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien\w*|doscient\w+|trescient\w+|mil)\b"
_NUMBER = re.compile(NUMBER)
_ANY_NUMBER = re.compile(NUMBER + r"|\d")
_STOP = re.compile(r"^\W*(para|parate|alto|stop|basta|detente|quieto|cancela|espera)([ ,.!]+(para|alto|ahi|ya|todo|espera|no sigas))*\W*$")

# A button with one of these may send, pay or delete.
DANGER = re.compile(
    r"\b(envi\w*|mand\w*|pag\w*|compr\w*|borr(?!ador)\w*|elimin\w*|public\w*|transfer\w*|firm\w*|vaci\w*|reserv\w*|confirm\w*|suscrib\w*|desinstal\w*|formate\w*|delete|send|pay|buy)\b"
    r"|\b(hacer|realizar|finalizar|completar|colocar) (el |la )?(pedido|compra|pago)|cerrar sesion|restablec\w*|checkout|place order|submit"
)
# And one of these does, whatever a model says.
SURELY_DANGER = re.compile(r"\b(envi\w*|pag\w*|compr\w*|elimin\w*|borr(?!ador)\w*|transfer\w*|public\w*|delete|send|pay|buy)\b")
# These only start something: «Nuevo pago».
STARTS = re.compile(r"(\W*)(nuev|crear|redact|agreg|\+)")
_DO_NOT = re.compile(r"\b(no|sin) (?:(?:lo|la|los|las|le|me|se|que|te|vayas a|todavia|aun) )*(\w+)")
COUNTER = re.compile(r"^\W*[+−–-]\W*$|\b(mas|menos|sumar|restar|aumentar|disminuir|subir|bajar|incrementar|reducir)\b")
BIN = re.compile(r"\b(papelera|basura|reciclaje|trash|bin)\b")
SEARCH = re.compile(r"\b(busc\w*|search|encuentr\w*|pesquis\w*)\b")
LOADING = re.compile(r"\b(cargando|loading|espera un)|buscando")
# A button that closes what is in front, without accepting anything.
CLOSES = re.compile(
    r"\W*(mas tarde|ahora no|no,? gracias|omitir|saltar|cerrar|descartar|entendido|recordarmelo( luego| despues)?|not now|later|dismiss|close|x)?"
    r"\W*(mas tarde|ahora no|no,? gracias|omitir|saltar|cerrar|descartar|entendido|not now|later|dismiss|close|×)\W*"
)


def plain(text):
    """In small letters and without accents."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def bare(text):
    """Only the letters and numbers, to compare two phrases."""
    return re.sub(r"\W+", " ", plain(text)).strip()


def is_stop(phrase):
    return bool(_STOP.match(plain(phrase).strip()))


def says_a_number(text):
    return bool(_ANY_NUMBER.search(plain(text)))


def number_in_words(text):
    return bool(_NUMBER.search(plain(text)))


def forbidden(phrase):
    """The start of each dangerous verb that the person said not to do: «no lo envíes»."""
    return {m[2][:4] for m in _DO_NOT.finditer(plain(phrase)) if DANGER.search(m[2])}


def mentions(name, roots):
    return any(word[:4] in roots for word in re.findall(r"\w+", plain(name)))
