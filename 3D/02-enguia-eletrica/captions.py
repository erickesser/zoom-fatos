"""Gera PNGs transparentes da legenda (blocos de 3 palavras). Segoe UI Bold, #F5F7FA, sombra suave, margem lateral >= 120 px."""
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
W, H = T.RES
OUT = os.path.join(HERE, "build", "caps"); os.makedirs(OUT, exist_ok=True)
FONT = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 72)


def make():
    res = []
    for i, (t0, t1, txt) in enumerate(T.captions()):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        w = d.textlength(txt, font=FONT); x = (W - w) / 2; y = 1370
        assert w <= W - 2 * 160, ("legenda larga demais", txt, w)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x, y + 4), txt, font=FONT, fill=(0, 0, 0, 200)); sh = sh.filter(ImageFilter.GaussianBlur(7))
        im = Image.alpha_composite(sh, im); ImageDraw.Draw(im).text((x, y), txt, font=FONT, fill=(245, 247, 250, 255))
        p = os.path.join(OUT, "cap_%03d.png" % i); im.save(p); res.append((t0, t1, p))
    return res


if __name__ == "__main__":
    print(len(make()), "legendas")
