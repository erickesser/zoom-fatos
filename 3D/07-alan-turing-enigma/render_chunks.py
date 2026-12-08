"""Orquestrador retomavel: lotes de 100 frames, BELOW_NORMAL, 12 threads, checa RAM/VRAM <= 80%, pausa 3 s entre lotes."""
import os, sys, time, subprocess, psutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T, livre
B = r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"; CH = 100
def vram():
    try: return int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], text=True).split()[0])
    except Exception: return 0
def need(a, b):
    return [f for f in range(a, b + 1) if not (os.path.exists(os.path.join(HERE, "renders", "full", "f_%04d.png" % f)) and os.path.getsize(os.path.join(HERE, "renders", "full", "f_%04d.png" % f)) > 20000)]
for a in range(1, T.TOTAL_FRAMES + 1, CH):
    b = min(a + CH - 1, T.TOTAL_FRAMES)
    if not need(a, b): continue
    # Folga: entra com VRAM <= ZF_ENTRA e, DURANTE o lote, encerra so o proprio Blender se passar de ZF_TETO ou RAM > 80%.
    # (acima de 9600 MiB somente com o ok do usuario para este render)
    entra = int(os.environ.get("ZF_ENTRA", 7800)); teto = int(os.environ.get("ZF_TETO", 9600)); aborts = 0
    while need(a, b):
        ok = 0; ultimo = 0
        while ok < 3:
            livre.liberar_se_ocioso()
            v, m = vram(), psutil.virtual_memory().percent; ok = ok + 1 if (v <= entra and m <= 76 and not livre.curta_rodando()) else 0
            if not ok and time.time() - ultimo > 600: print("aguardando: RAM %.0f%% VRAM %d MiB" % (m, v), flush=True); ultimo = time.time()
            time.sleep(3)
        t = time.time(); log = os.path.join(HERE, "build", "render_blender.log")
        with open(log, "w") as saida:
            p = subprocess.Popen([B, "--factory-startup", "-b", os.path.join(HERE, "scene.blend"), "--threads", "12", "-P", os.path.join(HERE, "gpu.py"), "-P", os.path.join(HERE, "render.py"), "--", "--frames", "%d-%d" % (a, b)],
                                 creationflags=0x00004000, stdout=saida, stderr=subprocess.STDOUT)
            mv = mr = 0; matou = False
            while p.poll() is None:
                v, m = vram(), psutil.virtual_memory().percent; mv = max(mv, v); mr = max(mr, m)
                if v > teto or m > 80: p.kill(); matou = True; break
                time.sleep(0.5)
            p.wait()
        print("lote %d-%d  %.0fs  rc=%s  pico RAM %.0f%%  VRAM %d MiB  faltam %d%s" % (a, b, time.time() - t, p.returncode, mr, mv, len(need(a, b)), "  [encerrado no limite]" if matou else ""), flush=True)
        if matou:
            feitos = [f for f in range(a, b + 1) if f not in need(a, b)]            # o ultimo pode estar pela metade
            if feitos: os.remove(os.path.join(HERE, "renders", "full", "f_%04d.png" % feitos[-1]))
            aborts += 1; time.sleep(45)
        elif p.returncode or need(a, b):
            print(open(log, errors="replace").read()[-1200:]); sys.exit("lote %d-%d falhou" % (a, b))
        if aborts > 25: sys.exit("limite atingido vezes demais")
    time.sleep(3)
print("RENDER_COMPLETO")
