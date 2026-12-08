"""Fonte unica da verdade - Short 02 Enguia-Eletrica. Tempos vem do audio REAL (build/audio_tempos.json + build/words.json)."""
import json, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
RES = (1080, 1920)
_a = json.load(open(os.path.join(HERE, "build", "audio_tempos.json")))
LINES = [tuple(x) for x in _a["linhas"]]      # 7 falas = 7 cenas
DURATION = _a["total"]
TOTAL_FRAMES = int(math.ceil(DURATION * FPS))
WORDS = json.load(open(os.path.join(HERE, "build", "words.json"), encoding="utf8"))
def f(t): return int(round(t * FPS)) + 1
S = [l[0] for l in LINES]            # inicio de cada cena
def S_end(i): return LINES[i][1]

# trajetoria do corpo da enguia (x do centro; cabeca = centro + 2.0)
EEL_X = [(0, -2.0), (LINES[1][0] + 5.6, -0.8), (LINES[4][1] + 0.1, 0.3), (LINES[5][0] + 2.85, 2.6), (DURATION + 0.1, 2.9)]
def eel_x(t):
    for (a, xa), (b, xb) in zip(EEL_X, EEL_X[1:]):
        if a <= t <= b: return xa + (xb - xa) * (t - a) / (b - a)
    return EEL_X[-1][1]
def head_x(t): return eel_x(t) + 2.0
EEL_Z = 0.25
FISH = (5.0, 0.25, -0.65)

# Camera: (t, posicao, alvo, lente mm). Bezier, troca de plano a cada cena.
CAM = [
 (0.0,            (-1.0, -5.4, 0.5), (-1.0, 0, 0.2),  35),
 (LINES[0][1],    (3.0, -5.8, 0.5),  (3.2, 0, 0.1),   35),
 (LINES[1][0],    (-0.6, -6.4, 0.45), (-0.6, -2.6, 0.45), 50),
 (LINES[1][1],    (-0.6, -5.4, 0.45), (-0.6, -2.6, 0.45), 50),
 (LINES[2][0],    (-1.6, -2.2, 0.5), (-1.2, 0, 0.3),  50),
 (LINES[2][1],    (0.6, -2.2, 0.5),  (0.9, 0, 0.3),   50),
 (LINES[3][0],    (-0.5, -3.6, 8.4), (-0.3, 0, 8.0),  35),
 (LINES[3][1],    (0.5, -3.6, 8.4),  (0.3, 0, 8.0),   35),
 (LINES[4][0],    (4.6, -3.6, -0.1), (5.0, 0, -0.55), 50),
 (LINES[4][1],    (4.9, -3.3, -0.2), (5.0, 0, -0.55), 50),
 (LINES[5][0],    (3.0, -6.0, 0.5),  (3.0, 0, 0.0),   35),
 (LINES[5][0] + 2.9, (3.6, -5.2, 0.4), (4.0, 0, 0.0), 35),
 (LINES[5][1],    (4.0, -4.0, 0.2),  (4.5, 0, 0.0),   50),
 (LINES[6][0],    (1.8, -9.5, 8.0),  (2.8, 0, -0.3),  35),
 (DURATION,       (3.6, -6.0, 2.4),  (4.4, 0, 0.1),   40),
]
# aneis de pulso: (t, origem_x, raio_max, duracao, forca)
FISH_HIT = [LINES[0][1] - 0.95]       # o segundo anel alcanca o peixe (viagem ~2.2 s)
_r2 = FISH_HIT[0] - 2.2; _r1 = max(0.6, _r2 - 1.4)
RINGS = [(_r1, head_x(_r1), 6.5, 2.6, 1.0), (_r2, head_x(_r2), 6.5, 2.6, 1.0),
         (LINES[4][0] + 0.4, head_x(LINES[4][0] + 0.4), 5.2, 1.7, 0.6)]
_n7 = int((DURATION - LINES[6][0] - 0.3) / 0.62)
RINGS += [(LINES[6][0] + 0.15 + i * 0.62, head_x(LINES[6][0] + 0.15 + i * 0.62), 5.0, 2.4, 0.85) for i in range(_n7)]
TREMOR = (LINES[4][0] + 1.55, LINES[5][0] + 0.55)   # peixe treme ate a descarga
PARALYSIS = LINES[5][0] + 0.55
BOLTS = (PARALYSIS, PARALYSIS + 1.5)
SWALLOW = LINES[5][0] + 3.0
# Legenda: blocos de 3 palavras (tempos do Whisper)
def captions(n=3):
    out, cur = [], []
    for w in WORDS:
        if cur and len(" ".join(x["word"].strip() for x in cur + [w])) > 19:
            out.append(cur); cur = []
        cur.append(w)
        txt = " ".join(x["word"].strip() for x in cur)
        if len(cur) == n or len(txt) >= 17 or w["word"].rstrip()[-1:] in ".?!,":
            out.append(cur); cur = []
    if cur: out.append(cur)
    res = []
    for i, b in enumerate(out):
        t0 = b[0]["start"]; t1 = out[i + 1][0]["start"] if i + 1 < len(out) else DURATION
        res.append((t0, t1, " ".join(x["word"].strip() for x in b)))
    return res
