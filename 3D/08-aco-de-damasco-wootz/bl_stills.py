"""Roda DENTRO do Blender: renderiza os 18 stills do Contact Sheet em meia resolucao (540x960)."""
import os
import sys
import bpy

HERE = os.path.dirname(os.path.abspath(bpy.data.filepath))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import timeline as T

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
times = [float(x) for x in args[0].split(",")]

sc = bpy.context.scene
sc.render.resolution_percentage = 50
if sc.compositing_node_group and "LogoScale" in sc.compositing_node_group.nodes:
    lg = sc.compositing_node_group.nodes["LogoScale"]
    lg.inputs["X"].default_value = 0.5
    lg.inputs["Y"].default_value = 0.5

try:
    sc.eevee.taa_render_samples = 32
except Exception:
    pass

out = os.path.join(HERE, "renders", "contact")
os.makedirs(out, exist_ok=True)
for i, t in enumerate(times):
    alvo = os.path.join(out, f"still_{i:02d}.png")
    sc.frame_set(T.f(t))
    sc.render.filepath = alvo
    bpy.ops.render.render(write_still=True)
    print(f"still {i:02d} t={t:.2f}s frame={T.f(t)}", flush=True)
