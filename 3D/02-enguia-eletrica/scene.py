"""scene.py - Short 02 Enguia-Eletrica: constroi a cena (le timeline.py) e salva scene.blend."""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
random.seed(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = T.FPS
sc.frame_start, sc.frame_end = 1, T.TOTAL_FRAMES
sc.render.resolution_x, sc.render.resolution_y = T.RES
sc.render.resolution_percentage = 100
sc.render.threads_mode = "FIXED"; sc.render.threads = 12
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        sc.render.engine = eng; break
    except TypeError:
        pass
try:
    sc.eevee.use_raytracing = True; sc.eevee.taa_render_samples = 48
except Exception as e:
    print("eevee:", e)
sc.view_settings.view_transform = "AgX"
looks = [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items]
for lk in ("AgX - Medium High Contrast", "Medium High Contrast"):
    if lk in looks:
        sc.view_settings.look = lk; break
sc.view_settings.exposure = -0.4
sc.render.image_settings.file_format = "PNG"
try: sc.render.use_motion_blur = False
except Exception: pass
pref = bpy.context.preferences.edit
def lin(): pref.keyframe_new_interpolation_type = "LINEAR"
def bez(): pref.keyframe_new_interpolation_type = "BEZIER"
def cst(): pref.keyframe_new_interpolation_type = "CONSTANT"
F = T.f
CYAN = (0.0, 0.85, 1.0); AMBER = (1.0, 0.62, 0.08); YEL = (1.0, 0.85, 0.05)


def link(o): sc.collection.objects.link(o); return o
def set_blend(m):
    try: m.surface_render_method = "BLENDED"
    except Exception: pass
    try: m.use_transparency_overlap = False
    except Exception: pass


def val(nt, v=0.0):
    n = nt.nodes.new("ShaderNodeValue"); n.outputs[0].default_value = v; return n


def key_val(n, series, interp="LINEAR"):
    """series: [(t, v)] em segundos."""
    pref.keyframe_new_interpolation_type = interp
    for t, v in series:
        n.outputs[0].default_value = v; n.outputs[0].keyframe_insert("default_value", frame=F(t))
    bez()


def new_mat(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    return m, m.node_tree, next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def xray_nodes(nt, color, gain, base_alpha, fres_pow=2.0):
    """Raio-X: Transparent + Emission nas bordas (Layer Weight Fresnel). Retorna (shader_out, node_fresnel_gain)."""
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = 1.0
    mr.inputs["To Min"].default_value = base_alpha; mr.inputs["To Max"].default_value = 1.0; mr.clamp = True
    nt.links.new(lw.outputs["Fresnel"], mr.inputs["Value"])
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1); em.inputs["Strength"].default_value = gain
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mr.outputs["Result"], mx.inputs["Fac"]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
    return mx, em


def out_to(nt, shader_out):
    o = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    nt.links.new(shader_out.outputs[0], o.inputs["Surface"])


def emit_mat(name, color, strength):
    m, nt, b = new_mat(name)
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1); em.inputs["Strength"].default_value = strength
    out_to(nt, em); return m


def objcolor_emit_mat(name, strength, base=0.02):
    """Emissao = cor do objeto (keyed por objeto) * strength."""
    m, nt, b = new_mat(name)
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = strength
    nt.links.new(oi.outputs["Color"], em.inputs["Color"]); out_to(nt, em); return m


# ======================= MUNDO (agua escura azul-petroleo) =======================
w = bpy.data.worlds.new("Agua"); sc.world = w
try: w.use_nodes = True
except Exception: pass
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs["Strength"].default_value = 1.0
wn, wl = w.node_tree.nodes, w.node_tree.links
wtc = wn.new("ShaderNodeTexCoord"); wsub = wn.new("ShaderNodeVectorMath"); wsub.operation = "SUBTRACT"; wsub.inputs[1].default_value = (0.5, 0.52, 0.0)
wl.new(wtc.outputs["Window"], wsub.inputs[0])
wsc = wn.new("ShaderNodeVectorMath"); wsc.operation = "MULTIPLY"; wsc.inputs[1].default_value = (0.5625, 1.0, 0.0); wl.new(wsub.outputs[0], wsc.inputs[0])
wln = wn.new("ShaderNodeVectorMath"); wln.operation = "LENGTH"; wl.new(wsc.outputs[0], wln.inputs[0])
wmr = wn.new("ShaderNodeMapRange"); wmr.clamp = True; wmr.inputs["From Max"].default_value = 0.6; wl.new(wln.outputs["Value"], wmr.inputs["Value"])
wcr = wn.new("ShaderNodeValToRGB"); cr_ = wcr.color_ramp
cr_.elements[0].position = 0.0; cr_.elements[0].color = (0.004, 0.034, 0.05, 1)
e_ = cr_.elements.new(0.5); e_.color = (0.0012, 0.011, 0.018, 1)
cr_.elements[-1].position = 1.0; cr_.elements[-1].color = (0.0004, 0.0025, 0.0045, 1)
wl.new(wmr.outputs["Result"], wcr.inputs["Fac"]); wl.new(wcr.outputs["Color"], bg.inputs["Color"])

