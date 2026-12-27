"""Lee los elementos que publica la ventana: nombre, estado, valor y posición de cada uno, también los que no se ven.
No sabe de qué sistema vienen: solo usa la interfaz Node de platforms/base.py."""
import re, time
from platforms import here
from platforms.base import Gone, NotPublished
TOCA = {"button": "botón", "push button": "botón", "toggle button": "botón", "link": "enlace", "check box": "casilla", "radio button": "opción", "page tab": "pestaña", "menu item": "menú", "combo box": "lista", "list item": "ítem", "switch": "interruptor", "slider": "deslizador", "spin button": "número",
        "check menu item": "menú", "radio menu item": "menú", "tree item": "ítem", "icon": "ítem", "table cell": "celda"}
HOJA = {"tree item", "icon", "table cell"}  # en una página web estos llevan cosas dentro: ahí no son un botón
CAMPO = {"entry", "text", "password text", "spin button"}
MARCA = re.compile(r"(^|[ _-])(on|active|activo|selected|checked|current|pressed)($|[ _-])")
class E:
    __slots__ = ("o", "id", "rol", "nombre", "valor", "marcado", "caja", "fila", "editable", "apagado", "icono")
def documento(o, n=0):
    if o.role == "document web": return o
    for c in (o.children() if n < 25 else ()):
        r = documento(c, n + 1)
        if r: return r
