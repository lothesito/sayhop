"""Where the synthetic voice of a phrase is. The same rule as vivo/voces.py."""
import hashlib, os, random
from vivo.voces import VOZ
def pcm(f): m, v = random.Random(f).choice(VOZ); return f"{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/vivo/voz/" + hashlib.md5((m + v + f).encode()).hexdigest() + ".pcm"