# ======================= LEITO ROCHOSO =======================
floor_m, nt, b = new_mat("Leito"); b.inputs["Base Color"].default_value = (0.012, 0.022, 0.028, 1); b.inputs["Roughness"].default_value = 0.85
bpy.ops.mesh.primitive_grid_add(x_subdivisions=160, y_subdivisions=120, size=1.0); fl = bpy.context.object; fl.name = "Leito"
fl.scale = (40, 24, 1); fl.location = (3, 0, -1.3); fl.data.materials.append(floor_m)
tex = bpy.data.textures.new("pedra", "CLOUDS"); tex.noise_scale = 0.9
dm = fl.modifiers.new("Desloca", "DISPLACE"); dm.texture = tex; dm.strength = 0.35; dm.mid_level = 0.4
# plano maior (nao deixa buraco no horizonte)
rock_m, nt, b = new_mat("Pedra"); b.inputs["Base Color"].default_value = (0.02, 0.032, 0.04, 1); b.inputs["Roughness"].default_value = 0.8
rtex = bpy.data.textures.new("pedra2", "VORONOI"); rtex.noise_scale = 0.7


def rock(loc, r, sq=(1, 1, 0.7)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=r); o = bpy.context.object
    o.location = loc; o.scale = sq; o.rotation_euler = (random.random(), random.random(), random.random() * 6)
    o.data.materials.append(rock_m)
    d = o.modifiers.new("d", "DISPLACE"); d.texture = rtex; d.strength = r * 0.35; d.mid_level = 0.3
    bpy.ops.object.shade_smooth(); return o


fx, fy, fz = T.FISH
rock((fx - 0.9, fy - 0.9, fz - 0.15), 0.55); rock((fx + 0.1, fy + 0.7, fz - 0.05), 0.6); rock((fx + 0.75, fy - 0.45, fz - 0.2), 0.42); rock((fx - 0.3, fy - 1.25, fz - 0.45), 0.4)
for _ in range(34):
    x = random.uniform(-7, 12); y = random.uniform(-3.5, 6)
    if abs(x - fx) < 1.4 and abs(y - fy) < 1.7: continue
    rock((x, y, -1.25 + random.uniform(0, 0.2)), random.uniform(0.25, 0.8), (random.uniform(0.8, 1.3), random.uniform(0.8, 1.3), random.uniform(0.5, 0.9)))

# ======================= PARTICULAS EM SUSPENSAO =======================
pm = emit_mat("Part", (0.5, 0.85, 1.0), 1.6)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.012); pb = bpy.context.object; pb.data.materials.append(pm)
lin()
for i in range(230):
    o = pb.copy(); o.data = pb.data; link(o)
    zone = random.random() < 0.8
    if zone: p0 = (random.uniform(-6, 10), random.uniform(-5, 2.5), random.uniform(-1.1, 2.2))
    else: p0 = (random.uniform(-4, 4), random.uniform(-4, 1), random.uniform(6.8, 9.4))
    o.location = p0; o.keyframe_insert("location", frame=1)
    o.location = (p0[0] + random.uniform(-0.5, 0.5), p0[1] + random.uniform(-0.3, 0.3), p0[2] + random.uniform(0.1, 0.5)); o.keyframe_insert("location", frame=T.TOTAL_FRAMES)
    s = random.uniform(0.6, 2.0); o.scale = (s, s, s)
bpy.data.objects.remove(pb)
bez()

