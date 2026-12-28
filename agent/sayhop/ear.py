"""The microphone, read in the background: it speaks at any time while it is open. `live`: the words arrive while they are said, not only at each pause."""
import json
import queue
import threading
import time


class Ear:
    def __init__(self, process, level, live): self.p, self.level, self.live = process, level, live; self.lock = threading.Lock(); self.said = queue.Queue(); self.open = False; self.heard = time.time()
    def tell(self, **m):
        with self.lock: self.p.stdin.write(json.dumps(m) + "\n"); self.p.stdin.flush()
    def next(self): return self.said.get()
    def set(self, on): self.open = on; self.heard = time.time(); self.tell(abierto=on)

    def start(self, on_words, wake):
        """on_words(text) at each pause; wake(«open») when a new order starts, wake(«deaf») when the ear is gone."""
        def read():
            for line in self.p.stdout:
                m = json.loads(line); e = m["e"]
                if e == "nivel": self.level(m["v"])
                elif e == "error" and m["m"].startswith("no pude abrir"): print("hearing:", m["m"], flush=True)
                elif e not in ("listo", "abierto", "cerrado") and not m.get("cancelado"):  # a short tap of the key is not an order
                    if m.get("texto") and e != "oye": on_words(m["texto"])  # words that may still change are only to be shown
                    self.said.put(m)
                    if m.get("abierto"): wake("open")
            wake("deaf"); self.said.put(dict(e="final", texto="", t=0, fin_voz=0, entera=False))
        threading.Thread(target=read, daemon=True).start()
    def close(self):
        try: self.p.stdin.close()
        except OSError: pass
