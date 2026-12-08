"""Fonte única da verdade — Short 01 Freio de Carbono F1. Tempos vêm do áudio REAL (build/audio_tempos.json + build/words.json)."""
import json, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
RES = (1080, 1920)
_a = json.load(open(os.path.join(HERE, "build", "audio_tempos.json")))
LINES = [tuple(x) for x in _a["linhas"]]      # (início, fim) de cada fala, em s
DURATION = _a["total"]
TOTAL_FRAMES = int(math.ceil(DURATION * FPS))
WORDS = json.load(open(os.path.join(HERE, "build", "words.json"), encoding="utf8"))
def f(t): return int(round(t * FPS)) + 1

# Beats 3D (s) alinhados às falas reais
BEATS = {
    "cold_spin":  (LINES[0][0], LINES[0][1]),
    "pads_cold":  (LINES[1][0], LINES[1][1]),
    "heat_up":    (LINES[2][0], LINES[2][1]),
    "cutaway":    (LINES[3][0], LINES[3][1]),
    "airflow":    (LINES[4][0], LINES[4][1]),
}
# Câmera: (t, posição, alvo, lente mm). Interpolação Bézier; troca de ângulo a cada ~2.5–4 s.
CAM = [
    (0.0,  (1.4, -6.6, 0.8),  (0.1, 0, 0.0),  85),
    (3.9,  (0.6, -5.6, 0.4),  (0.1, 0, 0.0),  85),
    (6.8,  (2.8, -3.6, 0.5),  (0.8, 0, 0.1),  50),
    (10.0, (2.0, -2.6, 0.2),  (0.85, 0, 0.0), 50),
    (13.0, (3.4, -4.4, 0.6),  (0.3, 0, 0.0),  50),
    (16.5, (-1.8, -4.4, 0.8), (0.1, 0, 0.0),  50),
    (20.0, (-0.4, -6.4, 0.6), (0.1, 0, 0.0),  85),
    (23.2, (1.0, -6.6, 1.3),  (0.2, 0, 0.25), 85),
    (26.8, (-0.8, -6.4, -0.2),(-0.1, 0, 0.2), 85),
    (30.3, (0.6, -5.4, 0.5),  (0.1, 0, 0.0),  85),
    (35.0, (-0.5, -6.2, 0.6), (0.1, 0, 0.0),  85),
    (DURATION, (0.0, -7.2, 0.6), (0.1, 0, 0.0), 85),
]
TCUT = LINES[0][1]   # corte carro -> freio (fim da 1a fala)
CAM = [(round(TCUT + a_ * (DURATION - TCUT) / 40.084, 3), b_, c_, d_) for a_, b_, c_, d_ in CAM]
CAM_CAR = [  # abertura: carro correndo -> zoom na roda -> entra no freio (termina na pose inicial do freio)
    (0.0, (20, -27, 3.0), (-6, 0, -1.2), 35),
    (1.3, (11, -17, 2.0), (-1, 0, -1.0), 50),
    (2.4, (5.5, -11.5, 1.3), (0.1, 0, 0.0), 85),
]
CAM = CAM_CAR + CAM
# Disco: rotação (rad/s) e calor (0..1) por tempo
SPIN = [(0, 0.9), (BEATS["heat_up"][0], 0.9), (BEATS["heat_up"][1], 2.2), (DURATION, 2.2)]
HEAT = [(0, 0.0), (BEATS["pads_cold"][1], 0.0), (BEATS["heat_up"][0] + 1.2, 0.35),
        (BEATS["heat_up"][1], 1.0), (BEATS["cutaway"][1], 0.95), (DURATION, 0.8)]
PAD_PRESS = [(0, 0.0), (BEATS["pads_cold"][0], 0.0), (BEATS["pads_cold"][0] + 1.2, 1.0), (DURATION, 1.0)]
CUT = (BEATS["cutaway"][0] + 0.4, BEATS["cutaway"][0] + 2.4)   # placa frontal desliza
AIR = (BEATS["airflow"][0], DURATION)
# Legenda: blocos de 3 palavras (tempos do Whisper)
def captions(n=3):
    out, cur = [], []
    for w in WORDS:
        if cur and len(" ".join(x["word"].strip() for x in cur + [w])) > 21:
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
