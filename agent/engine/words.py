"""What some words mean without asking a model, in every language of Sayhop at the same time. The words are in language/."""

import re
import unicodedata

from language import words

NUMBER = rf"\b(?:{words('numbers')})\b"
_NUMBER = re.compile(NUMBER)
# A field that takes a number in figures: «Phone number», «dd/mm/aaaa».
TAKES_DIGITS = re.compile(rf"\b(?:{words('takes_digits')})\b|\d")
_ANY_NUMBER = re.compile(NUMBER + r"|\d")
_STOP = re.compile(rf"^\W*(?:{words('stop')})(?:[ ,.!]+(?:{words('stop_more')}))*\W*$")

# A button with one of these may send, pay or delete.
DANGER = re.compile(rf"\b(?:{words('sends')}|{words('risky')})\b")
# And one of these does, whatever a model says.
SURELY_DANGER = re.compile(rf"\b(?:{words('sends')})\b")
# These only start something: «Nuevo pago», «New payment».
STARTS = re.compile(rf"\W*(?:{words('starts')}|\+)")
_DO_NOT = re.compile(rf"\b(?:{words('no')}) (?:(?:{words('no_filler')}) )*(\w+)")
COUNTER = re.compile(rf"^\W*[+−–-]\W*$|\b(?:{words('counts')})\b")
BIN = re.compile(rf"\b(?:{words('bin')})\b")
SEARCH = re.compile(rf"\b(?:{words('search')})\b")
LOADING = re.compile(rf"\b(?:{words('loading')})")
# A button that closes what is in front, without accepting anything.
CLOSES = re.compile(rf"\W*(?:{words('closes')}|{words('later')}|x)?\W*(?:{words('closes')}|×)\W*")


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
    """The start of each dangerous verb that the person said not to do: «no lo envíes», «do not send it»."""
    return {m[1][:4] for m in _DO_NOT.finditer(plain(phrase)) if DANGER.search(m[1])}


def mentions(name, roots):
    return any(word[:4] in roots for word in re.findall(r"\w+", plain(name)))
