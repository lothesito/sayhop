"""Synthesize the spoken audio for a phrase file. Usage: voces.py frases/desktop.json [ids]. Skips audio that already exists."""
import array, hashlib, json, os, random, sys
from concurrent.futures import ThreadPoolExecutor
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, A); import nube
VOZ = [("elevenlabs/eleven-v4-turbo", v) for v in ("sarah", "george", "adam", "alice")] + [("google/gemini-3.8-flash-tts", v) for v in ("Kore", "Puck")] + [("inworld/inworld-tts-2-flash", "Diego")]
def voz(f):
    m, v = random.Random(f).choice(VOZ); p = f"{A}/vivo/voz/" + hashlib.md5((m + v + f).encode()).hexdigest() + ".pcm"
    if os.path.exists(p): return 0
    for _ in range(4):
        q = nube.pedir(nube.conexion("speech"), "POST", "/api/v1/audio/speech", dict(model=m, voice=v, input=f, response_format="pcm")); b = q.read()
        if q.status == 200 and len(b) > 4000: break
    else: raise RuntimeError(f"speech {q.status}")
    a = array.array("h", b[:len(b) // 2 * 2]); n = len(a); i = 0
    while n > 2400 and max(map(abs, a[n - 240:n])) < 350: n -= 240  # drop trailing silence: the clock starts when speech ends
    while i < n - 2400 and max(map(abs, a[i:i + 240])) < 350: i += 240
    open(p, "wb").write(a[i:n].tobytes()); return 1
if __name__ == "__main__":
    ids = sys.argv[2].split(",") if len(sys.argv) > 2 else None; F = json.load(open(sys.argv[1]))
    L = [f for k, v in F.items() if not ids or k.split("|")[0] in ids for f in v[0]["frases"]]; nube.llave("speech")
    with ThreadPoolExecutor(10) as p: print("new audio files:", sum(p.map(voz, L)), "of", len(L))
