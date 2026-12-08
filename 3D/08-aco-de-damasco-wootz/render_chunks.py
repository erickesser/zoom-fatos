"""render_chunks.py - Orquestrador retomavel em lotes de 100 frames (BELOW_NORMAL, 12 threads, RAM/VRAM <= 80%)."""
import os
import subprocess
import sys
import time
import psutil

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import timeline as T

BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
BELOW_NORMAL = 0x00004000
CH = 100


def vram():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True,
        )
        return int(out.split()[0])
    except Exception:
        return 0


def need(a, b):
    full_dir = os.path.join(HERE, "renders", "full")
    return [
        f
        for f in range(a, b + 1)
        if not (
            os.path.exists(os.path.join(full_dir, f"f_{f:04d}.png"))
            and os.path.getsize(os.path.join(full_dir, f"f_{f:04d}.png")) > 20000
        )
    ]


os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
entra = int(os.environ.get("ZF_ENTRA", 7800))
teto = int(os.environ.get("ZF_TETO", 9600))

for a in range(1, T.TOTAL_FRAMES + 1, CH):
    b = min(a + CH - 1, T.TOTAL_FRAMES)
    if not need(a, b):
        continue
    aborts = 0
    while need(a, b):
        ok = 0
        ultimo = 0
        while ok < 3:
            v, m = vram(), psutil.virtual_memory().percent
            ok = ok + 1 if (v <= entra and m <= 76) else 0
            if not ok and time.time() - ultimo > 600:
                print(f"aguardando folga: RAM {m:.0f}% VRAM {v} MiB", flush=True)
                ultimo = time.time()
            time.sleep(2)
        t0 = time.time()
        log = os.path.join(HERE, "build", "render_blender.log")
        with open(log, "w", encoding="utf-8", errors="replace") as saida:
            p = subprocess.Popen(
                [
                    BLENDER,
                    "-b",
                    os.path.join(HERE, "scene.blend"),
                    "--threads",
                    "12",
                    "-P",
                    os.path.join(HERE, "gpu.py"),
                    "-P",
                    os.path.join(HERE, "render.py"),
                    "--",
                    "--frames",
                    f"{a}-{b}",
                ],
                creationflags=BELOW_NORMAL,
                stdout=saida,
                stderr=subprocess.STDOUT,
            )
            mv = mr = 0
            matou = False
            while p.poll() is None:
                v, m = vram(), psutil.virtual_memory().percent
                mv = max(mv, v)
                mr = max(mr, m)
                if v > teto or m > 80:
                    p.kill()
                    matou = True
                    break
                time.sleep(0.5)
            p.wait()
        print(
            f"lote {a}-{b}  {time.time() - t0:.0f}s  rc={p.returncode}  pico RAM {mr:.0f}%  VRAM {mv} MiB  faltam {len(need(a, b))}"
            + ("  [encerrado no limite]" if matou else ""),
            flush=True,
        )
        if matou:
            feitos = [f for f in range(a, b + 1) if f not in need(a, b)]
            if feitos:
                os.remove(os.path.join(HERE, "renders", "full", f"f_{feitos[-1]:04d}.png"))
            aborts += 1
            time.sleep(30)
        elif p.returncode or need(a, b):
            print(open(log, encoding="utf-8", errors="replace").read()[-1200:])
            sys.exit(f"lote {a}-{b} falhou")
        if aborts > 25:
            sys.exit("limite atingido vezes demais")
    time.sleep(3)
print("RENDER_COMPLETO")
