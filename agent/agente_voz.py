"""Cadena completa: audio → Scribe v3 Live → Jev → manos. El modelo de voz solo oye; Jev decide durante el silencio y el clic sale cuando la pausa confirma que terminó."""
import json, os, re, subprocess, time
import nube; from agente_jev import Jev; from cerebro import plano; from platforms import here
from agente import Agente as _A
D = os.path.dirname(os.path.abspath(__file__)) + "/"; igual = lambda t: re.sub(r"\W+", " ", plano(t)).strip()
class Voz(Jev):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); s.pre = None; s.salta = False
        s.oido = subprocess.Popen(["node", D + "vivo/oido.mjs"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1); s._di(conf={**nube.oido(), "graba": here.recorder(D + "sayhop-hands", getattr(s, "grabadora", ""))}); assert s._oye()["e"] == "listo"
    def _di(s, **m): s.oido.stdin.write(json.dumps(m) + "\n"); s.oido.stdin.flush()
    def els_ids(s): return {f"e{i}" for i in s.els}
    def _oye(s): return json.loads(s.oido.stdout.readline())
    def _listar(s, *a, **k):
        if s.salta: s.salta = False; return s.texto
        return super()._listar(*a, **k)
    def _precalcula(s, f):
        v = s.tarea, s.previa, getattr(s, "antes", None), s.notas if hasattr(s, "notas") else []
        s._listar(); s._antes_de_hablar(); s.previa = "" if v[0] is None else (v[1] + " / " if v[1] else "") + v[0]; s.antes = [] if v[0] is None else list(v[3]); s.tarea = f
        tx = Jev._textos(s); el = Jev._elige(s, []); s.pre = (igual(f), s.texto, el, tx, time.time()); s.tarea, s.previa, s.antes = v[0], v[1], v[2]
    def _elige(s, hechos):
        if not hechos and s.pre and s.pre[:2] == (igual(s.tarea), s.texto): return s.pre[2]
        return super()._elige(hechos)
    def _textos(s):
        if s.pre and s.pre[:2] == (igual(s.tarea), s.texto): p = s.pre[3]; s.pre = (*s.pre[:3], (None, {})) if False else s.pre; return p
        return super()._textos()
    def oir(s, pcm, ev=lambda **k: None): s._di(pcm=pcm); return s._obedece(s._escucha(ev))
    def _escucha(s, ev):
        """Mientras la persona habla, Jev ya va decidiendo con lo que se lleva oído."""
        s.pre = None; t = {}
        while True:
            m = s._oye()
            if m.get("cancelado"): continue  # un toque corto de la tecla no es una orden
            t[m["e"]] = m["t"]; ev(**{**m, "e": "voz_" + m["e"], "t": m["t"] / 1000})
            if m["e"] == "texto" and m["texto"]:
                s._precalcula(m["texto"]); q, conf = s.pre[2][:2] if s.pre and s.pre[2] else (None, 0)  # sin ventana que leer no hay nada precalculado
                if q and q in s.els_ids() and conf >= 0.7: s._di(seguro=m["texto"])
            if m["e"] == "final": return m
    def _obedece(s, m):
        f = m["texto"]; s.salta = bool(s.pre and s.pre[0] == igual(f) and time.time() - s.pre[4] < 1.5)
        r = super().recibir(f); r.update(oyo=f, fin_voz=m["fin_voz"], entera=m["entera"], adelanto=bool(s.pre)); return r
