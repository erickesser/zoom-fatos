"""Fonte unica da verdade - Short "O Misterio do Aco de Damasco (Wootz)". Tempos do audio REAL (1,2x, pedido do guia)."""
import json, os, math, re, difflib, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
RES = (1080, 1920)
_a = json.load(open(os.path.join(HERE, "build", "audio_tempos.json")))
LINES = [tuple(x) for x in _a["linhas"]]          # 6 falas = cenas 1-6 (a 7 e a cartela)
DURATION = _a["total"] + 0.12
TOTAL_FRAMES = int(math.ceil(DURATION * FPS))
WHISPER = json.load(open(os.path.join(HERE, "build", "words.json"), encoding="utf8"))
def f(t): return int(round(t * FPS)) + 1


def _norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9%]", "", s)


def official_words():
    """Palavras com a grafia de legenda.txt e os tempos do Whisper."""
    txt = open(os.path.join(HERE, "legenda.txt"), encoding="utf8").read()
    off = [w for w in re.split(r"[ \n\r\t]+", txt) if w]
    a = [_norm(w) for w in off]; b = [_norm(w["word"]) for w in WHISPER]
    times = [None] * len(off)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if i2 == i1: continue
        if tag == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)): times[i] = (WHISPER[j]["start"], WHISPER[j]["end"])
        else:
            t0 = WHISPER[j1]["start"] if j1 < len(WHISPER) else DURATION - 0.3
            t1 = WHISPER[j2 - 1]["end"] if j2 > j1 else t0 + 0.2
            step = (t1 - t0) / (i2 - i1)
            for k, i in enumerate(range(i1, i2)): times[i] = (t0 + k * step, t0 + (k + 1) * step)
    return [{"word": w, "start": t[0], "end": t[1]} for w, t in zip(off, times)]


WORDS = official_words()
def at(prefix, after=0.0):
    p = _norm(prefix)
    for w in WORDS:
        if w["start"] >= after - 1e-6 and _norm(w["word"]).startswith(p): return w["start"]
    raise KeyError(prefix)


S = [l[0] for l in LINES]
CUT = [0.0] + [round(s - 0.08, 3) for s in S[1:]] + [DURATION]
CENAS = ["Cena_01_Lamina", "Cena_02_Flexao", "Cena_03_Nanotubos", "Cena_04_Cadinho", "Cena_05_Resfriamento", "Cena_06_Comparativo"]
CENA7 = "Cena_07_Encerramento"
XS = [i * 100.0 for i in range(6)]
X1, X2, X3, X4, X5, X6 = XS
XM = 250.0                                        # mundo microscopico da cena 3

# eventos
C1B = at("ninguem") - 0.12                        # macro das ondas
C1C = at("era", C1B) - 0.1                        # revela a espada
C2B = at("combinavam") - 0.1                      # plano da flexao
FLEX0 = at("opostos") - 0.1
FLEXP = at("alta") + 0.15                         # pico da curva
FLEX1 = CUT[2] - 0.12                             # voltou intacta
C3B = at("microscopio") - 0.1                     # mergulho
MICRO = at("dentro", CUT[2]) - 0.3                # ja dentro do metal
TUBO = at("parecidas") - 0.1                      # close no nanotubo
C4B = at("cheio") - 0.1
CAIR = at("minerio", CUT[3]) - 0.25               # fragmentos caem
IMPUREZA = at("impurezas") - 0.1
C5B = at("sem", CUT[4]) - 0.12
SOME = at("tecnica") - 0.1                        # filamentos apagam
CAMADAS = at("dobram") - 0.25
WOOTZ = at("mas", CUT[5]) - 0.1                   # destaque no Wootz


def orb(x, ang, r, z):
    a = math.radians(ang); return (x + r * math.cos(a), r * math.sin(a), z)


