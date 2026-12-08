"""Roda DENTRO do Blender: renderiza os stills do Contact Sheet (meia resolucao). Uso: blender -b scene.blend -P gpu.py -P bl_stills.py -- t1,t2,..."""
import bpy, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
times = [float(x) for x in args[0].split(",")]
sc = bpy.context.scene
sc.render.resolution_percentage = 50
try: sc.eevee.taa_render_samples = 32
except Exception: pass
out = os.path.join(HERE, "renders", "contact"); os.makedirs(out, exist_ok=True)
for i, t in enumerate(times):
    sc.frame_set(T.f(t))
    sc.render.filepath = os.path.join(out, "still_%02d.png" % i)
    bpy.ops.render.render(write_still=True)
    print("still", i, "t=%.2f" % t)