# ======================= ENGUIA =======================
NSEG = 22; NR = 150; L = 4.0
def prof(s):                                    # raio em funcao de s (0 cauda -> 1 cabeca)
    r = 0.17 * min(1.0, (s / 0.28) ** 0.75 + 0.05)
    if s > 0.94: r *= math.sqrt(max(0.0, 1 - ((s - 0.94) / 0.06) ** 2))
    return max(r, 0.004)


def tube(name, mats, nr=NR):
    bm = bmesh.new(); rings = []
    for i in range(nr + 1):
        s = i / nr; x = -L / 2 + L * s; r = prof(s); fl_ = 1 - s
        ring = [bm.verts.new((x, r * (1 - 0.35 * fl_) * math.cos(2 * math.pi * k / NSEG), r * (1 + 0.35 * fl_) * math.sin(2 * math.pi * k / NSEG))) for k in range(NSEG)]
        rings.append(ring)
    for i in range(nr):
        for k in range(NSEG):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % NSEG], rings[i + 1][(k + 1) % NSEG], rings[i + 1][k]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); link(o)
    for m in mats: o.data.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    return o


def add_wave(o, h=0.2):
    wv = o.modifiers.new("Nada", "WAVE")
    wv.use_x = True; wv.use_y = False; wv.use_normal = False; wv.height = h; wv.width = 1.7; wv.narrowness = 1.2; wv.speed = 0.14
    wv.start_position_x = -L / 2; wv.falloff_radius = 7.0; wv.time_offset = 0
    return wv


eel_m, nt, b = new_mat("EnguiaXray"); set_blend(eel_m)
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
mx, em = xray_nodes(nt, CYAN, 2.2, 0.16); out_to(nt, mx)
eel = tube("Enguia", [eel_m]); add_wave(eel)
eel.location = (T.eel_x(0), 0, T.EEL_Z)
lin()
for t, x in T.EEL_X:
    eel.location = (x, 0, T.EEL_Z); eel.keyframe_insert("location", frame=F(t))
bez()
# olhos
for sy in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.026); e = bpy.context.object; e.parent = eel; e.location = (1.86, sy * 0.095, 0.07); e.data.materials.append(emit_mat("Olho", AMBER, 8))
# celulas internas (eletrocitos)
cm, nt, b = new_mat("Celulas"); set_blend(cm)
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
tc = nt.nodes.new("ShaderNodeTexCoord"); wt = nt.nodes.new("ShaderNodeTexWave"); wt.wave_type = "BANDS"; wt.bands_direction = "X"; wt.inputs["Scale"].default_value = 0.9
wt.inputs["Distortion"].default_value = 0.0
nt.links.new(tc.outputs["Object"], wt.inputs["Vector"])
ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[0].color = (0.02, 0.05, 0.07, 1)
ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = (*YEL, 1)
nt.links.new(wt.outputs["Fac"], ramp.inputs["Fac"])
G = val(nt, 0.2); G.label = "CELLG"
mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; nt.links.new(G.outputs[0], mul.inputs[0]); mul.inputs[1].default_value = 3.0
emc = nt.nodes.new("ShaderNodeEmission"); nt.links.new(ramp.outputs["Color"], emc.inputs["Color"]); nt.links.new(mul.outputs[0], emc.inputs["Strength"])
trc = nt.nodes.new("ShaderNodeBsdfTransparent"); mxc = nt.nodes.new("ShaderNodeMixShader"); mxc.inputs["Fac"].default_value = 0.0
# fator = intensidade da faixa (so as celulas acesas aparecem)
mfac = nt.nodes.new("ShaderNodeMath"); mfac.operation = "MULTIPLY"; mfac.inputs[1].default_value = 1.0
mr2 = nt.nodes.new("ShaderNodeMapRange"); mr2.inputs["From Min"].default_value = 0.0; mr2.inputs["From Max"].default_value = 1.0; mr2.inputs["To Min"].default_value = 0.25; mr2.inputs["To Max"].default_value = 1.0
nt.links.new(G.outputs[0], mr2.inputs["Value"]); nt.links.new(mr2.outputs["Result"], mxc.inputs["Fac"])
nt.links.new(trc.outputs[0], mxc.inputs[1]); nt.links.new(emc.outputs[0], mxc.inputs[2]); out_to(nt, mxc)
# onda de luz viajando ao longo do corpo
wt.inputs["Phase Offset"].default_value = 0.0
for t, ph in ((0, 0.0), (T.DURATION, -T.DURATION * 3.0)):
    pass
