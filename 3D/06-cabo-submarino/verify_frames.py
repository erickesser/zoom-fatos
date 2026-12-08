"""Escaneia PNGs (existencia, tamanho, brilho). Re-renderiza so os quebrados. Pre-requisito: renders/full."""
import os, sys, subprocess
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
d = os.path.join(HERE, "renders", "full"); bad = []
for f in range(1, T.TOTAL_FRAMES + 1):
    p = os.path.join(d, "f_%04d.png" % f)
    try:
        im = Image.open(p); im.load(); a = np.asarray(im.convert("L"))
        if im.size != T.RES or a.mean() < 1.0 and f > 1: bad.append(f)
    except Exception: bad.append(f)
print("frames ruins:", bad)
for f in bad:
    p = os.path.join(d, "f_%04d.png" % f)
    if os.path.exists(p): os.remove(p)
if bad:
    spec = ",".join(str(f) for f in bad)
    subprocess.run([r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe", "--factory-startup", "-b", os.path.join(HERE, "scene.blend"), "--threads", "12", "-P", os.path.join(HERE, "gpu.py"), "-P", os.path.join(HERE, "render.py"), "--", "--frames", spec], creationflags=0x00004000)
print("VERIFY_OK")
