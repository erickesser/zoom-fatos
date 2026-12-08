"""Roda DENTRO do Blender: renderiza faixas de frames (pula os prontos). Uso: blender -b scene.blend -P gpu.py -P render.py -- --frames 1-120,300-340"""
import bpy, sys, os
a = sys.argv[sys.argv.index("--") + 1:]
spec = a[a.index("--frames") + 1]
fr = []
for part in spec.split(","):
    x, _, y = part.partition("-"); fr += list(range(int(x), int(y or x) + 1))
out = os.path.join(os.path.dirname(os.path.abspath(bpy.data.filepath)), "renders", "full"); os.makedirs(out, exist_ok=True)
sc = bpy.context.scene; sc.render.resolution_percentage = 100
try: sc.eevee.taa_render_samples = 48
except Exception: pass
try: sc.eevee.shadow_pool_size = "512"
except Exception: pass
lg = sc.compositing_node_group.nodes["LogoScale"]; lg.inputs["X"].default_value = lg.inputs["Y"].default_value = 1.0
try: bpy.context.preferences.system.memory_cache_limit = 8192
except Exception: pass
for f in fr:
    p = os.path.join(out, "f_%04d.png" % f)
    if os.path.exists(p) and os.path.getsize(p) > 20000: continue
    sc.frame_set(f); sc.render.filepath = p; bpy.ops.render.render(write_still=True)
print("CHUNK_OK", spec)