lin()
for t in (0, T.LINES[2][0], T.LINES[2][1], T.DURATION):
    wt.inputs["Phase Offset"].default_value = -t * 2.2; wt.inputs["Phase Offset"].keyframe_insert("default_value", frame=F(t))
bez()
# intensidade: baixa, sobe no S3, pulsa com cada anel
gs = [(0, 0.12)]
for (t, ox, R, d, st) in T.RINGS[:2]:
    gs += [(t - 0.05, 0.12), (t + 0.08, 0.9), (t + 0.5, 0.15)]
gs += [(T.LINES[1][1], 0.15), (T.LINES[2][0] - 0.1, 0.3), (T.LINES[2][0] + 0.6, 1.0), (T.LINES[2][1] - 0.2, 1.0), (T.LINES[2][1] + 0.5, 0.25)]
for (t, ox, R, d, st) in T.RINGS[2:3]:
    gs += [(t - 0.05, 0.25), (t + 0.08, 0.8), (t + 0.5, 0.2)]
gs += [(T.BOLTS[0] - 0.1, 0.2), (T.BOLTS[0] + 0.05, 1.0), (T.BOLTS[1], 1.0), (T.BOLTS[1] + 0.4, 0.2), (T.DURATION, 0.2)]
gs = sorted(gs, key=lambda x: x[0]); seen = []; gs2 = []
for t, v in gs:
    if gs2 and t <= gs2[-1][0]: t = gs2[-1][0] + 0.01
    gs2.append((t, v))
key_val(G, gs2, "BEZIER")
cells = bpy.data.objects.new("Celulas", None)
bm = bmesh.new(); NC = 170
for i in range(NC):
    s = 0.3 + 0.62 * i / (NC - 1); x = -L / 2 + L * s; r = prof(s) * 0.62; fl_ = 1 - s
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=r, radius2=r, depth=0.011, matrix=__import__("mathutils").Matrix.Translation((x, 0, 0)) @ __import__("mathutils").Matrix.Rotation(math.radians(90), 4, "Y"))
me = bpy.data.meshes.new("Celulas"); bm.to_mesh(me); bm.free(); cells = bpy.data.objects.new("Celulas", me); link(cells); cells.data.materials.append(cm)
add_wave(cells); cells.parent = eel

# luz de cabeca (cabeca = x local +2.0)
hl = bpy.data.lights.new("Cabeca", "POINT"); hl.color = (0.3, 0.85, 1.0); hl.energy = 20; hl.shadow_soft_size = 0.3
hlo = link(bpy.data.objects.new("Cabeca", hl)); hlo.parent = eel; hlo.location = (2.1, 0, 0)
spikes = [(0, 20)]
for (t, ox, R, d, st) in T.RINGS:
    spikes += [(t - 0.04, 20), (t + 0.06, 900 * st), (t + 0.6, 40)]
spikes += [(T.BOLTS[0] - 0.05, 40), (T.BOLTS[0] + 0.04, 3000), (T.BOLTS[1], 1500), (T.BOLTS[1] + 0.3, 40), (T.DURATION, 40)]
spikes = sorted(spikes, key=lambda x: x[0])
cur = -1; bez()
for t, e in spikes:
    fr = max(F(t), cur + 1); cur = fr; hl.energy = e; hl.keyframe_insert("energy", frame=fr)

