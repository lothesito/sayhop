"""Arquitectura 8: Jev llama a las herramientas. Cada vuelta recibe la pantalla como metadatos y elige el elemento que sigue;
el tipo del elemento dice la herramienta (campo→escribir, lo demás→clic). El texto lo saca un modelo de extracción de la propia frase.
Solo si Jev duda se pasa al planificador que escribe (agente_arq). RESPALDO=0 lo apaga: en vez de eso pregunta."""
import base64, colorsys, difflib, hashlib, io, json, os, queue, re, threading, time
from concurrent.futures import ThreadPoolExecutor
from PIL import ImageStat
import nube, cerebro as C, agente as A, agente_arq as Q, decision_meta as M
from cerebro import plano
UCALLA = float(os.environ.get("UCALLA", ".85")); U1, UN, UFIN, RIESGO = (float(os.environ.get(k, d)) for k, d in (("U1", ".7"), ("UN", ".6"), ("UFIN", ".6"), ("RIESGO", ".5"))); RESPALDO = os.environ.get("RESPALDO", "1") == "1"
NUM = r"\b(cero|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci\w+|veint\w+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien\w*|doscient\w+|trescient\w+|mil)\b"
CLARO = re.compile(r"\b(envi\w*|pag\w*|compr\w*|elimin\w*|borr(?!ador)\w*|transfer\w*|public\w*|delete|send|pay|buy)\b"); SUPLENTE = os.environ.get("SUPLENTE", "anthropic/claude-haiku-5.5"); ESPERA = float(os.environ.get("ESPERA", "2.5"))
CONTADOR = re.compile(r"^\W*[+−–-]\W*$|\b(mas|menos|sumar|restar|aumentar|disminuir|subir|bajar|incrementar|reducir)\b")
def nombre_color(p):
    """Nombre en español de un color vivo; los grises y casi blancos no cuentan."""
    h, l, sa = colorsys.rgb_to_hls(*(v / 255 for v in p[:3])); h *= 360
    if l < .1 or l > .95 or sa < .22 or max(p[:3]) - min(p[:3]) < 38: return ""
    n = next(n for t, n in ((14, "rojo"), (42, "naranja"), (68, "amarillo"), (165, "verde"), (195, "celeste"), (255, "azul"), (292, "morado"), (340, "rosado"), (361, "rojo")) if h < t)
    return "marrón" if n == "naranja" and l < .4 else n
