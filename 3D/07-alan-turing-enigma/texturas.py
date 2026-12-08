"""Gera as texturas de epoca (papel, desenhos tecnicos, regua, fita cifrada, die do chip) em assets/tex. Desenhos originais."""
import os, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "assets", "tex"); os.makedirs(OUT, exist_ok=True)
random.seed(1940); rng = np.random.default_rng(1940)
WF = r"C:\Windows\Fonts"
def fonte(nomes, s):
    for n in nomes:
        p = os.path.join(WF, n)
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.truetype(os.path.join(WF, "arial.ttf"), s)
MAO = lambda s: fonte(["Inkfree.ttf", "segoepr.ttf"], s)
MAQ = lambda s: fonte(["cour.ttf"], s)
MAQB = lambda s: fonte(["courbd.ttf"], s)
TINTA = (38, 30, 28, 235); LAPIS = (70, 66, 66, 200); VERM = (130, 34, 26, 190)


def ruido(w, h, escala):
    a = rng.random((max(2, h // escala), max(2, w // escala)))
    return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255


def papel(w, h, base=(212, 192, 150)):
    n = ruido(w, h, 220) * 0.55 + ruido(w, h, 40) * 0.25 + ruido(w, h, 3) * 0.20
    a = np.array(base, np.float32)[None, None, :] * (0.84 + 0.30 * n[..., None])
    yy, xx = np.mgrid[0:h, 0:w]
    borda = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / (0.09 * w)
    a *= (0.72 + 0.28 * np.clip(borda, 0, 1))[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(int(w * h / 900)):                      # fibras
        x, y = random.uniform(0, w), random.uniform(0, h); an = random.uniform(0, math.pi); L = random.uniform(4, 16)
        d.line((x, y, x + L * math.cos(an), y + L * math.sin(an)), fill=(110, 84, 50, random.randint(20, 60)), width=1)
    for _ in range(14):                                    # manchas de idade
        x, y, r = random.uniform(0, w), random.uniform(0, h), random.uniform(6, 60)
        m = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(m).ellipse((x - r, y - r, x + r, y + r), fill=(130, 90, 40, 30))
        im.alpha_composite(m.filter(ImageFilter.GaussianBlur(r / 3)))
    return im


def circ(d, x, y, r, cor=TINTA, w=3):
    d.ellipse((x - r, y - r, x + r, y + r), outline=cor, width=w)


def tambor(d, cx, cy, R, rotulo):
    circ(d, cx, cy, R, w=4); circ(d, cx, cy, R * 0.82, w=2); circ(d, cx, cy, R * 0.45, w=3); circ(d, cx, cy, R * 0.08, w=3)
    f = MAQ(max(12, int(R * 0.12)))
    for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        a = 2 * math.pi * i / 26 - math.pi / 2
        d.text((cx + R * 0.91 * math.cos(a), cy + R * 0.91 * math.sin(a)), ch, font=f, fill=TINTA, anchor="mm")
        x, y = cx + R * 0.74 * math.cos(a), cy + R * 0.74 * math.sin(a); circ(d, x, y, R * 0.025, w=2)
        b = a + random.choice((1.9, 2.6, 3.4, -2.2))
        d.line((x, y, cx + R * 0.46 * math.cos(b), cy + R * 0.46 * math.sin(b)), fill=LAPIS, width=1)
    d.line((cx - R * 1.15, cy, cx + R * 1.15, cy), fill=LAPIS, width=1); d.line((cx, cy - R * 1.15, cx, cy + R * 1.15), fill=LAPIS, width=1)
    d.text((cx, cy + R * 1.18), rotulo, font=MAO(int(R * 0.16)), fill=TINTA, anchor="mm")


def carimbo(im, txt, x, y, ang):
    f = fonte(["courbd.ttf"], 54); L = int(ImageDraw.Draw(im).textlength(txt, font=f)) + 50
    s = Image.new("RGBA", (L, 100), (0, 0, 0, 0)); d = ImageDraw.Draw(s)
    d.rectangle((3, 3, L - 4, 96), outline=VERM, width=6); d.text((L / 2, 50), txt, font=f, fill=VERM, anchor="mm")
    m = (ruido(L, 100, 4) * 0.7 + 0.55).clip(0, 1)
    s.putalpha(Image.fromarray((np.asarray(s.getchannel("A"), np.float32) * m).astype(np.uint8)))
    s = s.rotate(ang, expand=True, resample=Image.BICUBIC); im.alpha_composite(s, (x, y))


def engrossar(base, tracos):
    """Engrossa so a tinta (sem escurecer as fibras do papel)."""
    base.alpha_composite(tracos.filter(ImageFilter.MaxFilter(3))); return base


def folha_principal():
    W, H = 1800, 2200; im = papel(W, H); base = im; im = Image.new("RGBA", base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((W / 2, 130), "ESQUEMA DE TESTE AUTOMÁTICO", font=MAQB(66), fill=TINTA, anchor="mm")
    d.line((250, 185, W - 250, 185), fill=TINTA, width=3)
    tambor(d, 480, 620, 300, "tambor rápido"); tambor(d, 1320, 620, 300, "tambor médio"); tambor(d, 900, 1330, 330, "tambor lento")
    for p, q in (((780, 620), (1020, 620)), ((480, 975), (620, 1230)), ((1320, 975), (1180, 1230))):
        d.line((*p, *q), fill=TINTA, width=3); circ(d, *p, 12); circ(d, *q, 12)
    for k in range(9):                                      # barramento de cabos
        y = 1800 + k * 24
        d.line((180, y, 700 + k * 22, y), fill=LAPIS, width=2); d.line((700 + k * 22, y, 700 + k * 22, 2060), fill=LAPIS, width=2); circ(d, 180, y, 6, LAPIS, 2)
    for i, s in enumerate(("26 x 26 x 26 = 17 576 posições", "se  A → P  então  P → A", "contradição → descartar", "parada → anotar a chave")):
        d.text((1030, 1790 + i * 78), s, font=MAO(48), fill=TINTA)
    d.ellipse((1000, 1990, 1560, 2110), outline=VERM, width=4)
    carimbo(im, "MOST SECRET", 1180, 215, -9)
    return engrossar(base, im)


def folha_logica():
    W, H = 1400, 1800; im = papel(W, H, (205, 186, 146)); base = im; im = Image.new("RGBA", base.size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((90, 80), "diagrama do 'menu' — pista: WETTER", font=MAO(52), fill=TINTA)
    pts = [(300, 380), (700, 300), (1100, 430), (1050, 850), (640, 760), (280, 900), (480, 1250), (940, 1280)]
    for i, (a, b) in enumerate(((0, 1), (1, 2), (2, 3), (3, 4), (4, 0), (4, 5), (5, 6), (6, 7), (7, 3), (1, 4))):
        p, q = pts[a], pts[b]; d.line((*p, *q), fill=TINTA, width=3); d.text(((p[0] + q[0]) / 2 + 8, (p[1] + q[1]) / 2), str(i + 1), font=MAO(38), fill=LAPIS)
    for ch, (x, y) in zip("WETRVHSA", pts):
        d.ellipse((x - 52, y - 52, x + 52, y + 52), fill=(210, 190, 150, 255), outline=TINTA, width=4); d.text((x, y), ch, font=MAQB(56), fill=TINTA, anchor="mm")
    for i, s in enumerate(("26! / (6! · 10! · 2¹⁰) = 150 738 274 937 250", "60 ordens × 17 576 × 150 738 274 937 250", "≈ 1,59 × 10²⁰")):
        d.text((90, 1450 + i * 82), s, font=MAO(46), fill=TINTA)
    return engrossar(base, im)


def folha_notas():
    W, H = 1200, 1600; im = papel(W, H, (218, 200, 162)); d = ImageDraw.Draw(im, "RGBA")
    for y in range(170, H - 80, 66): d.line((70, y, W - 70, y), fill=(90, 100, 120, 70), width=2)
    random.seed(5)
    for k in range(18):
        s = "  ".join("".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(5)) for _ in range(4))
        d.text((100, 118 + k * 66), s, font=MAO(42), fill=TINTA if k % 5 else VERM)
    return im


def regua():
    W, H = 2400, 200; n = ruido(W, H, 3) * 0.15 + ruido(W, H, 60) * 0.85
    a = np.array((176, 140, 74), np.float32) * (0.85 + 0.3 * n[..., None])
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8)).convert("RGBA"); d = ImageDraw.Draw(im)
    for i in range(0, 231):
        x = 50 + i * 10; L = 70 if i % 10 == 0 else (50 if i % 5 == 0 else 32)
        d.line((x, 0, x, L), fill=(45, 32, 14, 255), width=3)
        if i % 10 == 0: d.text((x, 108), str(i // 10), font=fonte(["times.ttf"], 46), fill=(45, 32, 14, 255), anchor="mm")
    return im


def fita():
    """Fita de telegrama: texto cifrado e, a lapis, a pista (crib) WETTER."""
    W, H = 3000, 360; im = papel(W, H, (222, 204, 166)); d = ImageDraw.Draw(im, "RGBA")
    random.seed(7); f = MAQB(90)
    s = " ".join("".join(random.choice("ABCDFGHIJKLMNOPQSUVXYZ") for _ in range(5)) for _ in range(9))
    s = s[:20] + "QFZWRB" + s[26:]
    d.text((W / 2, 130), s, font=f, fill=(30, 24, 22, 245), anchor="mm")
    x0 = W / 2 - d.textlength(s, font=f) / 2; cw = d.textlength("A", font=f)
    for i, ch in enumerate("WETTER"):
        d.text((x0 + cw * (20 + i) + cw / 2, 255), ch, font=MAO(84), fill=(110, 30, 22, 235), anchor="mm")
    d.rectangle((x0 + cw * 20 - 6, 66, x0 + cw * 26 + 6, 318), outline=VERM, width=5)
    for x in range(20, W, 74): circ(d, x, 22, 7, (90, 70, 40, 160), 3); circ(d, x, H - 22, 7, (90, 70, 40, 160), 3)
    return im


def die():
    """Mapa do die: cor (ouro/cobre sobre silicio) e mascara metalica."""
    W = 2048; im = Image.new("RGB", (W, W), (14, 17, 26)); d = ImageDraw.Draw(im); random.seed(21)
    ouro = [(212, 165, 80), (184, 115, 51), (160, 130, 90), (90, 105, 140)]
    for gx in range(4):
        for gy in range(4):
            x0, y0 = 150 + gx * 440, 150 + gy * 440; x1, y1 = x0 + 400, y0 + 400; tipo = random.randint(0, 2); c = random.choice(ouro)
            d.rectangle((x0, y0, x1, y1), outline=c, width=5)
            if tipo == 0:
                for y in range(y0 + 14, y1 - 10, 12):
                    x = x0 + 12
                    while x < x1 - 20:
                        L = random.randint(10, 70); d.line((x, y, min(x1 - 12, x + L), y), fill=random.choice(ouro), width=5); x += L + random.randint(6, 18)
            elif tipo == 1:
                for x in range(x0 + 16, x1 - 12, 22):
                    for y in range(y0 + 16, y1 - 12, 22): d.rectangle((x, y, x + 14, y + 14), fill=c if random.random() > 0.25 else (60, 70, 95))
            else:
                for k in range(30):
                    x, y = random.randint(x0 + 20, x1 - 20), random.randint(y0 + 20, y1 - 20)
                    x2 = random.randint(x0 + 20, x1 - 20); d.line((x, y, x2, y), fill=c, width=6); d.line((x2, y, x2, random.randint(y0 + 20, y1 - 20)), fill=c, width=6)
    for k in range(1, 4):
        p = 130 + k * 440
        for o in range(-14, 18, 7): d.line((p + o, 60, p + o, W - 60), fill=(212, 165, 80), width=3); d.line((60, p + o, W - 60, p + o), fill=(184, 115, 51), width=3)
    for i in range(44):
        x = 130 + i * 41
        for a, b in ((x, 40), (x, W - 68), (40, x), (W - 68, x)): d.rectangle((a, b, a + 26, b + 26), fill=(224, 180, 96))
    a = np.asarray(im, np.float32); m = Image.fromarray((np.clip((a[..., 0] - 40) / 120, 0, 1) * 255).astype(np.uint8))
    return im, m


for nome, fn in (("folha1", folha_principal), ("folha2", folha_logica), ("folha3", folha_notas), ("regua", regua), ("fita", fita)):
    im_ = fn().convert("RGB")
    im_.save(os.path.join(OUT, nome + ".png"))
c, m = die(); c.save(os.path.join(OUT, "die_cor.png")); m.save(os.path.join(OUT, "die_metal.png"))
print("OK", os.listdir(OUT))