# ======================= ANEIS DE PULSO (esferas fresnel) =======================
ring_m, nt, b = new_mat("Pulso"); set_blend(ring_m)
try: ring_m.use_backface_culling = False
except Exception: pass
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
oi = nt.nodes.new("ShaderNodeObjectInfo"); tco = nt.nodes.new("ShaderNodeTexCoord")
sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tco.outputs["Object"], sx.inputs[0])
ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; nt.links.new(sx.outputs["X"], ab.inputs[0])
inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0; nt.links.new(ab.outputs[0], inv.inputs[1]); inv.use_clamp = True
pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.0; nt.links.new(inv.outputs[0], pw.inputs[0])
sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(oi.outputs["Color"], sep.inputs[0])
m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; nt.links.new(pw.outputs[0], m1.inputs[0]); nt.links.new(sep.outputs[0], m1.inputs[1])
em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.1, 0.8, 1.0, 1); m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.inputs[1].default_value = 2.5
nt.links.new(m1.outputs[0], m2.inputs[0]); nt.links.new(m2.outputs[0], em.inputs["Strength"])
trr = nt.nodes.new("ShaderNodeBsdfTransparent"); mxr = nt.nodes.new("ShaderNodeMixShader")
mcl = nt.nodes.new("ShaderNodeMath"); mcl.operation = "MINIMUM"; mcl.inputs[1].default_value = 1.0; nt.links.new(m1.outputs[0], mcl.inputs[0]); nt.links.new(mcl.outputs[0], mxr.inputs["Fac"])
nt.links.new(trr.outputs[0], mxr.inputs[1]); nt.links.new(em.outputs[0], mxr.inputs[2]); out_to(nt, mxr)
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=1.0, depth=2.0, end_fill_type="NOTHING", rotation=(0, math.radians(90), 0)); rb = bpy.context.object
bpy.ops.object.transform_apply(rotation=True); rb.data.materials.append(ring_m)
for p in rb.data.polygons: p.use_smooth = True
rings = []
lin()
lin()
for (t, ox, R, d, st) in T.RINGS:
    o = rb.copy(); o.data = rb.data; link(o); o.location = (ox + 0.1, 0, T.EEL_Z)
    for tt, s_, col in ((0, 0.01, 0.0), (t - 0.02, 0.01, 0.0), (t, 0.05, st), (t + d * 0.15, R * 0.15, st), (t + d, R, 0.0), (T.DURATION + 5, R, 0.0)):
        o.scale = (0.45, s_, s_); o.color = (col, col, col, 1)
        o.keyframe_insert("scale", frame=F(tt)); o.keyframe_insert("color", frame=F(tt))
    rings.append(o)
bpy.data.objects.remove(rb)
bez()

# ======================= PEIXE =======================
fish = bpy.data.objects.new("Peixe", None); link(fish); fish.location = T.FISH
fm, nt, b = new_mat("Peixe"); set_blend(fm)
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
NEON = val(nt, 0.0); NEON.label = "NEON"
pr = nt.nodes.new("ShaderNodeBsdfPrincipled"); pr.inputs["Base Color"].default_value = (0.02, 0.03, 0.035, 1); pr.inputs["Roughness"].default_value = 0.7
mxn, emn = xray_nodes(nt, AMBER, 3.2, 0.25)
mf = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(NEON.outputs[0], mf.inputs["Fac"]); nt.links.new(pr.outputs[0], mf.inputs[1]); nt.links.new(mxn.outputs[0], mf.inputs[2]); out_to(nt, mf)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0); fb = bpy.context.object; fb.name = "PeixeCorpo"; fb.scale = (0.5, 0.13, 0.2); fb.data.materials.append(fm); fb.parent = fish
for p in fb.data.polygons: p.use_smooth = True
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.2, radius2=0.01, depth=0.34); ft = bpy.context.object; ft.name = "PeixeCauda"; ft.rotation_euler = (0, math.radians(90), math.radians(45)); ft.scale = (1.0, 0.25, 1.0)
ft.location = (-0.55, 0, 0); ft.data.materials.append(fm); ft.parent = fish
bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.12, radius2=0.01, depth=0.22); fd = bpy.context.object; fd.name = "PeixeDorsal"; fd.rotation_euler = (math.radians(90), 0, math.radians(90)); fd.scale = (1, 0.2, 1)
fd.location = (0.0, 0, 0.2); fd.data.materials.append(fm); fd.parent = fish
for sy in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022); e = bpy.context.object; e.parent = fish; e.location = (0.36, sy * 0.1, 0.05); e.data.materials.append(emit_mat("OlhoP", (1, 1, 1), 2))
_r2 = T.RINGS[1][0]; hit = _r2 + (T.FISH[0] - T.head_x(_r2)) / 6.5 * 2.6
neon = [(0, 0), (hit - 0.05, 0), (hit, 1), (hit + 0.22, 0.0), (hit + 0.38, 1), (hit + 0.7, 0.0), (T.TREMOR[0] - 0.12, 0), (T.TREMOR[0], 1), (T.DURATION, 1)]
key_val(NEON, neon, "LINEAR")
# tremor (cada frame) e paralisia
cst(); random.seed(5)
f0, f1 = F(T.TREMOR[0]), F(T.TREMOR[1])
for fr in range(f0, f1 + 1):
    a = random.uniform(0.012, 0.03) * (0.5 + (fr - f0) / (f1 - f0))
    fish.location = (T.FISH[0] + random.uniform(-a, a), T.FISH[1] + random.uniform(-a, a), T.FISH[2] + random.uniform(-a, a))
    fish.rotation_euler = (random.uniform(-0.1, 0.1), random.uniform(-0.05, 0.05), random.uniform(-0.12, 0.12))
    fish.keyframe_insert("location", frame=fr); fish.keyframe_insert("rotation_euler", frame=fr)
