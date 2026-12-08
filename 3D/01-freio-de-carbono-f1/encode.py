"""encode.py - compoe a legenda nos frames (PIL) e gera o MP4 final via FFmpeg (12 threads, BELOW_NORMAL)."""
import os, sys, subprocess
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T, captions
caps = captions.make(); src = os.path.join(HERE, "renders", "full"); dst = os.path.join(HERE, "renders", "final"); os.makedirs(dst, exist_ok=True)
from PIL import ImageDraw, ImageFont, ImageFilter
# identificacao do canal (texto minimalista, sem caixa), fora dos 180 px superiores da zona segura
FT = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 46)
mark = Image.new("RGBA", T.RES, (0, 0, 0, 0)); txt = "ZOOM FATOS"; tw = ImageDraw.Draw(mark).textlength(txt, font=FT) + 9 * len(txt)
x = (T.RES[0] - tw) / 2; y = 205
sh = Image.new("RGBA", T.RES, (0, 0, 0, 0)); d2 = ImageDraw.Draw(sh); d1 = ImageDraw.Draw(mark)
for ch in txt:
    d2.text((x, y + 3), ch, font=FT, fill=(0, 0, 0, 190)); d1.text((x, y), ch, font=FT, fill=(245, 247, 250, 235)); x += d1.textlength(ch, font=FT) + 9
mark = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)), mark)
cache = {}
for f in range(1, T.TOTAL_FRAMES + 1):
    t = (f - 1) / T.FPS; im = Image.alpha_composite(Image.open(os.path.join(src, "f_%04d.png" % f)).convert("RGBA"), mark)
    for a, b, p in caps:
        if a <= t < b:
            im = Image.alpha_composite(im, cache.setdefault(p, Image.open(p).convert("RGBA"))); break
    im.convert("RGB").save(os.path.join(dst, "f_%04d.png" % f))
out = os.path.join(HERE, "Freio_de_Carbono_F1.mp4")
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-threads", "12", "-framerate", "30", "-i", os.path.join(dst, "f_%04d.png"),
                "-i", os.path.join(HERE, "build", "sound.wav"), "-c:v", "libx264", "-profile:v", "high", "-crf", "17", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", "-shortest", out], check=True, creationflags=0x00004000)
print("OK", out)
