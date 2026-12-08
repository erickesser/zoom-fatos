"""Fonte unica da verdade - Short "O Cabo Submarino Que Carrega 95% da Internet". Tempos do audio REAL (voz 1,2x - exigido pelo guia .md)."""
import json, os, math, re, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
RES = (1080, 1920)
_a = json.load(open(os.path.join(HERE, "build", "audio_tempos.json")))
LINES = [tuple(x) for x in _a["linhas"]]          # 6 falas = cenas 1-6 (a 7 e a cartela)
DURATION = _a["total"] + 0.12
TOTAL_FRAMES = int(math.ceil(DURATION * FPS))
WORDS = json.load(open(os.path.join(HERE, "build", "words.json"), encoding="utf8"))
def f(t): return int(round(t * FPS)) + 1
def _norm(s): return re.sub(r"[^a-z0-9%]", "", unicodedata.normalize("NFD", s.lower()))
def at(prefix, after=0.0):
    p = _norm(prefix)
    for w in WORDS:
        if w["start"] >= after - 1e-6 and _norm(w["word"]).startswith(p): return w["start"]
    raise KeyError(prefix)

S = [l[0] for l in LINES]
CUT = [0.0] + [round(s - 0.08, 3) for s in S[1:]] + [DURATION]
CENAS = ["Cena_01_CaboAbissal", "Cena_02_Dados95", "Cena_03_FibrasVidro", "Cena_04_Camadas", "Cena_05_Repetidores", "Cena_06_PulsosLuz"]
CENA7 = "Cena_07_Encerramento"
YS = [i * 200.0 for i in range(6)]               # cada cena em seu proprio "palco" (eixo Y)
Y1, Y2, Y3, Y4, Y5, Y6 = YS

# eventos (tempos reais das palavras)
C1B = CUT[0] + 3.4                                # corte de angulo na cena 1
C2B = at("95%") - 0.15                        # barras 95%
C3B = at("levam") - 0.1                           # pulsos de luz entram
C4B = at("pressao") - 0.2                         # foco no aco/cobre
C5B = at("amplificam") - 0.25                     # amplificacao
C6B = CUT[5] + 3.0

# Camera: (inicio, fim, [(t, pos, alvo, lente, fstop)]) - corte seco entre segmentos, Bezier dentro
SEGS = [
    (0.0, C1B,  [(0.0, (-7.0, Y1 - 1.9, 0.10), (-3.0, Y1 - 0.4, -0.30), 35, 2.8), (C1B, (0.0, Y1 - 1.7, 0.08), (4.0, Y1 + 0.2, -0.30), 35, 2.8)]),
    (C1B, CUT[1], [(C1B, (9.0, Y1 + 2.4, 0.55), (11.0, Y1 + 0.3, -0.25), 50, 2.8), (CUT[1], (12.5, Y1 + 1.6, 0.35), (14.0, Y1 + 0.4, -0.25), 50, 2.8)]),
    (CUT[1], C2B, [(CUT[1], (-1.2, Y2 - 15.5, 1.8), (0.0, Y2, 0.9), 50, 4.0), (C2B, (0.8, Y2 - 14.0, 1.4), (0.0, Y2, 0.9), 50, 4.0)]),
    (C2B, CUT[2], [(C2B, (0.0, Y2 - 11.0, -1.4), (0.0, Y2, -1.8), 50, 4.0), (CUT[2], (0.4, Y2 - 9.4, -1.5), (0.0, Y2, -1.8), 50, 4.0)]),
    (CUT[2], C3B, [(CUT[2], (-3.2, Y3 - 3.6, 0.9), (0.2, Y3, 0.0), 85, 2.8), (C3B, (-2.0, Y3 - 3.0, 0.5), (0.4, Y3, 0.0), 85, 2.8)]),
    (C3B, CUT[3], [(C3B, (-1.2, Y3 - 1.35, 0.25), (1.4, Y3, 0.0), 85, 2.0), (CUT[3], (1.4, Y3 - 1.1, 0.12), (3.0, Y3, 0.0), 85, 2.0)]),
    (CUT[3], C4B, [(CUT[3], (3.0, Y4 - 3.9, 2.8), (0.0, Y4, 0.9), 50, 4.0), (C4B, (2.4, Y4 - 3.4, 2.4), (0.0, Y4, 1.0), 50, 4.0)]),
    (C4B, CUT[4], [(C4B, (1.9, Y4 - 3.0, 1.9), (0.0, Y4, 1.1), 85, 2.8), (CUT[4], (-1.8, Y4 - 3.1, 1.7), (0.0, Y4, 1.1), 85, 2.8)]),
    (CUT[4], C5B, [(CUT[4], (-4.8, Y5 - 5.2, 1.7), (0.0, Y5, 0.0), 50, 2.8), (C5B, (-3.6, Y5 - 4.2, 1.3), (0.0, Y5, 0.0), 50, 2.8)]),
    (C5B, CUT[5], [(C5B, (-2.9, Y5 - 3.4, 1.1), (0.0, Y5, 0.1), 85, 2.8), (CUT[5], (-1.2, Y5 - 2.6, 0.7), (0.3, Y5, 0.1), 85, 2.8)]),
    (CUT[5], C6B, [(CUT[5], (-4.0, Y6 - 1.8, 0.35), (4.0, Y6, -0.25), 35, 4.0), (C6B, (-2.0, Y6 - 2.2, 0.8), (8.0, Y6, -0.25), 35, 4.0)]),
    (C6B, DURATION, [(C6B, (-5.0, Y6 - 3.2, 1.4), (14.0, Y6, -0.4), 35, 4.0), (DURATION, (-11.0, Y6 - 5.6, 4.6), (22.0, Y6, -0.5), 35, 4.0)]),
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

NUMEROS = []

def contact_times():
    v = []
    for i in range(6):
        a, b = CUT[i], CUT[i + 1]
        v += [a + 0.12 * (b - a), a + 0.5 * (b - a), a + 0.9 * (b - a)]
    return [round(x, 3) for x in v]