# pequeno tremor no impacto do primeiro pulso
for k, fr in enumerate(range(F(hit), F(hit) + 8)):
    fish.location = (T.FISH[0] + random.uniform(-0.015, 0.015), T.FISH[1], T.FISH[2] + random.uniform(-0.012, 0.012)); fish.keyframe_insert("location", frame=fr)
lin()
fish.location = T.FISH; fish.rotation_euler = (0, 0, 0)
for fr in (1, F(hit) + 9, f1 + 1):
    fish.keyframe_insert("location", frame=fr); fish.keyframe_insert("rotation_euler", frame=fr)
# flutua imovel apos a descarga e e engolido
fish.location = (T.FISH[0], T.FISH[1], T.FISH[2] + 0.08); fish.keyframe_insert("location", frame=F(T.SWALLOW - 0.4))
fish.location = (T.head_x(T.SWALLOW) - 0.15, T.FISH[1], T.EEL_Z - 0.0); fish.keyframe_insert("location", frame=F(T.SWALLOW + 0.15))
fish.scale = (1, 1, 1); fish.keyframe_insert("scale", frame=F(T.SWALLOW)); fish.scale = (0.001, 0.001, 0.001); fish.keyframe_insert("scale", frame=F(T.SWALLOW + 0.18))
bez()

