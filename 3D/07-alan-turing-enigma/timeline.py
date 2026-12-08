"""Fonte unica da verdade - Short "Alan Turing: a maquina que quebrou o codigo impossivel". Tempos do audio REAL (voz 1,2x - exigido pelo guia .md)."""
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
def _norm(s): return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", s.lower()))
def at(prefix, after=0.0):
    p = _norm(prefix)
    for w in WORDS:
        if w["start"] >= after - 1e-6 and _norm(w["word"]).startswith(p): return w["start"]
    raise KeyError(prefix)

S = [l[0] for l in LINES]
CUT = [0.0] + [round(s - 0.08, 3) for s in S[1:]] + [DURATION]
CENAS = ["Cena_01_Enigma", "Cena_02_Rotores", "Cena_03_Prancheta", "Cena_04_Bombe", "Cena_05_Pista", "Cena_06_Computacao"]
CENA7 = "Cena_07_Encerramento"
YS = [i * 200.0 for i in range(6)]               # cada cena em seu proprio "palco" (eixo Y)
Y1, Y2, Y3, Y4, Y5, Y6 = YS

# eventos (tempos reais das palavras)
PRESS1 = at("impossivel") - 0.1                   # primeira tecla da Enigma
C1B = at("mas") - 0.1                             # corte para o close das teclas
PRESS2 = at("maquina", C1B) - 0.05
C2B = at("criando") - 0.1
C3B = at("entao", CUT[2]) - 0.1
C4B = at("trabalhava") - 0.1
C5B = at("usando") - 0.1
PARA = at("eliminava") + 0.75                     # tambores travam
C6B = CUT[5] + 3.6

# Camera: (inicio, fim, [(t, pos, alvo, lente, fstop)]) - corte seco entre segmentos, Bezier dentro.  Posicoes relativas ao palco.
def _p(Y, v): return (v[0], v[1] + Y, v[2])
def _s(Y, a, b, p0, g0, p1, g1, lens, fs):
    return (a, b, [(a, _p(Y, p0), _p(Y, g0), lens, fs), (b, _p(Y, p1), _p(Y, g1), lens, fs)])

SEGS = [
    _s(Y1, 0.0, C1B,      (1.8, -5.6, 4.9), (0.0, 0.1, 0.55),   (0.9, -4.5, 3.9), (0.0, -0.05, 0.60), 55, 0.40),
    _s(Y1, C1B, CUT[1],   (-1.8, -3.6, 3.3), (-0.05, -0.05, 0.75), (-0.9, -3.1, 3.0), (0.1, 0.05, 0.80), 65, 0.30),
    _s(Y2, CUT[1], C2B,   (-3.9, -5.2, 2.3), (-0.2, 0.0, -0.15),  (-2.2, -5.7, 1.9), (0.1, 0.0, -0.15), 65, 0.40),
    _s(Y2, C2B, CUT[2],   (0.2, -4.9, 1.2), (0.1, -0.4, 0.0),    (2.8, -4.4, 1.6), (0.35, -0.4, 0.0), 70, 0.32),
    _s(Y3, CUT[2], C3B,   (-1.9, -5.6, 6.6), (-0.7, -0.2, 0.0),   (-0.5, -5.4, 6.4), (0.0, 0.0, 0.0), 55, 0.60),
    _s(Y3, C3B, CUT[3],   (-0.8, -3.9, 4.4), (-0.2, -0.1, 0.0),   (1.1, -3.5, 4.0), (0.5, 0.15, 0.0), 65, 0.40),
    _s(Y4, CUT[3], C4B,   (-2.9, -8.0, 1.0), (-0.1, 0.0, 2.2),   (-1.7, -8.3, 4.3), (0.0, 0.0, 3.6), 50, 0.70),
    _s(Y4, C4B, CUT[4],   (3.4, -6.6, 3.2), (0.4, 0.0, 3.0),      (2.5, -6.4, 4.8), (0.2, 0.0, 4.2), 65, 0.50),
    _s(Y5, CUT[4], C5B,   (-1.2, -3.9, 3.2), (-0.30, -0.15, 0.35),   (-0.7, -3.4, 2.9), (-0.40, -0.15, 0.35), 60, 0.30),
    _s(Y5, C5B, CUT[5],   (0.9, -6.4, 3.4), (0.10, 1.2, 0.65),    (0.4, -5.7, 3.1), (0.0, 1.4, 0.75), 55, 0.45),
    (CUT[5], DURATION, [
        (CUT[5], _p(Y6, (-0.9, -6.1, 2.5)), _p(Y6, (0.0, -2.7, 0.55)), 60, 0.45),
        (CUT[5] + 1.5, _p(Y6, (-0.55, -5.5, 2.5)), _p(Y6, (0.0, -2.55, 0.55)), 60, 0.45),
        (C6B,    _p(Y6, (0.1, -3.4, 2.6)), _p(Y6, (0.0, 0.6, 0.35)), 60, 0.35),
        (DURATION, _p(Y6, (0.35, -2.1, 3.1)), _p(Y6, (0.0, 0.85, 0.2)), 65, 0.30),
    ]),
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
    """18 stills: 3 por cena, escolhidos nos momentos-chave."""
    v = [0.0, PRESS1 + 0.35, PRESS2 + 0.35,
         CUT[1] + 0.8, C2B - 0.6, C2B + 1.8,
         CUT[2] + 1.0, C3B + 0.8, CUT[3] - 0.8,
         CUT[3] + 0.8, C4B - 0.6, CUT[4] - 0.9,
         CUT[4] + 1.5, C5B + 0.7, PARA + 0.6,
         CUT[5] + 0.8, C6B - 0.4, DURATION - 0.3]
    return [round(x, 3) for x in v]
