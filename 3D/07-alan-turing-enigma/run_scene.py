import subprocess, os
H = os.path.dirname(os.path.abspath(__file__)); J = os.path.join
r = subprocess.run([r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe", "--factory-startup", "-b", "--threads", "12", "-P", J(H, "gpu.py"), "-P", J(H, "scene.py")], creationflags=0x4000, capture_output=True, text=True)
out = r.stdout + r.stderr; open(J(H, "build", "scene.log"), "w", encoding="utf8").write(out); print(r.returncode); print(out[-2500:])
