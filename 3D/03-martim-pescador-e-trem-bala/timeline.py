"""Fonte unica da verdade - Short Trem-Bala + Martim-Pescador. Tempos do audio REAL (build/audio_tempos.json + words.json)."""
import json, os, math, re, difflib, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
RES = (1080, 1920)
_a = json.load(open(os.path.join(HERE, "build", "audio_tempos.json")))
LINES = [tuple(x) for x in _a["linhas"]]          # 5 falas
DURATION = _a["total"]
TOTAL_FRAMES = int(math.ceil(DURATION * FPS))
WHISPER = json.load(open(os.path.join(HERE, "build", "words.json"), encoding="utf8"))
def f(t): return int(round(t * FPS)) + 1


def _norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9%]", "", s)


def official_words():
    """Palavras com a grafia de legenda.txt e os tempos do Whisper."""
    txt = open(os.path.join(HERE, "legenda.txt"), encoding="utf8").read().replace("—", " ")
    txt = txt.replace("300 km/h", "300 km/h")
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
        if w["start"] >= after and _norm(w["word"]).startswith(p): return w["start"]
    raise KeyError(prefix)


S = [l[0] for l in LINES]
SPLASH = at("respingo") + 0.15                    # bico toca a agua
TEASE = at("e", SPLASH - 0.4) - 0.05                       # corte: nariz do trem
AIR = at("empurrava") - 0.1
BOOM = at("estrondo", S[1])
BIRD_IN = at("reparou") - 0.1                     # corte: corte da agua
DENSE = at("800")
P10 = at("10%"); P15 = at("15%")
NUMEROS = [(P10, P15, "+10% VELOCIDADE"), (P15, DURATION, "−15% ENERGIA")]

# modelo real do passaro: assets/martim.glb | .fbx  (ajustar a rotacao para o bico apontar para +X)
BIRD_ROT = (0.0, 0.0, 0.0)
BIRD_LEN = 1.15

# deslocamento em X de cada set
XA, XT, XC, XD, XE = 0.0, 100.0, 200.0, 300.0, 400.0

# Camera: segmentos (inicio, fim, [(t, pos, alvo, lente, fstop)]) - corte seco entre segmentos, Bezier dentro
SEGS = [
    (0.0, TEASE, [(0.0, (XA - 0.4, -7.6, 1.9), (XA - 0.45, 0, 1.15), 85, 2.8),
                  (TEASE, (XA + 0.3, -6.6, 1.35), (XA + 0.15, 0, 0.35), 85, 2.8)]),
    (TEASE, S[1], [(TEASE, (XD + 5.6, -5.2, 1.0), (XD + 2.0, 0, 0.1), 50, 3.5),
                   (S[1], (XD + 4.2, -6.4, 0.8), (XD + 1.4, 0, 0.05), 50, 3.5)]),
    (S[1], AIR, [(S[1], (XT - 6.5, -11.5, 1.5), (XT - 5.0, 0, 0.2), 35, 4.0),
                 (AIR, (XT - 3.0, -10.5, 1.2), (XT - 2.2, 0, 0.1), 35, 4.0)]),
    (AIR, BOOM - 0.35, [(AIR, (XT - 0.6, -7.0, 0.7), (XT - 0.4, 0, 0.0), 40, 3.5),
                        (BOOM - 0.35, (XT + 2.4, -7.4, 0.7), (XT + 2.6, 0, 0.0), 40, 3.5)]),
    (BOOM - 0.35, S[2], [(BOOM - 0.35, (XT + 3.8, -11.0, 1.6), (XT + 5.4, 0, 0.2), 35, 4.0),
                         (S[2], (XT + 5.2, -13.0, 2.0), (XT + 5.9, 0, 0.3), 35, 4.0)]),
    (S[2], BIRD_IN, [(S[2], (XC - 3.6, -5.6, 1.55), (XC - 1.5, 0, 0.9), 85, 2.8),
                     (BIRD_IN, (XC - 0.6, -6.4, 1.25), (XC - 1.35, 0, 0.8), 85, 2.8)]),
    (BIRD_IN, DENSE - 0.2, [(BIRD_IN, (XC - 0.5, -8.0, 0.25), (XC - 0.45, 0, 0.2), 85, 3.2),
                            (DENSE - 0.2, (XC + 0.0, -7.2, 0.0), (XC + 0.0, 0, -0.05), 85, 3.2)]),
    (DENSE - 0.2, S[3], [(DENSE - 0.2, (XC + 0.9, -5.6, -0.45), (XC + 0.45, 0, -0.35), 85, 2.8),
                         (S[3], (XC + 1.5, -6.2, -0.7), (XC + 0.95, 0, -0.7), 85, 2.8)]),
    (S[3], S[4], [(S[3], (XD + 2.2, -9.2, 0.7), (XD + 2.2, 0, 0.05), 50, 4.0),
                  (S[4], (XD + 8.0, -5.6, 1.7), (XD + 1.9, 0, 0.0), 50, 4.0)]),
    (S[4], P10 + 0.9, [(S[4], (XE + 5.9, -4.5, 1.15), (XE + 2.0, 0, 0.1), 35, 4.0),
                       (P10 + 0.9, (XE + 4.1, -5.6, 0.7), (XE + 1.9, 0, 0.1), 35, 4.0)]),
    (P10 + 0.9, DURATION, [(P10 + 0.9, (XE + 1.3, -6.6, 0.4), (XE + 1.7, 0, 0.15), 35, 4.0),
                           (DURATION, (XE + 2.5, -5.8, 0.45), (XE + 2.0, 0, 0.12), 35, 4.0)]),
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
        res.append((t0, t1, " ".join(x["word"] for x in b).replace(" ", " ")))
    return res


def contact_times():
    """Instantes dos 18 stills do contact sheet."""
    v = [0.05, SPLASH - 1.1, SPLASH + 0.25, TEASE + 1.2,
         S[1] + 1.2, AIR + 0.9, AIR + 2.0, BOOM + 0.45,
         S[2] + 1.0, BIRD_IN + 0.8, BIRD_IN + 2.6, DENSE + 1.0, DENSE + 2.6,
         S[3] + 0.7, S[3] + 3.0, S[4] + 1.0, P10 + 0.4, DURATION - 0.15]
    return [round(x, 2) for x in v]
