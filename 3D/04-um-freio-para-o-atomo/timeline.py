"""Fonte unica da verdade - Short "Um Freio para o Atomo" (barras de controle). Tempos do audio REAL (1,2x)."""
import json, os, math, re, difflib, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
RES = (1080, 1920)
_a = json.load(open(os.path.join(HERE, "build", "audio_tempos.json")))
LINES = [tuple(x) for x in _a["linhas"]]          # 7 falas = 7 cenas
DURATION = _a["total"]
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
# limites das 7 cenas (corte seco um pouco antes de cada fala)
CUT = [0.0] + [round(s - 0.08, 3) for s in S[1:]] + [DURATION]
CENAS = ["Cena_01_Freio", "Cena_02_Fissao", "Cena_03_Cadeia", "Cena_04_Boro", "Cena_05_Desacelera", "Cena_06_Queda", "Cena_07_SemControle"]
XS = [i * 100.0 for i in range(7)]                # um set a cada 100 m

# eventos
NUM = at("num") - 0.1                             # C1: corte para o nucleo
HIT = at("divide", S[1])                          # C2: neutron atinge o nucleo
EMITE = at("solta") - 0.2
SEG2 = at("cada", S[1] + 2.0) - 0.1               # C2: segue um neutron ate outro atomo
HIT2 = at("dividir") + 0.1
RAIZ = at("reacao", S[2]) - 0.1                   # C3: primeira divisao
GER = [RAIZ, at("duas") - 0.25, at("quatro") - 0.2, at("oito") - 0.2, at("oito") + 0.12]   # 1,2,4,8,16
ENGOLEM = at("engolem") - 0.15                    # C4: macro nas absorcoes
DESCE = at("descem", S[4]) - 0.3                  # C5
DESACELERA = at("desacelera")
CAI = at("caem") - 0.05                           # C6: destravam
IMPACTO = CAI + 1.45
NUMEROS = []                                      # tela 100% clean


def absorcoes():
    """C4: instantes em que um neutron e engolido por uma barra (cena e som usam a mesma lista)."""
    out, t = [], CUT[3] + 0.12
    while t < CUT[4] - 0.1:
        out.append(round(t, 3)); t += 0.19 if t >= ENGOLEM else 0.24
    return out

# Camera: (inicio, fim, [(t, pos, alvo, lente, fstop)]) - corte seco entre segmentos, Bezier dentro
def orb(x, ang, r, z):
    a = math.radians(ang); return (x + r * math.cos(a), r * math.sin(a), z)


X1, X2, X3, X4, X5, X6, X7 = XS
SEGS = [
    (0.0, NUM, [(0.0, orb(X1, -104, 14.6, 2.9), (X1, 0, -0.35), 55, 2.8), (NUM, orb(X1, -88, 13.2, 2.3), (X1, 0, -0.35), 55, 2.8)]),
    (NUM, CUT[1], [(NUM, orb(X1, -78, 11.8, 2.8), (X1, 0, 0.6), 70, 2.8), (CUT[1], orb(X1, -92, 11.0, 2.2), (X1, 0, 0.4), 70, 2.8)]),
    (CUT[1], SEG2, [(CUT[1], (X2 + 0.3, -9.6, 0.5), (X2 - 0.25, 0, 0.05), 70, 2.8), (HIT, (X2, -8.6, 0.25), (X2, 0, 0.0), 70, 2.8),
                    (SEG2, (X2 - 0.2, -11.4, 0.1), (X2, 0, -0.1), 70, 2.8)]),
    (SEG2, CUT[2], [(SEG2, (X2 + 1.1, -8.4, -1.5), (X2 + 0.9, 0, -1.75), 70, 2.8), (HIT2, (X2 + 1.45, -8.2, -2.5), (X2 + 1.35, 0, -2.75), 70, 2.8),
                    (CUT[2], (X2 + 1.5, -10.0, -2.7), (X2 + 1.45, 0, -2.9), 70, 2.8)]),
    (CUT[2], CUT[3], [(CUT[2], (X3 + 0.5, -4.6, 2.9), (X3, 0, 2.5), 50, 3.2), (GER[1], (X3 + 0.35, -5.8, 2.4), (X3, 0, 2.05), 50, 3.2),
                      (GER[3], (X3 - 0.35, -8.4, 1.1), (X3, 0, 0.85), 50, 4.0), (CUT[3], (X3 - 0.55, -9.6, 0.45), (X3, 0, 0.3), 50, 4.0)]),
    (CUT[3], ENGOLEM, [(CUT[3], (X4 - 2.9, -4.9, 2.75), (X4 - 0.35, 0.2, -0.05), 50, 2.8), (ENGOLEM, (X4 - 0.9, -5.2, 2.35), (X4 + 0.15, 0.2, -0.05), 50, 2.8)]),
    (ENGOLEM, CUT[4], [(ENGOLEM, (X4 + 1.5, -4.3, 1.15), (X4 + 0.0, -0.55, 0.02), 70, 2.8), (CUT[4], (X4 + 0.4, -3.9, 0.7), (X4 + 0.0, -0.55, -0.02), 70, 2.8)]),
    (CUT[4], CUT[5], [(CUT[4], (X5 + 0.45, -7.8, 0.8), (X5, 0, 0.1), 55, 3.2), (CUT[5], (X5 - 0.25, -10.2, 1.2), (X5, 0, -0.05), 55, 3.2)]),
    (CUT[5], CUT[6], [(CUT[5], (X6 + 2.6, -8.8, 4.3), (X6, 0, 0.55), 50, 3.2), (CAI, (X6 + 1.5, -9.2, 3.7), (X6, 0, 0.45), 50, 3.2),
                      (CUT[6], (X6 + 0.5, -8.6, 3.0), (X6, 0, 0.05), 50, 3.2)]),
    (CUT[6], DURATION, [(CUT[6], (X7 - 1.7, -8.6, 3.3), (X7, 0, -0.1), 50, 3.2), (DURATION, (X7 + 0.2, -5.2, 2.0), (X7, 0, -0.25), 50, 3.2)]),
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


def contact_times():
    """18 stills: cobre as 7 cenas, os primeiros quadros depois de cortes e o clarao final."""
    v = [0.0, 2.2, NUM + 0.1,
         HIT - 0.3, HIT + 0.65, HIT2 + 0.35,
         CUT[2] + 0.9, GER[2] + 0.2, CUT[3] - 0.04,
         CUT[3] + 1.3, ENGOLEM + 1.0,
         CUT[4] + 0.2, CUT[5] - 0.35,
         CUT[5] + 0.8, CAI + 1.0, IMPACTO + 0.55,
         CUT[6] + 1.3, (TOTAL_FRAMES - 1) / FPS]
    return [round(x, 3) for x in v]
