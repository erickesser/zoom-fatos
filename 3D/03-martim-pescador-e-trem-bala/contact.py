"""contact.py - Contact Sheet: 18 stills em meia resolucao (540x960) + legenda, em grade 6x3. BELOW_NORMAL, 12 threads."""
import os, sys, subprocess, psutil
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T, captions
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
N = 18
times = T.contact_times()
COMPOR = "--compor" in sys.argv                    # so recompoe as sobreposicoes nos stills ja renderizados
if not COMPOR and not os.environ.get("ZF_AUTORIZADO"):
    vram = int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], text=True).split()[0])
    ram = psutil.virtual_memory().percent
    if ram > 80 or vram > 9600: sys.exit("acima do limite (RAM %.0f%%, VRAM %d MiB) - abortando" % (ram, vram))
if not COMPOR:
    cmd = [BLENDER, "-b", os.path.join(HERE, "scene.blend"), "--threads", "12", "-P", os.path.join(HERE, "gpu.py"),
           "-P", os.path.join(HERE, "bl_stills.py"), "--", ",".join("%.3f" % t for t in times)]
    r = subprocess.run(cmd, creationflags=0x00004000, capture_output=True, text=True)
    print(r.stdout[-800:]);
    if r.returncode: print(r.stderr[-2000:]); sys.exit(1)
caps = captions.make(); nums = captions.numbers()
marca = Image.open(captions.logo()).resize((T.RES[0] // 2, T.RES[1] // 2), Image.LANCZOS).convert("RGBA")
cw, ch = T.RES[0] // 2, T.RES[1] // 2
sheet = Image.new("RGB", (6 * cw, 3 * ch + 0), (10, 10, 12)); f = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 20)
for i, t in enumerate(times):
    im = Image.open(os.path.join(HERE, "renders", "contact", "still_%02d.png" % i)).convert("RGBA")
    for t0, t1, p in caps:
        if t0 <= t < t1:
            im = Image.alpha_composite(im, Image.open(p).resize((cw, ch)).convert("RGBA")); break
    for t0, t1, p in nums:
        if t0 <= t < t1: im = Image.alpha_composite(im, Image.open(p).resize((cw, ch)).convert('RGBA'))
    im = Image.alpha_composite(im, marca)
    d = ImageDraw.Draw(im); d.text((10, 8), "%02d  %.1fs" % (i + 1, t), font=f, fill=(255, 255, 0, 255))
    sheet.paste(im.convert("RGB"), ((i % 6) * cw, (i // 6) * ch))
out = os.path.join(HERE, "renders", "contact_sheet.png"); sheet.save(out); print("OK", out, sheet.size)
