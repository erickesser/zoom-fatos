"""encode.py - compoe a legenda (a logo ja vem do Compositor do Blender) sobre os frames e envia direto ao FFmpeg (12 threads, BELOW_NORMAL).
  python encode.py           -> MP4 final, a partir de renders/full (precisa dos frames todos)
  python encode.py --teste   -> animatic de conferencia com os 18 stills do contact sheet parados (NAO e o video final)"""
import os, sys, subprocess
import psutil
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T, captions, encerramento
psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
TESTE = "--teste" in sys.argv
SOM = os.path.join(HERE, "build", "sound.wav")
SAIDA = os.path.join(HERE, "build", "animatic_teste.mp4") if TESTE else os.path.join(HERE, "Um_Freio_para_o_Atomo.mp4" if os.path.exists(encerramento.VOZ) else "Um_Freio_para_o_Atomo_SEM_VOZ_FINAL.mp4")
FULL = os.path.join(HERE, "renders", "full")

assert os.path.exists(SOM), "rode sound.py antes"
if not TESTE:
    falta = [f for f in range(1, T.TOTAL_FRAMES + 1) if not os.path.exists(os.path.join(FULL, "f_%04d.png" % f))]
    if falta: sys.exit("faltam %d frames em renders/full (o primeiro e o %d)" % (len(falta), falta[0]))

abrir = lambda p: Image.open(p).convert("RGBA")
caps = [(a, b, abrir(p)) for a, b, p in captions.make()]
nums = [(a, b, abrir(p)) for a, b, p in captions.numbers()]

if TESTE:
    tempos = T.contact_times()
    stills = [abrir(os.path.join(HERE, "renders", "contact", "still_%02d.png" % i)).resize(T.RES, Image.LANCZOS) for i in range(len(tempos))]
    aviso = Image.new("RGBA", T.RES, (0, 0, 0, 0))
    ft = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 34); txt = "PRÉVIA: quadros parados, sem animação"
    d = ImageDraw.Draw(aviso); d.text(((T.RES[0] - d.textlength(txt, font=ft)) / 2, 1470), txt, font=ft, fill=(255, 210, 90, 255))
    stills = [Image.alpha_composite(s, aviso) for s in stills]


def base(f, t):
    if not TESTE: return abrir(os.path.join(FULL, "f_%04d.png" % f))
    return stills[max([i for i, x in enumerate(tempos) if x <= t + 0.05] or [0])]


cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-threads", "12",
       "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % T.RES, "-framerate", str(T.FPS), "-i", "-",
       "-i", SOM, "-c:v", "libx264", "-profile:v", "high", "-crf", "17", "-pix_fmt", "yuv420p", "-threads", "12",
       "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", "-shortest", SAIDA]
ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, creationflags=0x00004000)
for f in range(1, T.TOTAL_FRAMES + 1):
    t = (f - 1) / T.FPS; im = base(f, t)
    for a, b, o in caps:
        if a <= t < b:
            im = Image.alpha_composite(im, o); break
    for a, b, o in nums:
        if a <= t < b: im = Image.alpha_composite(im, o)
    ff.stdin.write(im.convert("RGB").tobytes())
for im in encerramento.quadros():                      # cartela: logo + "Voce ja sabia disso?"
    ff.stdin.write(im.tobytes())
ff.stdin.close()
if ff.wait(): sys.exit("ffmpeg falhou")
print("OK", SAIDA)
