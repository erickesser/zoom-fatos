import bpy
prefs = bpy.context.preferences
try:
    cp = prefs.addons["cycles"].preferences
    cp.compute_device_type = "OPTIX"
    cp.get_devices()
    for d in cp.devices:
        d.use = (d.type == "OPTIX")          # CPU desligada em Cycles
except Exception as e:
    print("gpu.py: cycles prefs:", e)
sc = bpy.context.scene
sc.render.threads_mode = "FIXED"; sc.render.threads = 12
try: sc.cycles.device = "GPU"
except Exception: pass
try: prefs.system.memory_cache_limit = 8192
except Exception: pass
print("gpu.py ok: OPTIX, 12 threads")