class Jev(Q.Arq):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); s.riesgos = {"0|": 0.0}; s.prendidos = {}; s.rl = threading.Lock(); s.hr = None; s.tok = [nube.conexion("decide") for _ in range(2)]; [c.warm() for c in s.tok]
    # --- riesgo de cada botón, medido antes de que la persona hable
    def _quien(s, e): return dict(boton=e.nombre[:80], de=e.fila[:50], pantalla=next((l[2:60] for l in s.texto.split("\n") if l.startswith("# ")), ""))
    def _llave(s, e): q = s._quien(e); return "0|" if re.fullmatch(r"[\d\s.,:/%]+", q["boton"]) else plano(q["boton"] + "|" + q["pantalla"])
    def _mide_riesgo(s):
        with s.rl:
            falta = {}
            for e in list(s.els.values()):
                if e.nombre and e.rol not in ("fila", "campo") and (k := s._llave(e)) not in s.riesgos: falta[k] = s._quien(e)
            L = list(falta.items())
            def tanda(T):
                q = {f"r{j}": dict(type="noul", instructions=dict(pregunta="Si alguien toca este botón ahora, ¿el toque por sí solo hace algo fuera de esta pantalla o que no se puede deshacer?", **v), criteria={"true": "Sí: envía o publica un mensaje, avisa o llama a otras personas, paga, compra, borra, firma, contrata, congela o cancela un servicio, o abre una puerta o cerradura.", "false": "No: solo abre, muestra, elige, marca, filtra, cambia un ajuste o un borrador, guarda, o se deshace enseguida tocando otra vez: encender o apagar un aparato, apuntarse a una actividad, responder sí o no a una invitación."}) for j, (_, v) in enumerate(T)}
                for _ in range(2):
                    try:
                        c = nube.conexion("decide"); c.connect(); j = M.pide(c, dict(model=M.JEV, state=dict(pantalla=s.texto[:6000]), questions=q)); s._paga(j)
                        for n, (k, _v) in enumerate(T): s.riesgos[k] = j["answers"][f"r{n}"]["noul"]
                        break
                    except Exception as x: s.errores_r = str(x)[:200]
            if L:
                with ThreadPoolExecutor(6) as p: list(p.map(tanda, [L[i:i + 40] for i in range(0, len(L), 40)]))
    def _antes_de_hablar(s): s.hr = threading.Thread(target=s._mide_riesgo, daemon=True); s.hr.start()
    def leer_antes(s): super().leer_antes(); s._antes_de_hablar(); s.hr.join(3)
    def riesgoso(s, e):
        if e.rol == "campo" or not e.nombre: return False
        n = plano(e.nombre if e.rol != "fila" else "")
        if e.rol == "fila" or re.match(r"(\W*)(nuev|crear|redact|agreg|\+)", n): return False
        k = s._llave(e)
        if k not in s.riesgos: s._mide_riesgo()
        r = s.riesgos.get(k, 1.0); return r >= RIESGO or r >= .1 and bool(CLARO.search(n))  # sin respuesta = se pide permiso
    def _paga(s, j):
        with s.gl: s.gasto += (j.get("usage") or {}).get("cost") or 0
    # --- respaldo: si el planificador se queda pensando, corre un suplente y gana el primero que conteste
    def _plan(s):
        texto, notas, tarea, previa = s.texto, "; ".join(s.notas) or "nada", s.tarea, s.previa; q = queue.Queue(); vivos = [0]
        def corre(quien, g):
            n = 0
            try:
                for l in g:
                    if l: n += 1; q.put((quien, l))
            except Exception as e: s.errores.append((quien, type(e).__name__))
            q.put((quien, None if n else False))
        def suplente():
            c = nube.conexion("backup"); r = nube.pedir(c, "POST", "/api/v1/chat/completions", Q.cuerpo(SUPLENTE, "", "low", Q.mensajes(SUPLENTE, texto, previa, notas, tarea)))
            if r.status != 200: raise RuntimeError(str(r.status))
            yield from s._lineas(r)
        def lanza(quien, g): vivos[0] += 1; threading.Thread(target=corre, args=(quien, g), daemon=True).start()
        def lee():
            lanza("titular", s._pensar(texto, notas)); gana = None; tope = time.perf_counter() + 25; sup = False
            while time.perf_counter() < tope:
                try: quien, l = q.get(timeout=ESPERA if not sup and not gana else 20)
                except queue.Empty:
                    if sup or gana: return
                    sup = True; lanza("suplente", suplente()); continue
                if gana and quien != gana: continue
                if l is False:
                    vivos[0] -= 1
                    if not sup: sup = True; lanza("suplente", suplente())
                    elif not vivos[0]: return
                    continue
                if l is None: return
                gana = quien; yield l
        return lee()
    # --- metadatos que la página no da: color de los botones lisos y texto de las filas mudas
    def _lee_fila(s, r):
        f = io.BytesIO(); r.convert("RGB").save(f, "PNG")
        q = dict(model=Q.VISTA, temperature=0, max_tokens=90, usage=dict(include=True), provider=dict(sort="latency"), messages=[dict(role="user", content=[dict(type="text", text="Es un trozo de la pantalla de un programa. Copia solo el texto que se lee, en una línea, con « · » entre partes. Si no hay texto responde: vacío"), dict(type="image_url", image_url=dict(url="data:image/png;base64," + base64.b64encode(f.getvalue()).decode()))])])
        try:
            j = json.loads(nube.pedir(nube.conexion("vision"), "POST", "/api/v1/chat/completions", q).read()); s._paga(j); t = re.sub(r"\s+", " ", j["choices"][0]["message"]["content"]).strip(" .«»")[:120]; return "" if plano(t).startswith("vaci") else t
        except Exception as x: s.errores_r = str(x)[:100]; return ""
    def _colores(s, im=None):
        im = im or s._foto(); k = im.width / C.ANCHO; pide = {}; quien = {}
        for e in s.els.values():
            b = e.caja
            if e.nombre or e.rol in ("fila", "campo", "texto") or not b or not (4 < b[2] <= 900 and 4 < b[3] <= 200 and b[0] >= 0 and b[1] >= 0 and b[0] + b[2] <= C.ANCHO and b[1] + b[3] <= C.ALTO): continue
            x, y, w, h = (v * k for v in b); r = im.crop((int(x), int(y), int(x + w), int(y + h)))
            if b[2] <= 90 and b[3] <= 90:
                m = int(min(r.size) * .28); z = r.crop((m, m, r.width - m, r.height - m)).convert("RGB"); st = ImageStat.Stat(z)
                if max(st.stddev) < 9 and (n := nombre_color([int(v) for v in st.mean])): quien[e.id] = "color " + n
                continue
            q = "fila" + hashlib.md5(r.resize((max(r.width // 3, 1), max(r.height // 3, 1))).convert("L").point(lambda v: v // 32).tobytes()).hexdigest(); quien[e.id] = q
            if q not in s.iconos: pide[q] = r
        if pide:
            with ThreadPoolExecutor(16) as p:
                for q, t in zip(pide, p.map(s._lee_fila, pide.values())): s.iconos[q] = t
        L = s.texto
        for i, q in quien.items():
            t = s.iconos.get(q, "") if q.startswith("fila") else q
            if t: e = s.els[i]; e.nombre = t; e.icono = True; L = L.replace(f"[{i}] casilla «»", f"[{i}] botón «{t}»")
        s.texto = L; super()._colores(im)
        if s.tarea is None: s.prendidos = {}
        for q, si in s.prendidos.items():  # botones que solo cambian de color: se recuerda si quedaron encendidos
            for e in s.els.values():
                if (e.rol, e.nombre, e.fila) == q and not e.marcado and si and not (e.apagado): e.marcado = True; s.texto = re.sub(rf"(\[{e.id}\] .*?)(?= · \[| · |\n|$)", r"\1 (marcado)", s.texto, count=1)
    def _cambio(s, a, b, *k):
        """Qué cambió, renglón por renglón y en su lugar; un número suelto dice de qué es."""
        if a == b:
            d = super()._cambio(a, b, *k); u = getattr(s, "ultimo", None)
            if u and u[0] not in ("fila", "campo") and d == "cambió de color, quedó hecho": s.prendidos[u[:3]] = not u[3]; s._colores(s.foto); return "quedó marcado" if not u[3] else "quedó desmarcado"
            return d
        A_, B_ = A.sin_id(a).split("\n"), A.sin_id(b).split("\n"); q, m = [], []
        def con(L, i): return L[i] if len(re.findall(r"[^\W\d_]", L[i])) > 3 else next((re.sub(r"(casilla|botón) «.*", "", L[j])[:40].strip(" ·#") for j in range(i - 1, max(-1, i - 4), -1) if len(re.findall(r"[^\W\d_]", re.sub(r"(casilla|botón) «.*", "", L[j]))) > 3), "") + ": " + L[i]
        for t, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A_, B_, autojunk=False).get_opcodes():
            if t != "equal": q += [con(A_, i) for i in range(i1, i2)]; m += [con(B_, j) for j in range(j1, j2)]
        if len(q) + len(m) > 8: return "cambió la pantalla"
        return ("cambió: " + (" / ".join(x[:90] for x in q[:2]) + " → " if q else "apareció ") + " / ".join(x[:90] for x in m[:3])) if m else "desapareció " + " / ".join(x[:60] for x in q[:2])
    def _tocar(s, reg, R, t0, op, e, delicado):
        """Antes de tocar comprueba qué hay de verdad en ese punto. Si una ventana lo tapa, la cierra sin aceptar."""
        def encima(x, px, py): s.arbol.encima(x, px, py); time.sleep(.03); return s.arbol.encima(x, px, py)  # la primera respuesta del navegador es la de la consulta anterior
        delicado = delicado or s.riesgoso(e)
        if not s.arbol.mostrar(e):  # la página se redibujó y este elemento ya no vive: se busca el nuevo
            k = s._clave(e); s._listar(False); n = s._buscar(k)
            if not n: return "no se puede tocar"
            e = n
        for _ in range(2):
            c = s.arbol.mostrar(e)
            if not c or not encima(e, c[0] + (min(c[2] * .3, 260) if e.rol == "fila" else min(c[2], 1900) / 2), c[1] + c[3] / 2): break
            z = [x for x in s.els.values() if x.rol != "fila" and x.id != e.id and x.caja and Q.EMERGE.fullmatch(plano(x.nombre)) and not encima(x, x.caja[0] + x.caja[2] / 2, x.caja[1] + x.caja[3] / 2)]
            if not z: break
            k = s._clave(e); v = e; r2 = dict(id=z[-1].id, estado="ok", sub=f"cierra lo que tapa: «{z[-1].nombre}»"); s.log.insert(-1, r2); super()._tocar(r2, R, t0, dict(op="clic"), z[-1], False); s._quieta(); e = s._hallar(k, v)
            if not e: return "no se puede tocar"
        s.ultimo = (e.rol, e.nombre, e.fila, bool(e.marcado)); return super()._tocar(reg, R, t0, op, e, delicado)
    # --- decisión y texto
    def _elige(s, hechos):
        b = M.cuerpo(s.texto, s.tarea, s.previa, hechos, "tool2", s.antes)
        for _ in range(2):
            try: j = M.pide(s.conj, b); s._paga(j); a = j["answers"]; return (*M.lee(a, "tool2"), a["cumplido"]["noul"] if "cumplido" in a else None)
            except Exception as x: s.errores.append(("jev", str(x)[:120])); s.conj = nube.conexion("decide")
        return None, 0, None
    def _textos(s):
        """Un hilo: qué quiere escribir la persona en cada campo a la vista."""
        F = {i: e for i, e in s.els.items() if e.editable}; sal = {}
        def f():
            q = {f"c{i}": dict(type="extract_text", instructions=f"Texto exacto que la persona quiere poner en el campo «{e.nombre or e.fila}». Si se corrige, lo último que dijo. Nulo si no lo dijo.") for i, e in list(F.items())[:20]}
            for _ in range(2):
                try:
                    j = M.pide(nube.conexion("extract"), dict(model=M.EXT, state=dict(frase=s.tarea), questions=q)); s._paga(j)
                    for i, e in F.items():
                        a = j["answers"].get(f"c{i}") or {}; sal[(e.nombre, e.fila)] = (a.get("value"), a.get("p_null", 0) or 0)
                    return
                except Exception as x: s.errores.append(("texto", str(x)[:120]))
        h = threading.Thread(target=f, daemon=True); h.start() if F else None; return h if F else None, sal
    def _bucle(s, R, t0):
        prohibido = {m[2][:4] for m in A.NO_HAGAS.finditer(plano(s.tarea)) if A.PELIGRO.search(m[2])}; hechos = []; R["jev"] = []; toques = {}; textos = {}; s.antes = list(s.notas); mismos = {}; con_num = bool(re.search(NUM + r"|\d", plano(s.tarea)))
        def pasa(por):
            R["respaldo"] = por; R["paso_a_respaldo"] = len(R["jev"])
            if not RESPALDO: return "pregunta: ¿me lo dices de otra forma?"
            v, Q.ARQ = Q.ARQ, 2
            try: return super(Jev, s)._bucle(R, t0)
            finally: Q.ARQ = v
        h, sal = s._textos(); textos.update({"h": h, "s": sal}); firma = {(e.nombre, e.fila) for e in s.els.values() if e.editable}
        for vuelta in range(20):
            if s.alto.is_set() or s.m.persona.is_set(): return "parado"
            t = time.perf_counter(); el, seg, ya = s._elige(hechos); R["jev"].append((el, round(seg, 2), round(1000 * (time.perf_counter() - t)), ya))
            if el is None: return pasa("jev no respondió")
            if ya is not None and ya >= .7: return "listo"
            if ya is not None and el == "terminado" and ya < .3: return pasa("terminado con dudas")
            if ya is not None and el not in M.SALIDAS and ya >= .4: return pasa("duda si ya terminó")
            if el in M.SALIDAS:
                if el == "terminado": return "listo" if seg >= UFIN and hechos else pasa("terminado con dudas") if hechos or seg < .85 else "listo"
                if hechos or seg < UCALLA: return pasa(el)
                return {"no_es_para_mi": "ignorado", "no_hacer": "ignorado", "falta_dato": "espera el resto de la frase", "no_existe": "no está: no lo veo en esta pantalla", "ambiguo": "pregunta: hay más de una opción, ¿cuál?"}[el]
            e = s.els.get(int(el[1:]))
            if not e or seg < (U1 if not hechos else UN): return pasa("poca seguridad")
            if e.apagado: return pasa("desactivado")
            k = s._clave(e)[:3] + (s.texto,); toques[k] = toques.get(k, 0) + 1
            if toques[k] > 1: return pasa("se repite")
            q = s._clave(e)[:3]; mismos[q] = mismos.get(q, 0) + 1
            if mismos[q] > 1 and con_num: return pasa("contador")  # sumar y restar no es lo suyo
            n = plano(e.nombre)
            if not e.editable and CONTADOR.search(n) and re.search(NUM + r"|\d", plano(s.tarea)): return pasa("contador")
            que = f"«{e.nombre[:50]}»" + (f" de {e.fila}" if e.fila and e.rol != "fila" else ""); antes, foto0 = s.texto, s.foto; reg = dict(id=e.id, estado="ok", jev=round(seg, 2)); g = False
            if e.editable:
                F = {(x.nombre, x.fila) for x in s.els.values() if x.editable}
                if not F <= firma: firma = F; textos["h"], textos["s"] = s._textos()
                if textos["h"]: textos["h"].join(3)
                v, nulo = textos["s"].get((e.nombre, e.fila), (None, 1)); v = (v or "").strip(" .,;:«»\"“”")
                if not v or nulo > .4: return pasa("sin texto claro")
                if re.search(NUM, plano(v)) and (re.search(r"fecha|dia|ano|hora|telef|celular|numero|monto|importe|precio|cantidad|total|dni|codigo|dd|mm|\d", n)): return pasa("número en palabras")
                op = dict(op="texto", s=v, limpiar=True); reg["sub"] = f"escribe [{e.id}] «{v}»"; et = f"escribí «{v}» en «{s._etiqueta(e)}»"
            else:
                if e.rol != "fila" and any(w[:4] in prohibido for w in re.findall(r"\w+", n)): return pasa("prohibido")
                g = s.riesgoso(e); op = dict(op="clic"); reg["sub"] = f"clic [{e.id}] «{e.nombre[:50]}»"; et = f"clic en {que}"
            s.log.append(reg); f = s._tocar(reg, R, t0, op, e, g)
            if f == "no se puede tocar": return pasa(f)
            if f: return f
            s._quieta(); d = s._cambio(antes, s.texto, foto0); reg["quedo"] = d; hechos.append(f"{et} → {d}"[:260]); s.notas.append(hechos[-1])
            if g: return "listo" if d != "no cambió nada" else f"pregunta: hice {et} y no veo ningún cambio"
            if not e.editable and d == "no cambió nada":  # quizá una ventana tapa la pantalla: se cierra sin aceptar y se sigue
                z = [x for x in s.els.values() if x.rol != "fila" and x.id != e.id and Q.EMERGE.fullmatch(plano(x.nombre))]
                if z and not R.get("cerro"):
                    R["cerro"] = 1; r2 = dict(id=z[-1].id, estado="ok", sub=f"cierra lo que tapa: «{z[-1].nombre}»"); s.log.append(r2); hechos.pop(); s.notas.pop(); toques.clear(); s._tocar(r2, R, t0, dict(op="clic"), z[-1], False); s._quieta(); r2["quedo"] = s._cambio(antes, s.texto, foto0); continue
                return pasa("sin efecto a la vista")
            if not e.editable and d.startswith("solo cambió"): return pasa("sin efecto a la vista")
        return pasa("muchos pasos")
