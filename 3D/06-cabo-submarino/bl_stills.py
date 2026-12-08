"""Roda DENTRO do Blender: renderiza os stills do Contact Sheet (meia resolucao). Uso: blender -b scene.blend -P gpu.py -P bl_stills.py -- t1,t2,..."""
import bpy, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
times = [float(x) for x in args[0].split(",")]
sc = bpy.context.scene
sc.render.resolution_percentage = 50
lg = sc.compositing_node_group.nodes["LogoScale"]; lg.inputs["X"].default_value = lg.inputs["Y"].default_value = 0.5
try: sc.eevee.taa_render_samples = 32
except Exception: pass
if os.environ.get("ZF_LEVE"):                         # pouca VRAM livre: mesma cena, buffers menores
    ee = sc.eevee
    for k, v in (("taa_render_samples", 16), ("volumetric_tile_size", "16"), ("volumetric_samples", 32), ("shadow_pool_size", "128"), ("use_raytracing", False), ("motion_blur_steps", 1)):
        try: setattr(ee, k, v)
        except Exception as e: print("leve", k, e)
    sc.render.use_persistent_data = False
out = os.path.join(HERE, "renders", "contact"); os.makedirs(out, exist_ok=True)
for i, t in enumerate(times):
    alvo = os.path.join(out, "still_%02d.png" % i)
    if os.path.exists(alvo) and os.path.getmtime(alvo) > os.path.getmtime(bpy.data.filepath) and os.environ.get("ZF_PULAR"): continue
    sc.frame_set(T.f(t))
    sc.render.filepath = os.path.join(out, "still_%02d.png" % i)
    bpy.ops.render.render(write_still=True)
    print("still", i, "t=%.2f" % t, flush=True)
