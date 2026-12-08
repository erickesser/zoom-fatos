"""encode.py - Compoe renders/full + legendas + fade out 0.3s + Cena 7 (logo 640px fade-in/scale + 'Voce ja sabia disso?')
e exporta MP4 1080x1920, 30 fps, H.264 CRF 17, AAC 320k (-threads 12, BELOW_NORMAL)."""
import glob
import json
import os
import subprocess
import sys
import psutil
from PIL import Image, ImageDraw, ImageFilter, ImageFont

psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import timeline as T

FFMPEG = r"CAMINHO_LOCAL"
BELOW_NORMAL = 0x00004000
FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"

SOM = os.path.join(HERE, "build", "sound.wav")
SAIDA = os.path.join(HERE, "Aco_de_Damasco_Wootz_Antigravity.mp4")
FULL = os.path.join(HERE, "renders", "full")
LOGO_PATH = os.path.join(HERE, "assets", "logo.png")

assert os.path.exists(SOM), "Rode sound.py antes."
falta = [f for f in range(1, T.TOTAL_FRAMES + 1) if not os.path.exists(os.path.join(FULL, f"f_{f:04d}.png"))]
if falta:
    sys.exit(f"Faltam {len(falta)} frames em renders/full (primeiro: {falta[0]})")

caps_files = sorted(glob.glob(os.path.join(HERE, "build", "caps", "cap_*.png")))
caps = []
for idx, (t0, t1, _txt) in enumerate(T.captions()):
    if idx < len(caps_files):
        caps.append((t0, t1, Image.open(caps_files[idx]).convert("RGBA")))

fim_meta = json.load(open(os.path.join(HERE, "build", "fim_tempo.json"), encoding="utf-8"))
OUTRO_DUR = round(max(2.8, fim_meta["duration_s"] + 1.15), 3)
OUTRO_FRAMES = int(round(OUTRO_DUR * T.FPS))

W, H = T.RES
BG_DARK = Image.new("RGB", (W, H), (5, 7, 11))

# Preparar elementos da Cena 7 para fade-in + scale suave
mark_raw = Image.open(LOGO_PATH).convert("RGBA")
bbox = mark_raw.getbbox()
if bbox:
    mark_raw = mark_raw.crop(bbox)
base_w = 640
base_h = round(mark_raw.height * base_w / mark_raw.width)

ft = ImageFont.truetype(FONT_BOLD, 76)
pergunta = "Você já sabia disso?"
txt_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(txt_layer)
tw = d.textlength(pergunta, font=ft)
tx = (W - tw) / 2
ty = 620 + base_h + 150
sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(sh).text((tx, ty + 4), pergunta, font=ft, fill=(0, 0, 0, 210))
txt_layer = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)), txt_layer)
ImageDraw.Draw(txt_layer).text((tx, ty), pergunta, font=ft, fill=(245, 247, 250, 255))

cmd = [
    FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
    "-threads", "12",
    "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-framerate", str(T.FPS), "-i", "-",
    "-i", SOM,
    "-c:v", "libx264", "-profile:v", "high", "-crf", "17", "-pix_fmt", "yuv420p",
    "-threads", "12",
    "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", "-shortest",
    SAIDA,
]
ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, creationflags=BELOW_NORMAL)

fade_out_frames = 9  # 0.3s fade out no fim da Cena 6
for f in range(1, T.TOTAL_FRAMES + 1):
    t = (f - 1) / T.FPS
    im = Image.open(os.path.join(FULL, f"f_{f:04d}.png")).convert("RGBA")
    for a, b, o in caps:
        if a <= t < b:
            im = Image.alpha_composite(im, o)
            break
    rgb = im.convert("RGB")
    rem = T.TOTAL_FRAMES - f
    if rem < fade_out_frames:
        alpha = (fade_out_frames - 1 - rem) / fade_out_frames
        rgb = Image.blend(rgb, BG_DARK, alpha)
    ff.stdin.write(rgb.tobytes())

# Cena 7: logo centralizada (fade-in + scale 0.92 -> 1.00) + "Voce ja sabia disso?"
for i in range(OUTRO_FRAMES):
    t7 = i / T.FPS
    u = min(1.0, t7 / 0.45)
    ease = 1.0 - (1.0 - u) ** 3
    sc_fac = 0.92 + 0.08 * ease
    lw = max(1, int(round(base_w * sc_fac)))
    lh = max(1, int(round(base_h * sc_fac)))
    mk = mark_raw.resize((lw, lh), Image.LANCZOS)
    if ease < 1.0:
        mk.putalpha(mk.getchannel("A").point(lambda v: int(v * ease)))

    frame = BG_DARK.convert("RGBA")
    lx = (W - lw) // 2
    ly = 620 + (base_h - lh) // 2
    frame.alpha_composite(mk, (lx, ly))

    u_txt = min(1.0, max(0.0, (t7 - 0.15) / 0.35))
    if u_txt > 0.0:
        tl = txt_layer.copy()
        if u_txt < 1.0:
            tl.putalpha(tl.getchannel("A").point(lambda v: int(v * u_txt)))
        frame = Image.alpha_composite(frame, tl)

    ff.stdin.write(frame.convert("RGB").tobytes())

ff.stdin.close()
if ff.wait():
    sys.exit("FFmpeg falhou no encode final")
print("OK", SAIDA)
