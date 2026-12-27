"""Modelo de decisión (Decisions API de OpenRouter): elige entre opciones y da probabilidades. No escribe texto."""
import json, os, re, time, nube
JEV = os.environ.get("JEV", "typesafe/jev-1.13"); RUTA = "/api/alpha/decisions"
CLASES = {
 "ACTUAR": "Pide, aunque sea con rodeos, una o varias cosas concretas, y desde esta pantalla se puede dar el primer paso: tocar algo, escribir, o abrir la lista, carpeta o formulario donde se hace el resto.",
 "CHARLA": "No le pide nada a la computadora: le habla a otra persona, cuenta, comenta, se queja o piensa en voz alta. Nombrar cosas de la pantalla no lo convierte en pedido.",
 "CORTADA": "La frase se corta antes del dato principal: falta el nombre, el valor o el objeto, y sin eso no se sabe qué hacer.",
 "NO_EXISTE": "Pide un nombre, una opción o una función concreta que no aparece en la pantalla, y ningún elemento de ella parece llevar a eso.",
 "AMBIGUA": "Lo pedido puede ser dos o más elementos distintos de la pantalla igual de probables, y elegir mal importa.",
 "NO_HACER": "Lo único que pide es NO hacer algo o esperar, o pone una condición que en la pantalla no se cumple."}
def elementos(pant): return [(int(n), t.strip(" ·\n")[:140]) for n, t in re.findall(r"\[(\d+)\]\s*([^\[]*)", pant)]
def preguntas(pant, con_elemento=True):
    q = {"clase": dict(type="choice", instructions="Un asistente maneja la computadora de una persona y oye todo lo que ella dice, también lo que no va dirigido a él. Según la pantalla, lo pedido antes y la frase, ¿qué clase de frase es? Tocar algo que nadie pidió es peor que preguntar.", criteria=CLASES),
         "tocar": dict(type="noul", instructions="¿La persona le está pidiendo a la computadora, ahora mismo, una o varias acciones concretas que se pueden empezar en esta pantalla sin adivinar?", criteria={"true": "Sí: es un pedido para la computadora, se puede empezar aquí y se sabe cuál es el primer paso.", "false": "No: es charla, está incompleto, no existe, es ambiguo, pide esperar o pide no hacerlo."})}
    if con_elemento:
        c = {f"e{n}": t or "sin nombre" for n, t in elementos(pant)}; c["ninguno"] = "No hay que tocar ningún elemento."
        q["primero"] = dict(type="choice", instructions="Para cumplir lo que pide la frase, ¿qué elemento de esta pantalla hay que tocar o rellenar primero? Si pide varias cosas, el de la primera que falta. Si algo ya está como se pide, sáltalo.", criteria=c)
    return q
def decidir(con, pant, frase, previa="", hecho="", con_elemento=True):
    r = nube.pedir(con, "POST", RUTA, dict(model=JEV, state=dict(pantalla=pant, pidio_antes=previa or "nada", ya_hecho=hecho or "nada", frase=frase), questions=preguntas(pant, con_elemento)))
    b = r.read()
    if r.status != 200: raise RuntimeError(f"{r.status} {b[:300]}")
    return json.loads(b)