# Camera: (inicio, fim, [(t, pos, alvo, lente, fstop)]) - corte seco entre segmentos, Bezier dentro
SEGS = [
    (0.0, C1B, [(0.0, orb(X1, -101, 8.4, 0.9), (X1 + 0.0, 0, 0.2), 70, 2.2), (C1B, orb(X1, -86, 7.4, 0.45), (X1, 0, 0.1), 70, 2.2)]),
    (C1B, C1C, [(C1B, (X1 - 0.95, -4.3, -0.75), (X1 - 0.22, 0, -0.45), 85, 2.0), (C1C, (X1 + 0.55, -4.0, 0.85), (X1 + 0.28, 0, 0.65), 85, 2.0)]),
    (C1C, CUT[1], [(C1C, orb(X1, -76, 13.2, -0.9), (X1 - 0.1, 0, -0.55), 70, 2.8), (CUT[1], orb(X1, -82, 12.4, -0.6), (X1 - 0.1, 0, -0.5), 70, 2.8)]),
    (CUT[1], C2B, [(CUT[1], (X2 - 2.0, -3.5, -1.5), (X2 - 0.4, 0, -1.15), 85, 2.2), (C2B, (X2 - 0.95, -3.9, 0.85), (X2 + 0.2, 0, 0.85), 85, 2.2)]),
    (C2B, CUT[2], [(C2B, orb(X2, -122, 13.4, 0.4), (X2, 0.0, -0.55), 75, 3.2), (FLEXP, orb(X2, -132, 12.8, 0.0), (X2, 0.3, -0.6), 75, 3.2),
                   (CUT[2], orb(X2, -115, 12.4, -0.1), (X2, 0.05, -0.5), 75, 3.2)]),
    (CUT[2], C3B, [(CUT[2], (X3 + 1.4, -6.6, 2.0), (X3, 0, 0.1), 70, 2.2), (C3B, (X3 + 0.8, -5.0, 1.4), (X3, 0, 0.05), 70, 2.2)]),
    (C3B, MICRO, [(C3B, (X3 + 0.8, -4.6, 1.25), (X3, 0, 0.0), 70, 2.0), ((C3B + MICRO) / 2, (X3 + 0.35, -2.2, 0.55), (X3, 0, 0.0), 70, 1.8),
                  (MICRO, (X3 + 0.03, -0.36, 0.07), (X3, 0, 0.0), 70, 1.6)]),
    (MICRO, TUBO, [(MICRO, (XM + 0.9, -12.5, 1.4), (XM, 0, 0), 45, 1.4), (TUBO, (XM - 0.7, -7.4, 0.35), (XM, 0, 0.05), 45, 1.4)]),
    (TUBO, CUT[3], [(TUBO, (XM - 2.1, -5.1, -0.9), (XM + 0.05, -1.2, 0.05), 65, 1.4), (CUT[3], (XM + 0.9, -4.9, 0.7), (XM + 0.05, -1.2, 0.1), 65, 1.4)]),
    (CUT[3], C4B, [(CUT[3], orb(X4, -104, 11.8, 8.2), (X4, 0, 0.05), 60, 3.2), (C4B, orb(X4, -88, 10.2, 7.2), (X4, 0, 0.2), 60, 3.2)]),
    (C4B, CUT[4], [(C4B, orb(X4, -70, 7.2, 6.3), (X4, 0, 0.45), 70, 2.4), (CUT[4], orb(X4, -95, 6.4, 5.6), (X4, 0, 0.45), 70, 2.4)]),
    (CUT[4], C5B, [(CUT[4], orb(X5, -84, 11.6, 7.4), (X5, 0, 0.35), 60, 3.0), (C5B, orb(X5, -96, 13.0, 8.0), (X5, 0, 0.45), 60, 3.0)]),
    (C5B, CUT[5], [(C5B, orb(X5, -116, 12.0, 4.4), (X5, 0, 0.85), 60, 2.8), (CUT[5], orb(X5, -100, 16.5, 6.6), (X5, 0, 0.9), 60, 2.8)]),
    (CUT[5], WOOTZ, [(CUT[5], (X6 + 0.0, -16.8, 2.2), (X6, 0, -0.15), 70, 4.0), (WOOTZ, (X6, -15.0, 1.5), (X6, 0, -0.15), 70, 4.0)]),
    (WOOTZ, DURATION, [(WOOTZ, (X6 + 0.0, -15.0, 1.5), (X6, 0, -0.15), 70, 4.0), (DURATION, (X6 + 0.45, -13.7, 1.2), (X6 + 0.35, 0, -0.1), 70, 3.2)]),
]


def captions(n=3):
    out, cur = [], []
    for w in WORDS:
        if cur and len(" ".join(x["word"] for x in cur + [w])) > 19:
            out.append(cur); cur = []
        cur.append(w)
        txt = " ".join(x["word"] for x in cur)
        if len(cur) == n or len(txt) >= 17 or w["word"][-1:] in ".?!,:":
            out.append(cur); cur = []
    if cur: out.append(cur)
    res = []
    for i, b in enumerate(out):
        t0 = 0.0 if i == 0 else b[0]["start"]; t1 = out[i + 1][0]["start"] if i + 1 < len(out) else DURATION
        res.append((t0, t1, " ".join(x["word"] for x in b)))
    return res


NUMEROS = []                                      # tela 100% clean


def contact_times():
    """18 stills."""
    v = [0.0, C1B + 0.9, C1C + 0.9,
         CUT[1] + 1.8, C2B + 0.5, FLEXP,
         CUT[2] + 1.0, MICRO - 0.45, MICRO + 1.4,
         TUBO + 0.9, CUT[3] + 1.6, IMPUREZA + 1.4,
         CUT[4] + 1.0, C5B + 1.2, CUT[5] - 0.35,
         CUT[5] + 1.0, CAMADAS + 1.6, DURATION - 0.4]
    return [round(x, 3) for x in v]
