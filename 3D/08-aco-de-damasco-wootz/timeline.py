"""Fonte unica da verdade - Short 'O Misterio do Aco de Damasco Original (Wootz)' (Zoom Fatos).
Le tempos reais de audio_tempos.json e words.json (voz 1,2x, 30 fps).
"""
import json
import math
import os
import re
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
RES = (1080, 1920)

_a = json.load(open(os.path.join(HERE, "build", "audio_tempos.json"), encoding="utf-8"))
LINES = [tuple(x) for x in _a["linhas"]]
DURATION = float(_a["total"])
TOTAL_FRAMES = int(math.ceil(DURATION * FPS))
WHISPER = json.load(open(os.path.join(HERE, "build", "words.json"), encoding="utf-8"))


def f(t):
    return max(1, min(TOTAL_FRAMES, int(round(t * FPS)) + 1))


def _norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9%]", "", s)


def at(prefix, after=0.0, default=None):
    p = _norm(prefix)
    for w in WHISPER:
        if w["start"] >= after - 1e-6 and _norm(w["word"]).startswith(p):
            return float(w["start"])
    if default is not None:
        return float(default)
    raise KeyError(prefix)


S = [l[0] for l in LINES]
CUT = [0.0] + [round(s - 0.08, 3) for s in S[1:]] + [DURATION]
CENAS = [
    "Cena_01_Lamina",
    "Cena_02_Flexibilidade",
    "Cena_03_Nanotubos",
    "Cena_04_Cadinho_Wootz",
    "Cena_05_Resfriamento",
    "Cena_06_RaioX_Comparativo",
]
XS = [i * 100.0 for i in range(6)]

# Eventos narrativos sincronizados com o audio real (1,2x)
C1_MID = at("receita", S[0], default=(CUT[0] + CUT[1]) * 0.55) - 0.1
C2_FLEX = at("combinavam", S[1], default=(CUT[1] + CUT[2]) * 0.45) - 0.15
C2_PEAK = at("fio", S[1], default=(CUT[1] + CUT[2]) * 0.72)
C3_DIVE = at("choque", S[2], default=(CUT[2] + CUT[3]) * 0.42) - 0.1
C3_DEEP = at("carbono", S[2], default=(CUT[2] + CUT[3]) * 0.75)
C4_SINK = at("impurezas", S[3], default=(CUT[3] + CUT[4]) * 0.42) - 0.15
C5_ESGOTAM = at("esgotaram", S[4], default=(CUT[4] + CUT[5]) * 0.32)
C6_DOBRAM = at("dobram", S[5], default=(CUT[5] + CUT[6]) * 0.40)

X1, X2, X3, X4, X5, X6 = XS

