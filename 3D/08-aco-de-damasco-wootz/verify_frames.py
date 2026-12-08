"""verify_frames.py - Verifica existencia, tamanho e brilho medio de todos os PNGs; re-renderiza quebrados."""
import os
import subprocess
import sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import timeline as T

BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
BELOW_NORMAL = 0x00004000
d = os.path.join(HERE, "renders", "full")
bad = []

for f in range(1, T.TOTAL_FRAMES + 1):
    p = os.path.join(d, f"f_{f:04d}.png")
    try:
        im = Image.open(p)
        im.load()
        a = np.asarray(im.convert("L"))
        if im.size != T.RES or a.mean() < 1.0:
            bad.append(f)
    except Exception:
        bad.append(f)

print("frames ruins:", bad)
for f in bad:
    p = os.path.join(d, f"f_{f:04d}.png")
    if os.path.exists(p):
        os.remove(p)

if bad:
    spec = ",".join(str(f) for f in bad)
    subprocess.run(
        [
            BLENDER,
            "-b",
            os.path.join(HERE, "scene.blend"),
            "--threads",
            "12",
            "-P",
            os.path.join(HERE, "gpu.py"),
            "-P",
            os.path.join(HERE, "render.py"),
            "--",
            "--frames",
            spec,
        ],
        creationflags=BELOW_NORMAL,
        check=True,
    )
print("VERIFY_OK")
