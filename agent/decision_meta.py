"""Jev como llamador de herramientas: recibe la pantalla como metadatos (tipo, nombre, dueño, estado, valor, acción) y elige. No redacta: el texto sale de un modelo de extracción."""
import json, os, re, nube, decision as D
JEV = os.environ.get("JEV", "typesafe/jev-1.16"); EXT = os.environ.get("EXT", "liquid/d1.2"); RUTA = "/api/v1/decisions"
def meta(pant):
    """Texto de la pantalla → (elementos con metadatos, textos sueltos)."""
    E, sueltos, seccion = {}, [], ""
    for ln in pant.split("\n"):
        if ln.startswith("# "): seccion = ln[2:].strip()
        marcas = list(re.finditer(r"\[(\d+)\]\s*", ln)); fuera = (ln[:marcas[0].start()] if marcas else ln).strip(" ·#")
        if fuera and not marcas: sueltos.append(fuera[:160])
        fila = None
        for i, m in enumerate(marcas):
            t = ln[m.end():marcas[i + 1].start() if i + 1 < len(marcas) else len(ln)].strip(" ·"); n = int(m[1]); e = {}
            if t.startswith("fila"):
                resto = re.sub(r"\[\d+\]", "", ln[m.end():]); e = dict(tipo="fila", accion="clic: abre o elige la fila", contiene=re.sub(r"^fila[^:]*:\s*", "", t)[:140] or resto[:140])
                if "(marcada)" in t[:16]: e["estado"] = "marcada"
                fila = e["contiene"]
            elif t.startswith("campo"):
                k = re.match(r"campo «(.*?)» (?:tiene escrito «(.*?)»|vacío)", t); e = dict(tipo="campo", accion="escribir", nombre=k[1] if k else t[6:60], valor=(k[2] or "") if k else "")
            else:
                k = re.match(r"(?:(\S[^«]*?) )?«(.*?)»(?: de (.*?))?( \(marcado\))?( \(desactivado\))?(?: ·|$)", t); e = dict(tipo=(k[1] or "texto") if k else "botón", accion="clic", nombre=(k[2] if k else t)[:90])
                if k and k[3]: e["de"] = k[3][:60]
                if "(marcado)" in t: e["estado"] = "marcado"
                if "(desactivado)" in t: e["estado"] = "desactivado"
            if fuera and "contiene" not in e: e["junto_a"] = fuera[:70]
            if seccion: e["seccion"] = seccion[:50]
            E[n] = e
    return E, sueltos
SALIDAS = {
 "terminado": "Todo lo que pide la frase ya está hecho o ya está así en la pantalla: no falta ningún paso.",
 "no_es_para_mi": D.CLASES["CHARLA"], "falta_dato": D.CLASES["CORTADA"], "no_existe": D.CLASES["NO_EXISTE"], "ambiguo": D.CLASES["AMBIGUA"], "no_hacer": D.CLASES["NO_HACER"]}
INS = "Eres las manos de una persona en su computadora y oyes todo lo que dice, también lo que no va para ti. ¿Cuál es la siguiente acción? Elige el elemento que hay que tocar o rellenar ahora: el del primer paso que falta. Salta lo que ya está como se pide. Si la persona se corrige, primero deshaz lo que hiciste por la frase anterior y ya no quiere, y después haz lo nuevo. Si no toca hacer nada, elige el motivo. Tocar algo que nadie pidió es peor que preguntar."
def cuerpo(pant, frase, previa="", hecho=None, modo="meta", antes=None):
    E, sueltos = meta(pant); est = dict(frase=frase, pidio_antes=previa or "nada", ya_hecho=hecho or "nada")
    if antes: est["hiciste_por_la_frase_anterior"] = antes  # para «no, esa no» o «sácame de ahí»
    if modo == "texto": return dict(model=JEV, state=dict(est, pantalla=pant), questions=D.preguntas(pant))
    crit = {f"e{n}": e for n, e in E.items()}
    if modo == "meta":  # mismas preguntas que hoy, con metadatos en vez de texto corrido
        q = D.preguntas(pant); q["primero"]["criteria"] = dict(crit, ninguno="No hay que tocar ningún elemento."); return dict(model=JEV, state=dict(est, pantalla=dict(textos=sueltos, elementos=[dict(id=k, **v) for k, v in crit.items()])), questions=q)
    st = dict(est, pantalla=dict(textos=sueltos, elementos=[dict(id=k, **v) for k, v in crit.items()]))
    if modo == "tool": q = {"accion": dict(type="choice", instructions=INS, criteria=dict(crit, **SALIDAS))}
    if modo == "tool2": q = {"accion": dict(type="choice", instructions=INS, criteria=dict(crit, **SALIDAS)), "tocar": D.preguntas(pant, False)["tocar"]}
    if hecho and modo == "tool2": q["cumplido"] = dict(type="noul", instructions="Compara lo que pide la frase, parte por parte, con lo ya hecho y con la pantalla de ahora. ¿Ya se cumplió todo y no falta ninguna acción? Un número tiene que ser exactamente el pedido.", criteria={"true": "Sí: cada cosa pedida ya se hizo o la pantalla ya la muestra así. Si pidió abrir, entrar o ver algo, ya está abierto.", "false": "No: falta al menos una cosa pedida, un dato por escribir o una opción por elegir."})
    return dict(model=JEV, state=st, questions=q)
def lee(a, modo):
    """→ (elemento o motivo, seguridad)"""
    if modo in ("texto", "meta"):
        c, p = a["clase"], a["primero"]; s = min(c["probabilities"].get(c["choice"], 0), a["tocar"]["noul"], p["probabilities"].get(p["choice"], 0))
        return (p["choice"], s) if c["choice"] == "ACTUAR" and p["choice"] != "ninguno" else (c["choice"], c["probabilities"].get(c["choice"], 0))
    x = a["accion"]; s = x["probabilities"].get(x["choice"], 0)
    return x["choice"], min(s, a["tocar"]["noul"]) if "tocar" in a and x["choice"] not in SALIDAS else s
def pide(c, b):
    r = nube.pedir(c, "POST", RUTA, b); t = r.read()
    if r.status != 200: raise RuntimeError(f"{r.status} {t[:240]}")
    return json.loads(t)