# Segmentos de camera: (t_inicio, t_fim, [(t, pos, alvo, lens, fstop), ...])
SEGS = [
    # Cena 1: close dramatico na lamina curva de Wootz -> angulo no fio e ondas
    (
        CUT[0],
        C1_MID,
        [
            (CUT[0], (X1 - 1.45, -4.35, 0.35), (X1 + 0.08, 0.0, 0.25), 50, 2.8),
            (C1_MID, (X1 - 0.65, -3.75, 0.55), (X1 + 0.12, 0.0, 0.42), 56, 2.8),
        ],
    ),
    (
        C1_MID,
        CUT[1],
        [
            (C1_MID, (X1 + 1.25, -3.25, 0.95), (X1 + 0.14, 0.0, 0.72), 68, 2.4),
            (CUT[1], (X1 + 0.55, -2.95, 0.35), (X1 + 0.08, 0.0, 0.28), 68, 2.4),
        ],
    ),
    # Cena 2: macro de flexibilidade elastica + linhas de tensao ciano
    (
        CUT[1],
        CUT[2],
        [
            (CUT[1], (X2 - 0.55, -4.15, 0.72), (X2, 0.0, 0.05), 55, 2.8),
            (C2_FLEX, (X2 - 0.15, -3.75, 0.58), (X2, 0.0, -0.02), 62, 2.6),
            (C2_PEAK, (X2 + 0.25, -3.45, 0.45), (X2, 0.0, -0.08), 68, 2.5),
            (CUT[2], (X2 + 0.45, -3.85, 0.55), (X2, 0.0, 0.0), 60, 2.8),
        ],
    ),
    # Cena 3: superficie metalica macro -> mergulho para camara microscopica de nanotubos
    (
        CUT[2],
        C3_DIVE,
        [
            (CUT[2], (X3 - 0.4, -3.0, 0.65), (X3, 0.0, 0.0), 65, 2.8),
            (C3_DIVE, (X3 + 0.05, -1.25, 0.18), (X3, 0.0, 0.0), 80, 2.2),
        ],
    ),
    (
        C3_DIVE,
        CUT[3],
        [
            (C3_DIVE, (X3 + 0.25, -3.45, -4.85), (X3, 0.0, -5.0), 65, 2.2),
            (C3_DEEP, (X3 - 0.35, -2.55, -5.05), (X3, 0.0, -5.0), 75, 2.0),
            (CUT[3], (X3 - 0.55, -2.25, -4.95), (X3, 0.0, -5.0), 78, 2.0),
        ],
    ),
    # Cena 4: cadinho incandescente, minerio Wootz submergindo e particulas douradas/ciano
    (
        CUT[3],
        CUT[4],
        [
            (CUT[3], (X4 - 1.1, -3.85, 2.45), (X4, 0.0, 0.35), 52, 2.8),
            (C4_SINK, (X4 - 0.25, -3.15, 2.25), (X4, 0.0, 0.42), 58, 2.6),
            (CUT[4], (X4 + 0.85, -2.95, 2.05), (X4, 0.0, 0.45), 62, 2.6),
        ],
    ),
    # Cena 5: resfriamento do cadinho, brasas apagando e fumaca subindo
    (
        CUT[4],
        CUT[5],
        [
            (CUT[4], (X5 + 0.95, -3.35, 1.95), (X5, 0.0, 0.45), 55, 2.8),
            (C5_ESGOTAM, (X5 + 0.15, -3.55, 1.75), (X5, 0.0, 0.40), 55, 2.8),
            (CUT[5], (X5 - 0.65, -4.05, 1.85), (X5, 0.0, 0.50), 50, 3.0),
        ],
    ),
    # Cena 6: corte transversal raio-X comparativo (Esquerda: moderno | Direita: Wootz)
    (
        CUT[5],
        CUT[6],
        [
            (CUT[5], (X6, -5.35, 0.12), (X6, 0.0, -0.18), 52, 3.2),
            (C6_DOBRAM, (X6 - 0.12, -4.85, 0.08), (X6, 0.0, -0.20), 54, 3.0),
            (CUT[6], (X6 + 0.10, -4.55, 0.05), (X6, 0.0, -0.22), 55, 3.0),
        ],
    ),
]


def captions(max_words=3, max_chars=19):
    blocks, cur = [], []
    for w in WHISPER:
        cand = " ".join(x["word"] for x in cur + [w])
        if cur and len(cand) > max_chars:
            blocks.append(cur)
            cur = []
        cur.append(w)
        txt = " ".join(x["word"] for x in cur)
        if len(cur) >= max_words or len(txt) >= max_chars - 2 or w["word"][-1:] in ".?!,:":
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)
    res = []
    for i, b in enumerate(blocks):
        t0 = 0.0 if i == 0 else b[0]["start"]
        t1 = blocks[i + 1][0]["start"] if i + 1 < len(blocks) else DURATION
        res.append((round(t0, 3), round(t1, 3), " ".join(x["word"] for x in b)))
    return res


def contact_times():
    """18 stills: 3 por cena (inclui t=0.0 para conferir iluminacao no frame 1)."""
    vals = [
        0.0,
        round(C1_MID - 0.3, 3),
        round(C1_MID + 0.6, 3),
        round(CUT[1] + 0.5, 3),
        round(C2_FLEX + 0.4, 3),
        round(C2_PEAK + 0.4, 3),
        round(CUT[2] + 0.6, 3),
        round(C3_DIVE + 0.5, 3),
        round(C3_DEEP + 0.3, 3),
        round(CUT[3] + 0.5, 3),
        round(C4_SINK + 0.4, 3),
        round(CUT[4] - 0.35, 3),
        round(CUT[4] + 0.6, 3),
        round((CUT[4] + CUT[5]) * 0.5, 3),
        round(CUT[5] - 0.4, 3),
        round(CUT[5] + 0.5, 3),
        round(C6_DOBRAM + 0.3, 3),
        round(DURATION - 0.35, 3),
    ]
    return [max(0.0, min(DURATION - 0.05, v)) for v in vals]
