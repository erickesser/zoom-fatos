"""Orquestrador retomavel: lotes de 100 frames, BELOW_NORMAL, 12 threads, checa RAM/VRAM <= 80%, pausa 3 s entre lotes."""
import os, sys, time, subprocess, psutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
B = r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"; CH = 100
def vram():
    try: return int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], text=True).split()[0])
    except Exception: return 0
def need(a, b):
    return [f for f in range(a, b + 1) if not (os.path.exists(os.path.join(HERE, "renders", "full", "f_%04d.png" % f)) and os.path.getsize(os.path.join(HERE, "renders", "full", "f_%04d.png" % f)) > 20000)]
for a in range(1, T.TOTAL_FRAMES + 1, CH):
    b = min(a + CH - 1, T.TOTAL_FRAMES)
    if not need(a, b): continue
    # ZF_AUTORIZADO: o usuario autorizou rodar acima de 80% de VRAM neste render; RAM continua em 80% e ha um teto para nao estourar a placa
    teto = 11700 if os.environ.get("ZF_AUTORIZADO") else 9600
    while psutil.virtual_memory().percent > 80 or vram() > teto: print("aguardando: RAM %.0f%% VRAM %d MiB (teto %d)" % (psutil.virtual_memory().percent, vram(), teto), flush=True); time.sleep(30)
    t = time.time()
    r = subprocess.run([B, "-b", os.path.join(HERE, "scene.blend"), "--threads", "12", "-P", os.path.join(HERE, "gpu.py"), "-P", os.path.join(HERE, "render.py"), "--", "--frames", "%d-%d" % (a, b)],
                       creationflags=0x00004000, capture_output=True, text=True)
    print("lote %d-%d  %.0fs  rc=%d  RAM %.0f%%  VRAM %d MiB" % (a, b, time.time() - t, r.returncode, psutil.virtual_memory().percent, vram()), flush=True)
    if r.returncode: print(r.stderr[-800:])
    time.sleep(3)
print("RENDER_COMPLETO")