# ======================= RAIOS (descarga) =======================
bolt_m = emit_mat("Raio", (0.75, 0.95, 1.0), 40)
def bolt(p0, p1, seed, nseg=14, jit=0.16):
    rnd = random.Random(seed)
    pts = []
    for i in range(nseg + 1):
        u = i / nseg; p = Vector(p0).lerp(Vector(p1), u); j = jit * math.sin(math.pi * u) + 0.01
        pts.append(p + Vector((rnd.uniform(-j, j) * 0.4, rnd.uniform(-j, j) * 0.3, rnd.uniform(-j, j))))
    cu = bpy.data.curves.new("raio", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.014; cu.bevel_resolution = 2
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, v in zip(sp.points, pts): p.co = (v.x, v.y, v.z, 1)
    o = bpy.data.objects.new("Raio", cu); link(o); o.data.materials.append(bolt_m); return o
bolts = []
nb = int(round((T.BOLTS[1] - T.BOLTS[0]) / 0.1))
for i in range(nb):
    t = T.BOLTS[0] + i * 0.1; hx = T.head_x(t) + 0.12
    p0 = (hx, 0.0, T.EEL_Z); p1 = (T.FISH[0] - 0.35, T.FISH[1], T.FISH[2] + 0.02)
    for k in range(2):
        o = bolt(p0, p1, i * 7 + k); bolts.append((o, t))
cst()
for o, t in bolts:
    o.hide_render = True; o.keyframe_insert("hide_render", frame=1)
    o.hide_render = False; o.keyframe_insert("hide_render", frame=F(t))
    o.hide_render = True; o.keyframe_insert("hide_render", frame=F(t) + 3)
bez()

# ======================= S2: MEDIDOR DE VOLTAGEM =======================
BX, BY, BZ0, BH = -0.6, -2.6, -0.7, 2.2
def box(name, x0, x1, y0, y1, z0, z1, m):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = ((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); link(o); o.data.materials.append(m); return o
frm_m, nt, b = new_mat("MedidorVidro"); set_blend(frm_m)
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
mxg, _ = xray_nodes(nt, CYAN, 1.6, 0.05); out_to(nt, mxg)
box("MedidorQuadro", BX - 0.2, BX + 0.2, BY - 0.12, BY + 0.12, BZ0 - 0.04, BZ0 + BH + 0.04, frm_m)
bar_m, nt, b = new_mat("Barra")
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
oi = nt.nodes.new("ShaderNodeObjectInfo"); emb = nt.nodes.new("ShaderNodeEmission"); emb.inputs["Strength"].default_value = 1.4
nt.links.new(oi.outputs["Color"], emb.inputs["Color"]); out_to(nt, emb)
bar = box("MedidorBarra", BX - 0.14, BX + 0.14, BY - 0.07, BY + 0.07, 0.0, BH, bar_m)
bar.location = (0, 0, BZ0); bar.scale = (1, 1, 0.001)
t0, t1 = T.LINES[1][0] + 0.5, T.LINES[1][0] + 3.0
bez()
for t, s_, col in ((0, 0.001, (0.0, 0.7, 1.0)), (t0, 0.001, (0.0, 0.7, 1.0)), (t0 + 0.9, 0.55, (0.0, 0.9, 1.0)), (t1 - 0.6, 0.9, (1.0, 0.8, 0.1)), (t1, 1.0, (1.0, 0.25, 0.04)), (T.DURATION, 1.0, (1.0, 0.25, 0.04))):
    bar.scale = (1, 1, s_); bar.color = (*col, 1); bar.keyframe_insert("scale", frame=F(t)); bar.keyframe_insert("color", frame=F(t))
bar.location = (0, 0, BZ0)
lin()
for k, fr in enumerate(range(F(t1), F(t1) + 14)):
    bar.location = (random.uniform(-0.012, 0.012), 0, BZ0); bar.keyframe_insert("location", frame=fr)
bar.location = (0, 0, BZ0); bar.keyframe_insert("location", frame=F(t1) + 14); bar.keyframe_insert("location", frame=1)
bez()
cst()
for ob in (bar, [o for o in bpy.data.objects if o.name.startswith("MedidorQuadro")][0]):
    ob.hide_render = True; ob.keyframe_insert("hide_render", frame=1)
    ob.hide_render = False; ob.keyframe_insert("hide_render", frame=F(T.LINES[1][0]))
    ob.hide_render = True; ob.keyframe_insert("hide_render", frame=F(T.LINES[1][1]) + 1)
bez()
bpy.ops.object.text_add(); tx = bpy.context.object; tx.data.body = "860 V"; tx.data.size = 0.42; tx.data.align_x = "CENTER"; tx.data.extrude = 0.01
tx.rotation_euler = (math.radians(90), 0, 0); tx.location = (BX, BY, BZ0 + BH + 0.28); tx.data.materials.append(emit_mat("Txt", (1.0, 0.85, 0.4), 5))
cst()
tx.hide_render = True; tx.keyframe_insert("hide_render", frame=1)
tx.hide_render = False; tx.keyframe_insert("hide_render", frame=F(t1)); tx.hide_render = True; tx.keyframe_insert("hide_render", frame=F(T.LINES[1][1] - 0.3))
bez()

# ======================= S4: FILEIRA DE CELULAS EM SERIE =======================
ZC = 8.0; NCEL = 8; SP = 0.42
cell_m = objcolor_emit_mat("CelulaMacro", 7.0)
shell_m, nt, b = new_mat("CelulaCasca"); set_blend(shell_m)
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
mxs, _ = xray_nodes(nt, CYAN, 1.8, 0.1); out_to(nt, mxs)
t_start = T.LINES[3][0] + 0.45; dt = (T.LINES[3][1] - T.LINES[3][0] - 1.2) / NCEL
cell_objs = []
for i in range(NCEL):
    x = (i - (NCEL - 1) / 2) * SP
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.17, depth=0.26, rotation=(0, math.radians(90), 0), location=(x, 0, ZC)); co = bpy.context.object
    co.data.materials.append(cell_m)
    for p in co.data.polygons: p.use_smooth = True
    sh = bpy.context.object.copy(); sh.data = co.data.copy(); link(sh); sh.data.materials.clear(); sh.data.materials.append(shell_m); sh.scale = (1.03, 1.12, 1.12)
    ti = t_start + i * dt
    cst()
    co.color = (0.03, 0.04, 0.05, 1); co.keyframe_insert("color", frame=1)
    bez()
    co.color = (0.03, 0.04, 0.05, 1); co.keyframe_insert("color", frame=F(ti) - 1)
    co.color = (1.0, 0.95, 0.35, 1); co.keyframe_insert("color", frame=F(ti) + 2)
    co.color = (1.0, 0.8, 0.1, 1); co.keyframe_insert("color", frame=F(ti) + 12)
    cell_objs.append((co, ti, x))
    if i < NCEL - 1:
        a = bolt((x + 0.14, 0, ZC), (x + SP - 0.14, 0, ZC), 100 + i, nseg=6, jit=0.06); a.data.bevel_depth = 0.01
        cst(); a.hide_render = True; a.keyframe_insert("hide_render", frame=1)
        a.hide_render = False; a.keyframe_insert("hide_render", frame=F(ti) + 3); a.hide_render = True; a.keyframe_insert("hide_render", frame=F(ti) + 9)
        bez()
# + e - (neon, discretos)
for sym, xo in (("−", -(NCEL - 1) / 2 * SP - 0.1), ("+", (NCEL - 1) / 2 * SP + 0.1)):
    bpy.ops.object.text_add(); s_ = bpy.context.object; s_.data.body = sym; s_.data.size = 0.26; s_.data.align_x = "CENTER"; s_.data.extrude = 0.01
    s_.rotation_euler = (math.radians(90), 0, 0); s_.location = (xo, 0, ZC + 0.34); s_.data.materials.append(emit_mat("Sinal", (1.0, 0.85, 0.3), 5))
# luz acumulada
al = bpy.data.lights.new("AcumLuz", "POINT"); al.color = (1.0, 0.85, 0.4); al.shadow_soft_size = 0.4
alo = link(bpy.data.objects.new("AcumLuz", al)); alo.location = (0, -1.0, ZC + 0.4)
bez()
for i in range(NCEL + 1):
    al.energy = 10 + 220 * i / NCEL; al.keyframe_insert("energy", frame=F(t_start + i * dt))

# ======================= LUZES =======================
root = bpy.data.objects.new("Root", None); link(root); root.location = (2, 0, 0)
def area(name, loc, energy, size, color, tgt=None):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = size; ld.color = color
    o = link(bpy.data.objects.new(name, ld)); o.location = loc
    c = o.constraints.new("TRACK_TO"); c.target = tgt or root; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"; o.visible_glossy = False; return o
area("Key", (1.0, -5.0, 5.0), 500, 6.0, (0.7, 0.9, 1.0))
area("Fill", (6.0, -6.0, 0.5), 120, 6.0, (0.6, 0.85, 1.0))
area("Rim", (3.0, 5.0, 3.0), 400, 5.0, (0.3, 0.8, 1.0))
mroot = bpy.data.objects.new("RootMacro", None); link(mroot); mroot.location = (0, 0, ZC)
area("KeyM", (-1.5, -3.5, ZC + 3.0), 120, 2.5, (0.7, 0.9, 1.0), mroot)
area("RimM", (1.5, 3.0, ZC + 1.5), 160, 2.5, (0.3, 0.8, 1.0), mroot)

# ======================= CAMERA =======================
tgt = link(bpy.data.objects.new("CamTarget", None))
cd = bpy.data.cameras.new("Cam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36
cd.dof.use_dof = True; cd.dof.focus_object = None; cd.dof.aperture_fstop = 4.0
cam = link(bpy.data.objects.new("Cam", cd)); sc.camera = cam
c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
bez()
for t, p, tg, Ln in T.CAM:
    fr = F(t); cam.location = p; tgt.location = tg; cd.lens = Ln
    cam.keyframe_insert("location", frame=fr); tgt.keyframe_insert("location", frame=fr); cd.keyframe_insert("lens", frame=fr)
    cd.dof.focus_distance = (Vector(p) - Vector(tg)).length; cd.dof.keyframe_insert("focus_distance", frame=fr)
def fcs(id_):
    ad = id_.animation_data; a = ad.action
    try:
        yield from a.fcurves
    except AttributeError:
        for L in a.layers:
            for st in L.strips:
                cb = st.channelbag(ad.action_slot)
                if cb: yield from cb.fcurves
cuts = {F(T.LINES[i][1]) for i in range(6)}
for ob in (cam, tgt, cd):
    for fc in fcs(ob):
        for kp in fc.keyframe_points:
            if int(round(kp.co[0])) in cuts: kp.interpolation = "CONSTANT"
cd.clip_start = 0.05; cd.clip_end = 80
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "scene.blend"))
print("scene.blend salvo; frames", T.TOTAL_FRAMES)
