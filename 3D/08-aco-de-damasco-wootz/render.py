"""Roda DENTRO do Blender: renderiza faixas de frames (pula os prontos)."""
import os
import sys
import bpy

args = sys.argv[sys.argv.index("--") + 1 :]
spec = args[args.index("--frames") + 1]
frames = []
for part in spec.split(","):
    x, _, y = part.partition("-")
    frames += list(range(int(x), int(y or x) + 1))

proj_dir = os.path.dirname(os.path.abspath(bpy.data.filepath))
out = os.path.join(proj_dir, "renders", "full")
os.makedirs(out, exist_ok=True)

sc = bpy.context.scene
sc.render.resolution_percentage = 100
try:
    sc.eevee.taa_render_samples = 48
except Exception:
    pass
try:
    sc.eevee.shadow_pool_size = "512"
except Exception:
    pass

if sc.compositing_node_group and "LogoScale" in sc.compositing_node_group.nodes:
    lg = sc.compositing_node_group.nodes["LogoScale"]
    lg.inputs["X"].default_value = 1.0
    lg.inputs["Y"].default_value = 1.0

try:
    bpy.context.preferences.system.memory_cache_limit = 8192
except Exception:
    pass

for f in frames:
    p = os.path.join(out, f"f_{f:04d}.png")
    if os.path.exists(p) and os.path.getsize(p) > 20000:
        continue
    sc.frame_set(f)
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
print("CHUNK_OK", spec)