class Arbol:
    def __init__(s, titulo, escala): s.titulo, s.k, s.raiz = titulo, escala, None
    def _raiz(s):
        if s.raiz is None:
            v = here.frame_by_title(s.titulo).node; s.raiz = documento(v) or v
        return s.raiz
    def caja(s, o):
        b = o.box(); return b and tuple(v / s.k for v in b)
    def leer(s):
        """Devuelve (texto para el modelo, {id: elemento})."""
        for i in range(12):  # la página puede cambiar mientras se lee: se vuelve a leer
            try: r = s._raiz(); r.refresh(); s.els = {}; L = s._ver(r); break
            except (Gone, NotPublished):
                if i == 11: raise
                if i > 3: s.raiz = None
                time.sleep(.03)
        s.texto = s._escribir(L); return s.texto, s.els
    def _nuevo(s, o, rol, nombre, **k):
        e = E(); e.o, e.rol, e.nombre, e.valor, e.marcado, e.caja, e.editable, e.apagado, e.fila = o, rol, nombre, None, None, s.caja(o), False, False, ""
        for a, b in k.items(): setattr(e, a, b)
        e.id = len(s.els) + 1; s.els[e.id] = e; return e
    def _hijos(s, o): return o.children()
    def _ver(s, o):
        """Líneas de este nodo: (partes, caja, suelta). Una fila o tarjeta sale en una sola línea."""
        rol = o.role; st = o.states(); nom = re.sub(r"\s+", " ", o.name).strip()
        uno = lambda x, caja=None: [([x], caja or s.caja(o), True)]
        if rol == "static" or rol == "label" and not o.count(): return uno(nom) if nom else []
        at = o.attributes()
        marcado = any(x in st for x in ("checked", "pressed", "selected")) or bool(MARCA.search(at.get("class", "")))
        if rol == "password text": e = s._nuevo(o, "contraseña", nom or at.get("placeholder-text", "") or "Contraseña", apagado=True); return uno(e, e.caja)  # no se lee ni se toca
        if rol in CAMPO and ("editable" in st or rol == "entry"):
            try: v = o.text()
            except Gone: v = ""
            e = s._nuevo(o, "campo", nom or at.get("placeholder-text", ""), valor=v, editable=True); return uno(e, e.caja)
        if rol == "table cell" and nom and not o.count():
            try: nom = f"{nom}: {o.text(80)}"  # en una hoja de cálculo el nombre es la posición
            except Gone: pass
        if rol in TOCA and (rol not in HOJA or not o.count()):
            e = s._nuevo(o, TOCA[rol], nom, marcado=marcado, apagado="sensitive" not in st); return uno(e, e.caja)
        if rol == "image": return uno(f"imagen «{nom}»") if nom else []
        e = s._nuevo(o, "fila", "", marcado=marcado) if o.clickable() else None
        L = []
        for x in (x for h in s._hijos(o) for x in s._ver(h)):  # lo que está a la misma altura va en la misma línea
            a = L[-1] if L else None
            if a and a[2] and x[2] and a[1] and x[1] and x[1][0] > a[1][0] and abs((a[1][1] + a[1][3] / 2) - (x[1][1] + x[1][3] / 2)) < .4 * max(a[1][3], x[1][3]): L[-1] = (a[0] + x[0], x[1] if x[1][3] > a[1][3] else a[1], True)
            else: L.append(x)
        n = sum(len(x[0]) for x in L); grupos = sum(1 for x in L if len(x[0]) > 1)
        if rol == "heading" and n: return [(["# " + " ".join(s._txt(p) for x in L for p in x[0])], s.caja(o), False)]
        if 1 < n <= 10 and grupos <= 1 and rol != "document web":
            P = [p for x in L for p in x[0]]
            if e: e.nombre = " · ".join(s._txt(p) for p in P if isinstance(p, str)) or "fila"; P = [e] + P
            return [(P, s.caja(o), False)]
        if e:
            if n == 1 and isinstance(L[0][0][0], str): e.nombre = L[0][0][0]; e.rol = "texto"; return [([e], e.caja, True)]
            if not L and e.caja and 8 <= e.caja[2] <= 900 and 8 <= e.caja[3] <= 200: e.rol = "botón"; return uno(e, e.caja)  # se puede tocar y no dice qué es: lo nombra la foto
            del s.els[e.id]
        return L
    @staticmethod
    def _txt(p): return p if isinstance(p, str) else p.nombre
    def _escribir(s, L):
        """Pasa las líneas a texto. Un botón repetido o sin nombre dice de quién es."""
        veces = {}; celdas = {}; en_fila = lambda P: any(not isinstance(p, str) and p.rol == "fila" for p in P)
        for P, _, _ in L:
            for p in P:
                if isinstance(p, str): q = (p, en_fila(P)); celdas[q] = celdas.get(q, 0) + 1
                elif p.rol not in ("fila", "campo"): veces[p.nombre] = veces.get(p.nombre, 0) + 1
        T, previo, num = [], "", 0; s.els = {}
        for P, _, _ in L:
            t = [p for p in P if isinstance(p, str)]; letras = [x for x in t if len(re.findall(r"[^\W\d_]", x)) > 2 and not re.fullmatch(r"\d+ \w{3}\w*\.?( \d{4})?", x)]
            if t and re.fullmatch(r"#?\d{3,}", t[0]) and celdas[(t[0], en_fila(P))] == 1: dueno = t[0]
            else: dueno = next((x for x in letras if celdas[(x, en_fila(P))] == 1), max(letras, key=len, default="")) or (next((x for x in t if len(x) > 3), "") if len(t) > 1 else "") or previo
            q = []; dos = ""
            for p in P:
                if isinstance(p, str): q.append(p); continue
                num += 1; p.id = num; s.els[num] = p; p.fila = re.sub(r":( .*)?$", "", dueno.lstrip("# "))[:50]; m = " (marcado)" if p.marcado else ""
                if p.rol == "fila": dos = f"[{num}] fila" + (" (marcada)" if p.marcado else "") + ": "
                elif p.editable: q.append(f"[{num}] campo «{p.nombre or p.fila}» " + (f"tiene escrito «{p.valor}»" if p.valor else "vacío"))
                elif p.rol == "texto": q.append(f"[{num}] «{p.nombre}»{m}")
                else: q.append(f"[{num}] {p.rol if p.nombre else 'casilla'} «{p.nombre}»" + (f" de {p.fila}" if p.fila and (veces[p.nombre] > 1 or not p.nombre) else "") + m + (" (desactivado)" if p.apagado else ""))
            T.append(dos + " · ".join(q)); previo = dueno if t else ("" if len(P) > 1 else previo)
        return "\n".join(T)
    # --- para tocar
    def mostrar(s, e):
        """Trae el elemento a la parte visible y devuelve su centro, o None."""
        c = s.caja(e.o)
        if not c or c[2] <= 0: return None
        if not s.a_la_vista(e, c): e.o.reveal()
        return s.caja(e.o)
    def alcanza(s, e, x, y, ancho, alto):
        """¿Se puede tocar ese punto? Solo dentro de la ventana, salvo lo que el sistema dibuja aparte."""
        return e.o.floats or 0 <= x <= ancho and 0 <= y <= alto
    def a_la_vista(s, e, c): return e.o.floats or s._cabe(c)
    def _cabe(s, c): return c[0] >= 0 and c[1] >= 0 and c[0] + min(c[2], 1900) <= 1921 and c[1] + min(c[3], 1190) <= 1201
    def encima(s, e, x, y):
        """Si otra cosa tapa el punto, devuelve ese elemento."""
        r = s._raiz().at(x * s.k, y * s.k)
        if r is None: return None
        def sube(a, b):
            for _ in range(30):
                if a is None: return False
                if a == b: return True
                a = a.parent()
            return False
        return None if sube(r, e.o) or sube(e.o, r) else r
