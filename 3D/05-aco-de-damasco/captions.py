"""Gera PNGs transparentes da legenda (blocos de 3 palavras). Segoe UI Bold, #F5F7FA, sombra suave, margem lateral >= 120 px."""
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
W, H = T.RES
OUT = os.path.join(HERE, "build", "caps"); os.makedirs(OUT, exist_ok=True)
LOGO_W, LOGO_Y, LOGO_OPACIDADE = 230, 185, 0.82
FONT = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 72)


def make():
    res = []
    for i, (t0, t1, txt) in enumerate(T.captions()):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        w = d.textlength(txt, font=FONT); x = (W - w) / 2; y = 1370
        assert w <= W - 2 * 160, ("legenda larga demais", txt, w)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x, y + 4), txt, font=FONT, fill=(0, 0, 0, 235), stroke_width=5, stroke_fill=(0, 0, 0, 200)); sh = sh.filter(ImageFilter.GaussianBlur(9))
        im = Image.alpha_composite(sh, im); ImageDraw.Draw(im).text((x, y), txt, font=FONT, fill=(245, 247, 250, 255))
        p = os.path.join(OUT, "cap_%03d.png" % i); im.save(p); res.append((t0, t1, p))
    return res


def logo():
    """Marca do canal, pequena e discreta, no topo e centralizada, durante o video inteiro."""
    mark = Image.open(os.path.join(HERE, "assets", "logo.png")).convert("RGBA")
    mark = mark.crop(mark.getbbox())
    mark = mark.resize((LOGO_W, round(mark.height * LOGO_W / mark.width)), Image.LANCZOS)
    mark.putalpha(mark.getchannel("A").point(lambda v: int(v * LOGO_OPACIDADE)))
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); im.alpha_composite(mark, ((W - LOGO_W) // 2, LOGO_Y))
    p = os.path.join(OUT, "logo.png"); im.save(p); return p


def numbers():
    """Dados minimalistas (sem caixa) no topo da zona segura."""
    big = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 150); small = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 52)
    res = []
    for i, (t0, t1, txt) in enumerate(T.NUMEROS):
        num, label = txt.split(" ", 1)
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
        for s, ft, y in ((num, big, 360), (label, small, 545)):
            x = (W - d.textlength(s, font=ft)) / 2; ds.text((x, y + 4), s, font=ft, fill=(0, 0, 0, 190)); d.text((x, y), s, font=ft, fill=(245, 247, 250, 255))
        p = os.path.join(OUT, "num_%d.png" % i); Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)), im).save(p); res.append((t0, t1, p))
    return res


if __name__ == "__main__":
    print(len(make()), "legendas")
