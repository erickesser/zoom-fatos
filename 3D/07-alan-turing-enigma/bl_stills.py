"""Roda DENTRO do Blender: stills do Contact Sheet (meia resolucao, 40 amostras). Uso: blender -b scene.blend -P gpu.py -P bl_stills.py -- t1,t2,...
ZF_IDX=0,5 renderiza so esses indices; ZF_PCT / ZF_SAMPLES mudam a previa."""
import bpy, sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
times = [float(x) for x in sys.argv[sys.argv.index("--") + 1].split(",")]
sc = bpy.context.scene
pct = int(os.environ.get("ZF_PCT", 50)); sc.render.resolution_percentage = pct
lg = sc.compositing_node_group.nodes["LogoScale"]; lg.inputs["X"].default_value = lg.inputs["Y"].default_value = pct / 100
sc.cycles.samples = int(os.environ.get("ZF_SAMPLES", 40))
out = os.path.join(HERE, "renders", "contact"); os.makedirs(out, exist_ok=True)
idx = [int(x) for x in os.environ.get("ZF_IDX", "").split(",") if x] or range(len(times))
for i in idx:
    t0 = time.time(); sc.frame_set(T.f(times[i])); sc.render.filepath = os.path.join(out, "still_%02d.png" % i)
    bpy.ops.render.render(write_still=True)
    print("still", i, "t=%.2f  %.1fs" % (times[i], time.time() - t0), flush=True)
