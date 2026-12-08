"""contact.py - Contact Sheet: 18 stills em meia resolucao (540x960) + legendas, grade 6x3."""
import glob
import os
import subprocess
import sys
import psutil
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import timeline as T

BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
BELOW_NORMAL = 0x00004000
times = T.contact_times()

vram = int(
    subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        text=True,
    ).split()[0]
)
ram = psutil.virtual_memory().percent
print(f"Recursos antes do Contact Sheet: RAM={ram:.1f}% VRAM={vram} MiB")
if ram > 80 or vram > 9600:
    sys.exit(f"Acima do limite de 80% (RAM {ram:.1f}%, VRAM {vram} MiB) - abortando.")

cmd = [
    BLENDER,
    "-b",
    os.path.join(HERE, "scene.blend"),
    "--threads",
    "12",
    "-P",
    os.path.join(HERE, "gpu.py"),
    "-P",
    os.path.join(HERE, "bl_stills.py"),
    "--",
    ",".join(f"{t:.3f}" for t in times),
]
r = subprocess.run(cmd, creationflags=BELOW_NORMAL, capture_output=True, text=True, encoding="utf-8", errors="replace")
print(r.stdout[-1200:])
if r.returncode:
    print(r.stderr[-1500:])
    sys.exit(1)

caps_files = sorted(glob.glob(os.path.join(HERE, "build", "caps", "cap_*.png")))
caps = []
for idx, (t0, t1, txt) in enumerate(T.captions()):
    if idx < len(caps_files):
        caps.append((t0, t1, caps_files[idx]))

cw, ch = T.RES[0] // 2, T.RES[1] // 2
sheet = Image.new("RGB", (6 * cw, 3 * ch), (10, 10, 12))
font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 22)

for i, t in enumerate(times):
    im = Image.open(os.path.join(HERE, "renders", "contact", f"still_{i:02d}.png")).convert("RGBA")
    for t0, t1, cp in caps:
        if t0 <= t < t1:
            im = Image.alpha_composite(im, Image.open(cp).resize((cw, ch)).convert("RGBA"))
            break
    ImageDraw.Draw(im).text((12, 10), f"{i+1:02d}  {t:.2f}s (f{T.f(t)})", font=font, fill=(255, 220, 60, 255))
    sheet.paste(im.convert("RGB"), ((i % 6) * cw, (i // 6) * ch))

out = os.path.join(HERE, "renders", "contact_sheet.png")
sheet.save(out)
print("OK", out, sheet.size)
