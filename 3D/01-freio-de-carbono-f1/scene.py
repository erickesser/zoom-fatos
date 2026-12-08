"""scene.py - constroi a cena 3D do freio de carbono (le timeline.py) e salva scene.blend."""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
random.seed(7)

# ---------- limpeza ----------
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
    sc.eevee.use_raytracing = True
    sc.eevee.taa_render_samples = 48
except Exception as e:
    print("eevee:", e)
sc.view_settings.view_transform = "AgX"
looks = [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items]
for lk in ("AgX - Medium High Contrast", "Medium High Contrast"):
    if lk in looks:
        sc.view_settings.look = lk; break
sc.view_settings.exposure = -0.4
sc.render.image_settings.file_format = "PNG"
prefs = bpy.context.preferences.edit


# ---------- helpers ----------
def lin(): prefs.keyframe_new_interpolation_type = "LINEAR"
def bez(): prefs.keyframe_new_interpolation_type = "BEZIER"


def mat(name, base=(0.02, 0.02, 0.025), rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*base, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return m, bsdf, nt


def ring_mesh(name, r0, r1, z0, z1, N=128):
    bm = bmesh.new()

    def circ(r, z):
        return [bm.verts.new((r * math.cos(2 * math.pi * i / N), r * math.sin(2 * math.pi * i / N), z)) for i in range(N)]

    def band(a, b, flip=False):
        for i in range(N):
            j = (i + 1) % N
            q = [a[i], a[j], b[j], b[i]]
            bm.faces.new(q[::-1] if flip else q)
    band(circ(r0, z1), circ(r1, z1), True)    # face frontal (+Z)
    band(circ(r0, z0), circ(r1, z0), False)   # face traseira
    band(circ(r1, z0), circ(r1, z1), True)    # parede externa
    band(circ(r0, z0), circ(r0, z1), False)   # parede interna
    bm.normal_update()
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob


def box_mesh(name, x0, x1, y0, y1, z0, z1):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 if v.co.x < 0 else x1
        v.co.y = y0 if v.co.y < 0 else y1
        v.co.z = z0 if v.co.z < 0 else z1
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob


def parent(child, par):
    bpy.context.view_layer.update()   # regra: update ANTES de parentar
    child.parent = par


def kf_node(node, series, interp="BEZIER"):
    (lin if interp == "LINEAR" else bez)()
    for t, v in series:
        node.outputs[0].default_value = v
        node.outputs[0].keyframe_insert("default_value", frame=T.f(t))
    bez()


def add_wipe(nt, bsdf):
    """Faz o material dissolver por varredura em X (corte tecnico). Retorna o node Value WIPE."""
    nodes, links = nt.nodes, nt.links
    outn = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ"); links.new(tc.outputs["Object"], sep.inputs[0])
    wv = nodes.new("ShaderNodeValue"); wv.label = "WIPE"
    sub = nodes.new("ShaderNodeMath"); sub.operation = "SUBTRACT"
    links.new(sep.outputs["X"], sub.inputs[0]); links.new(wv.outputs[0], sub.inputs[1])
    mm = nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.use_clamp = True; mm.inputs[1].default_value = 7.0
    links.new(sub.outputs[0], mm.inputs[0])
    inv = nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    links.new(mm.outputs[0], inv.inputs[1])
    tr = nodes.new("ShaderNodeBsdfTransparent"); mix = nodes.new("ShaderNodeMixShader")
    links.new(inv.outputs[0], mix.inputs[0])            # 0 => BSDF (visivel), 1 => transparente
    links.new(bsdf.outputs["BSDF"], mix.inputs[1]); links.new(tr.outputs["BSDF"], mix.inputs[2])
    links.new(mix.outputs[0], outn.inputs["Surface"])
    return wv


heat_nodes, wipe_nodes = [], []


def carbon_material(name, wipe=False, base=(0.018, 0.018, 0.022), rough=0.55, hot=True, emis=1.1):
    m, bsdf, nt = mat(name, base, rough, 0.25)
    nodes, links = nt.nodes, nt.links
    noise = nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 260; noise.inputs["Detail"].default_value = 6
    bump = nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.18
    links.new(noise.outputs["Fac"], bump.inputs["Height"]); links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if hot:
        tc = nodes.new("ShaderNodeTexCoord")
        hv = nodes.new("ShaderNodeValue"); hv.label = "HEAT"; heat_nodes.append(hv)
        r = nodes.new("ShaderNodeVectorMath"); r.operation = "LENGTH"; links.new(tc.outputs["Object"], r.inputs[0])
        rr = nodes.new("ShaderNodeMapRange"); rr.clamp = True
        rr.inputs["From Min"].default_value = 0.30; rr.inputs["From Max"].default_value = 1.0
        rr.inputs["To Min"].default_value = 0.55; rr.inputs["To Max"].default_value = 1.0
        links.new(r.outputs["Value"], rr.inputs["Value"])
        mul = nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
        links.new(hv.outputs[0], mul.inputs[0]); links.new(rr.outputs["Result"], mul.inputs[1])
        ramp = nodes.new("ShaderNodeValToRGB"); cr = ramp.color_ramp
        cr.elements[0].position = 0.0; cr.elements[0].color = (0, 0, 0, 1)
        cr.elements[1].position = 1.0; cr.elements[1].color = (1.0, 0.30, 0.03, 1)
        e = cr.elements.new(0.30); e.color = (0.30, 0.012, 0.0, 1)
        e = cr.elements.new(0.62); e.color = (0.9, 0.12, 0.008, 1)
        links.new(mul.outputs[0], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        st = nodes.new("ShaderNodeMath"); st.operation = "MULTIPLY"; st.inputs[1].default_value = emis
        links.new(mul.outputs[0], st.inputs[0]); links.new(st.outputs[0], bsdf.inputs["Emission Strength"])
    if wipe:
        try: m.surface_render_method = "DITHERED"
        except Exception: pass
        wipe_nodes.append(add_wipe(nt, bsdf))
    return m


# ---------- hierarquia do disco ----------
root = bpy.data.objects.new("DiscRoot", None); sc.collection.objects.link(root); root.rotation_euler = (math.pi / 2, 0, 0)
spin = bpy.data.objects.new("DiscSpin", None); sc.collection.objects.link(spin); parent(spin, root)

m_carbon = carbon_material("Carbono")
m_front = carbon_material("CarbonoFront", wipe=True)
m_vane = carbon_material("Vane", base=(0.03, 0.03, 0.035), rough=0.6, emis=0.5)
m_hub = carbon_material("Hub", base=(0.05, 0.05, 0.055), rough=0.35, hot=False)
back = ring_mesh("PlacaTras", 0.45, 1.0, -0.07, -0.025); back.data.materials.append(m_carbon)
front = ring_mesh("PlacaFrente", 0.45, 1.0, 0.025, 0.07); front.data.materials.append(m_front)
hubring = ring_mesh("AnelHub", 0.30, 0.47, -0.075, 0.075); hubring.data.materials.append(m_hub)
bell = ring_mesh("Sino", 0.0, 0.30, -0.075, 0.03, 96); bell.data.materials.append(m_hub)

# palhetas radiais (canais de ventilacao)
bm = bmesh.new(); NV = 72
for i in range(NV):
    a = 2 * math.pi * i / NV
    g = bmesh.ops.create_cube(bm, size=1.0)
    for v in g["verts"]:
        x = 0.47 if v.co.x < 0 else 0.99
        y = 0.017 * (1 if v.co.y > 0 else -1)
        z = 0.027 * (1 if v.co.z > 0 else -1)
        v.co = Vector((x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z))
me = bpy.data.meshes.new("Palhetas"); bm.to_mesh(me); bm.free()
vanes = bpy.data.objects.new("Palhetas", me); sc.collection.objects.link(vanes); vanes.data.materials.append(m_vane)

# furos de ventilacao (discos escuros na face frontal)
bm = bmesh.new()
for r, n in ((0.60, 54), (0.72, 66), (0.84, 78), (0.95, 90)):
    for i in range(n):
        a = 2 * math.pi * (i + 0.5 * (r > 0.7)) / n
        c = Vector((r * math.cos(a), r * math.sin(a), 0.0705))
        vs = [bm.verts.new(c + Vector((0.0085 * math.cos(2 * math.pi * k / 10), 0.0085 * math.sin(2 * math.pi * k / 10), 0))) for k in range(10)]
        bm.faces.new(vs)
me = bpy.data.meshes.new("Furos"); bm.to_mesh(me); bm.free()
holes = bpy.data.objects.new("Furos", me); sc.collection.objects.link(holes)
mh, bh, nth = mat("Furo", (0.0, 0.0, 0.0), 0.9); holes.data.materials.append(mh)
try: mh.surface_render_method = "DITHERED"
except Exception: pass
wipe_nodes.append(add_wipe(nth, bh))
for o in (back, front, hubring, bell, vanes, holes): parent(o, spin)

# ---------- pinca e pastilhas (fixas no root) ----------
m_cal, bc, _ = mat("Pinca", (0.30, 0.30, 0.32), 0.38, 0.9)
for n, *c in [("PincaFrente", 0.56, 1.06, -0.17, 0.17, 0.115, 0.26), ("PincaTras", 0.56, 1.06, -0.17, 0.17, -0.26, -0.115),
              ("PincaPonte", 0.99, 1.08, -0.17, 0.17, -0.26, 0.26)]:
    o = box_mesh(n, *c); o.data.materials.append(m_cal); parent(o, root)
m_pad, bp, _ = mat("Pastilha", (0.012, 0.012, 0.014), 0.8, 0.0)
pads = []
for sgn in (1, -1):
    o = box_mesh("Pastilha%+d" % sgn, 0.60, 0.97, -0.15, 0.15, -0.022, 0.022)
    o.data.materials.append(m_pad); parent(o, root); pads.append((o, sgn))
bez()
for o, sgn in pads:
    for t, v in T.PAD_PRESS:
        o.location.z = sgn * (0.185 - 0.093 * v)   # aberta 0.185 -> toque 0.092
        o.keyframe_insert("location", index=2, frame=T.f(t))

# ---------- animacoes do disco ----------
lin()
ang = 0.0; last = 0.0
for t, w in T.SPIN:
    ang += (t - last) * w if t > last else 0
    last = t
    spin.rotation_euler.z = -ang; spin.keyframe_insert("rotation_euler", index=2, frame=T.f(t))
bez()
for hv in heat_nodes: kf_node(hv, T.HEAT)
for wv in wipe_nodes: kf_node(wv, [(0, -1.25), (T.CUT[0], -1.25), (T.CUT[1], 1.25), (T.DURATION, 1.25)])

# ---------- faiscas sutis (pastilhas no disco frio) ----------
m_sp, bs, _ = mat("Faisca", (1, 0.6, 0.2), 0.3)
bs.inputs["Emission Color"].default_value = (1.0, 0.55, 0.15, 1); bs.inputs["Emission Strength"].default_value = 8
t0 = T.BEATS["pads_cold"][0] + 1.0
for k in range(14):
    me = bpy.data.meshes.new("fm%d" % k); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.007); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("Faisca%d" % k, me); o.data.materials.append(m_sp); sc.collection.objects.link(o); parent(o, root)
    ts = t0 + random.uniform(0, 5.5); life = random.uniform(0.35, 0.6)
    p0 = Vector((0.95, random.uniform(-0.1, 0.1), 0.0)); vx, vy = random.uniform(0.2, 0.7), random.uniform(-0.2, 0.5)
    lin()
    o.scale = (0, 0, 0); o.keyframe_insert("scale", frame=1)
    for s in (0, 0.5, 1.0):
        d = s * life
        o.location = p0 + Vector((vx * d, vy * d - 2.2 * d * d, 0)); o.scale = (1, 1, 1) if s < 1 else (0, 0, 0)
        o.keyframe_insert("location", frame=T.f(ts + d)); o.keyframe_insert("scale", frame=T.f(ts + d))
    bez()

# ---------- fluxo de ar (azul -> laranja) ----------
m_air, ba, nta = mat("Ar", (1, 1, 1), 0.4)
oi = nta.nodes.new("ShaderNodeObjectInfo")
nta.links.new(oi.outputs["Color"], ba.inputs["Emission Color"]); ba.inputs["Emission Strength"].default_value = 2.2
nta.links.new(oi.outputs["Color"], ba.inputs["Base Color"])
sph = bpy.data.meshes.new("ArM"); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.014); bm.to_mesh(sph); bm.free(); sph.materials.append(m_air)
NP, TR = 80, 1.6
BLUE, ORG = (0.35, 0.75, 1.0, 1), (1.0, 0.35, 0.06, 1)
for k in range(NP):
    o = bpy.data.objects.new("Ar%d" % k, sph); sc.collection.objects.link(o); parent(o, spin)
    th0 = 2 * math.pi * (k % 72) / 72 + random.uniform(-0.02, 0.02); phase = random.uniform(0, TR)
    lin()
    o.scale = (0.01, 0.01, 0.01); o.keyframe_insert("scale", frame=1)
    t = T.AIR[0] + phase * 0.5
    while t + TR < T.DURATION - 0.05:
        N = 9
        for s in range(N + 1):
            u = s / N; r = 0.30 + 0.78 * (u ** 1.35); th = th0 - 0.9 * u
            o.location = (r * math.cos(th), r * math.sin(th), 0.0)
            o.scale = (1.5, 1.5, 1.5) if 0 < s < N else (0.01, 0.01, 0.01)
            o.color = [BLUE[i] + (ORG[i] - BLUE[i]) * min(1, max(0, (u - 0.35) / 0.6)) for i in range(4)]
            for p in ("location", "scale", "color"): o.keyframe_insert(p, frame=T.f(t + u * TR))
        t += TR + random.uniform(0.0, 0.25)
    bez()

# ---------- luz de 3 pontos + mundo ----------
w = bpy.data.worlds.new("Mundo"); sc.world = w
try: w.use_nodes = True
except Exception: pass
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Strength"].default_value = 1.0
# fundo de estudio: halo azul-grafite suave atras do assunto + vinheta escura (espaco negativo preservado)
wn, wl = w.node_tree.nodes, w.node_tree.links
wtc = wn.new("ShaderNodeTexCoord"); wsub = wn.new("ShaderNodeVectorMath"); wsub.operation = "SUBTRACT"; wsub.inputs[1].default_value = (0.5, 0.56, 0.0)
wl.new(wtc.outputs["Window"], wsub.inputs[0])
wsc = wn.new("ShaderNodeVectorMath"); wsc.operation = "MULTIPLY"; wsc.inputs[1].default_value = (0.5625, 1.0, 0.0)   # compensa 9:16 (halo circular)
wl.new(wsub.outputs[0], wsc.inputs[0])
wln = wn.new("ShaderNodeVectorMath"); wln.operation = "LENGTH"; wl.new(wsc.outputs[0], wln.inputs[0])
wmr = wn.new("ShaderNodeMapRange"); wmr.clamp = True; wmr.inputs["From Min"].default_value = 0.0; wmr.inputs["From Max"].default_value = 0.55
wl.new(wln.outputs["Value"], wmr.inputs["Value"])
wcr = wn.new("ShaderNodeValToRGB"); cr_ = wcr.color_ramp
cr_.elements[0].position = 0.0; cr_.elements[0].color = (0.085, 0.115, 0.16, 1)
e_ = cr_.elements.new(0.45); e_.color = (0.022, 0.03, 0.045, 1)
cr_.elements[-1].position = 1.0; cr_.elements[-1].color = (0.003, 0.004, 0.006, 1)
wl.new(wmr.outputs["Result"], wcr.inputs["Fac"]); wl.new(wcr.outputs["Color"], bg.inputs["Color"])


def area(name, loc, energy, size, color):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = size; ld.color = color
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o); o.location = loc
    c = o.constraints.new("TRACK_TO"); c.target = root; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    o.visible_glossy = False
    return o


area("Key", (-3.2, -5.0, 3.0), 900, 4.0, (1.0, 0.96, 0.9))
area("Fill", (4.0, -5.0, 0.2), 180, 5.0, (0.8, 0.88, 1.0))
area("Rim", (0.5, 3.5, 2.5), 1400, 3.0, (1.0, 0.62, 0.25))

# ---------- CARRO DE F1 (abertura: 0 -> TCUT) ----------
K = 7.14                      # escala: roda real (0.33 m) -> disco de raio 1.0 da cena do freio
FR = 0.36 * K                 # raio do pneu
col_car = bpy.data.collections.new("Carro"); sc.collection.children.link(col_car)
fade_nodes = []; car_mats = []


def fade_mat(m):
    nt = m.node_tree; out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    src = out.inputs["Surface"].links[0].from_socket
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mix = nt.nodes.new("ShaderNodeMixShader"); fv = nt.nodes.new("ShaderNodeValue"); fv.label = "FADE"
    nt.links.new(fv.outputs[0], mix.inputs[0]); nt.links.new(src, mix.inputs[1]); nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    try: m.surface_render_method = "BLENDED"
    except Exception: pass
    fade_nodes.append(fv); return m


def cmat(name, base, rough=0.4, metal=0.0, coat=0.0):
    m, b, nt = mat(name, base, rough, metal)
    if coat:
        try: b.inputs["Coat Weight"].default_value = coat
        except Exception: pass
    car_mats.append(m); return m


def to_car(o, par=None):
    for c in list(o.users_collection): c.objects.unlink(o)
    col_car.objects.link(o)
    if par is not None: parent(o, par)
    return o


def ellipsoid(name, c, r, m, par):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * r[0] * K, v.co.y * r[1] * K, v.co.z * r[2] * K))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); o.location = (c[0] * K, c[1] * K, c[2] * K); o.data.materials.append(m); sc.collection.objects.link(o); return to_car(o, par)


def cbox(name, x0, x1, y0, y1, z0, z1, m, par):
    o = box_mesh(name, x0 * K, x1 * K, y0 * K, y1 * K, z0 * K, z1 * K); o.data.materials.append(m); return to_car(o, par)


def cyl(name, loc, r, depth, axis, m, par, r2=None, seg=64):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=(r if r2 is None else r2), depth=depth)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); o.location = loc
    o.rotation_euler = {"x": (0, math.pi / 2, 0), "y": (-math.pi / 2, 0, 0)}[axis]   # "x": eixo do cilindro = X do pivo? ver abaixo
    o.data.materials.append(m); sc.collection.objects.link(o); return to_car(o, par)


paint = cmat("Tinta", (0.55, 0.012, 0.012), 0.22, 0.2, 1.0)
white = cmat("Branco", (0.7, 0.7, 0.72), 0.35)
blk = cmat("PretoCarro", (0.012, 0.012, 0.014), 0.5, 0.3)
tire_m = cmat("Pneu", (0.01, 0.01, 0.011), 0.85)
alu = cmat("Aro", (0.35, 0.35, 0.37), 0.3, 0.9)
cover_m = cmat("Tampa", (0.025, 0.025, 0.03), 0.4, 0.5)
yellow = cmat("Amarelo", (0.8, 0.55, 0.02), 0.4)
helm = cmat("Capacete", (0.75, 0.75, 0.78), 0.2, 0.0, 1.0)

rig = bpy.data.objects.new("CarRig", None); col_car.objects.link(rig); rig.location = (0, 0.8 * K, 0)   # roda dianteira direita com cubo na origem
# carroceria v2: perfis em loft (superelipses), suspensao, asas multielemento, halo em curva, pneus com ombro e faixa de composto
import mathutils


def loft(name, secs, m, par, M=36, subsurf=1):
    """secs: lista de (x, cy, cz, hw, hh, n)  -> malha fechada em K"""
    bm = bmesh.new(); rings = []
    for (x, cy, cz, hw, hh, n) in secs:
        ring = []
        for i in range(M):
            a = 2 * math.pi * i / M; c, s = math.cos(a), math.sin(a)
            px = hw * math.copysign(abs(c) ** (2.0 / n), c); pz = hh * math.copysign(abs(s) ** (2.0 / n), s)
            ring.append(bm.verts.new(((x) * K, (cy + px) * K, (cz + pz) * K)))
        rings.append(ring)
    for r in range(len(rings) - 1):
        for i in range(M):
            j = (i + 1) % M
            bm.faces.new((rings[r][i], rings[r][j], rings[r + 1][j], rings[r + 1][i]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); o.data.materials.append(m); sc.collection.objects.link(o)
    if subsurf:
        md = o.modifiers.new("ss", "SUBSURF"); md.levels = subsurf; md.render_levels = subsurf
    return to_car(o, par)


def rod(name, p0, p1, r, m, par):
    a = Vector(p0) * K; b = Vector(p1) * K; d = b - a
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r * K, radius2=r * K, depth=d.length)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = (a + b) / 2; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.data.materials.append(m); sc.collection.objects.link(o); return to_car(o, par)


paint2 = cmat("TintaMetalica", (0.50, 0.008, 0.01), 0.18, 0.55, 1.0)
carbon = cmat("CarbonoCarro", (0.015, 0.015, 0.017), 0.32, 0.4)
# monocoque + nariz (um unico loft continuo)
loft("Monocoque", [(1.78, 0, -0.13, 0.025, 0.025, 2.4), (1.55, 0, -0.12, 0.05, 0.045, 2.4), (1.1, 0, -0.10, 0.10, 0.08, 2.4), (0.55, 0, -0.05, 0.16, 0.13, 2.5),
                   (0.10, 0, 0.02, 0.22, 0.20, 2.6), (-0.35, 0, 0.06, 0.26, 0.24, 2.6), (-0.9, 0, 0.10, 0.25, 0.26, 2.4), (-1.5, 0, 0.14, 0.18, 0.24, 2.3)], paint2, rig)
# caixa de ar / cobertura do motor
loft("CoberturaMotor", [(-0.85, 0, 0.30, 0.04, 0.05, 2.2), (-1.0, 0, 0.36, 0.15, 0.24, 2.3), (-1.7, 0, 0.36, 0.14, 0.22, 2.3), (-2.6, 0, 0.26, 0.09, 0.15, 2.3), (-3.55, 0, 0.14, 0.03, 0.07, 2.2)], paint2, rig)
# sidepods (garrafa de coca) — lado esquerdo e direito
for s in (-1, 1):
    loft("Sidepod%d" % s, [(-0.20, s * 0.40, -0.02, 0.05, 0.10, 2.4), (-0.55, s * 0.43, 0.0, 0.13, 0.18, 2.4), (-1.3, s * 0.43, 0.02, 0.19, 0.22, 2.5),
                           (-2.1, s * 0.37, 0.0, 0.16, 0.18, 2.4), (-2.9, s * 0.25, -0.01, 0.10, 0.11, 2.3), (-3.5, s * 0.14, 0.02, 0.05, 0.06, 2.2)], paint2, rig)
    # entrada de ar escura do sidepod
    loft("Entrada%d" % s, [(-0.17, s * 0.40, -0.02, 0.045, 0.085, 2.4), (-0.24, s * 0.40, -0.02, 0.05, 0.095, 2.4)], carbon, rig, subsurf=0)
# assoalho com difusor ascendente
cbox("Assoalho", -2.7, 0.75, -0.74, 0.74, -0.285, -0.255, carbon, rig)
cbox("Difusor", -3.75, -2.7, -0.42, 0.42, -0.26, -0.20, carbon, rig)
for s in (-1, 1): cbox("Bargeboard%d" % s, -0.15, 0.55, s * 0.50 - 0.006, s * 0.50 + 0.006, -0.26, 0.05, carbon, rig)
# asa dianteira: 3 elementos + placas laterais + pilones
for k, (x0, x1, z, ww) in enumerate(((1.42, 1.86, -0.255, 0.95), (1.50, 1.80, -0.215, 0.92), (1.56, 1.76, -0.175, 0.88))):
    cbox("AsaDianteira%d" % k, x0, x1, -ww, ww, z, z + 0.012, carbon if k < 2 else paint2, rig)
for s in (-1, 1):
    cbox("PlacaDianteira%d" % s, 1.40, 1.88, s * 0.95 - 0.012, s * 0.95 + 0.012, -0.28, -0.07, paint2, rig)
    cbox("Pilone%d" % s, 1.50, 1.58, s * 0.09 - 0.008, s * 0.09 + 0.008, -0.24, -0.11, carbon, rig)
# asa traseira
for k, (x0, x1, z, ww) in enumerate(((-3.95, -3.55, 0.60, 0.52), (-3.92, -3.60, 0.69, 0.52), (-3.90, -3.64, 0.77, 0.52))):
    cbox("AsaTraseira%d" % k, x0, x1, -ww, ww, z, z + 0.012, carbon if k == 0 else paint2, rig)
for s in (-1, 1): cbox("PlacaTraseira%d" % s, -4.0, -3.5, s * 0.53 - 0.012, s * 0.53 + 0.012, 0.10, 0.84, paint2, rig)
cbox("PilarTraseiro", -3.78, -3.68, -0.02, 0.02, 0.05, 0.60, carbon, rig)
cbox("LuzTraseira", -3.62, -3.58, -0.06, 0.06, 0.20, 0.30, cmat("LuzChuva", (0.9, 0.02, 0.02), 0.3), rig)
# cockpit, capacete e halo (curva com bevel)
ellipsoid("Cockpit", (-0.42, 0, 0.255), (0.40, 0.17, 0.05), carbon, rig)
ellipsoid("Capacete", (-0.55, 0, 0.30), (0.12, 0.10, 0.11), helm, rig)
ellipsoid("Apoio", (-0.95, 0, 0.34), (0.20, 0.12, 0.12), carbon, rig)
cu = bpy.data.curves.new("Halo", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.016 * K; cu.bevel_resolution = 4
for pts in ([(0.40, 0, 0.20), (0.34, 0, 0.30), (0.32, 0, 0.42)],
            [(0.32, 0, 0.42), (0.10, -0.12, 0.45), (-0.30, -0.19, 0.42), (-0.62, -0.19, 0.34)],
            [(0.32, 0, 0.42), (0.10, 0.12, 0.45), (-0.30, 0.19, 0.42), (-0.62, 0.19, 0.34)]):
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p_, q in zip(sp.points, pts): p_.co = (q[0] * K, q[1] * K, q[2] * K, 1)
halo = bpy.data.objects.new("Halo", cu); cu.materials.append(carbon); sc.collection.objects.link(halo); to_car(halo, rig)
# espelhos
for s in (-1, 1): cbox("Espelho%d" % s, 0.0, 0.10, s * 0.33 - 0.07 * 0 - 0.04, s * 0.33 + 0.04, 0.26, 0.30, carbon, rig)
# suspensao (bracos) para as 4 rodas
for (wx, wy) in ((0.0, -0.80), (0.0, 0.80), (-3.45, -0.78), (-3.45, 0.78)):
    sg = 1 if wy > 0 else -1; hub = (wx, wy - sg * 0.12, 0.0)
    for (cx_, cz_) in ((wx + 0.28, 0.03), (wx - 0.28, 0.0)):
        rod("Braco", (cx_, sg * 0.25, cz_ + 0.02), (hub[0], hub[1], hub[2] + 0.04), 0.011, carbon, rig)
        rod("Braco", (cx_, sg * 0.25, cz_ - 0.10), (hub[0], hub[1], hub[2] - 0.05), 0.011, carbon, rig)

# rodas: pneu com ombro (revolucao), faixa de composto, aro, tampa e porca
wheel_spin = []
band_m = cmat("FaixaComposto", (0.75, 0.02, 0.02), 0.5)
for nm, wx, wy, ww in (("FD", 0.0, -0.8, 0.30), ("FE", 0.0, 0.8, 0.30), ("TD", -3.45, -0.78, 0.40), ("TE", -3.45, 0.78, 0.40)):
    side = -1 if wy < 0 else 1
    pivot = bpy.data.objects.new("Roda" + nm, None); col_car.objects.link(pivot); pivot.location = (wx * K, wy * K, 0); parent(pivot, rig)
    W2 = ww * K / 2
    prof = [(0.60, -1.0), (0.78, -1.0), (0.92, -0.96), (0.985, -0.82), (1.0, -0.55), (1.0, 0.55), (0.985, 0.82), (0.92, 0.96), (0.78, 1.0), (0.60, 1.0)]
    bm = bmesh.new(); NS = 72; rr = []
    for (rf, yf) in prof:
        rr.append([bm.verts.new((FR * rf * math.cos(2 * math.pi * i / NS), W2 * yf, FR * rf * math.sin(2 * math.pi * i / NS))) for i in range(NS)])
    for a in range(len(rr) - 1):
        for i in range(NS):
            j = (i + 1) % NS; bm.faces.new((rr[a][i], rr[a][j], rr[a + 1][j], rr[a + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Pneu" + nm); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new("Pneu" + nm, me); o.data.materials.append(tire_m); sc.collection.objects.link(o); to_car(o, pivot)
    # faixa colorida no flanco externo
    rb = ring_mesh("Faixa" + nm, FR * 0.74, FR * 0.80, -0.01, 0.01, 96); rb.data.materials.append(band_m)
    rb.rotation_euler = (math.pi / 2, 0, 0); rb.location = (0, side * W2 * 0.985, 0); to_car(rb, pivot)
    # aro metalico + tampa de carbono levemente abaulada + porca central
    ra = ring_mesh("Aro" + nm, FR * 0.585, FR * 0.64, -0.03, 0.03, 96); ra.data.materials.append(alu)
    ra.rotation_euler = (math.pi / 2, 0, 0); ra.location = (0, side * (W2 * 0.96), 0); to_car(ra, pivot)
    cv = ellipsoid("Tampa" + nm, (0, 0, 0), (1, 1, 1), cover_m, pivot)
    cv.scale = (FR * 0.60 / K, 0.16 * 0 + 0.12, FR * 0.60 / K); cv.scale = (FR * 0.60 / K, 0.5 / K, FR * 0.60 / K); cv.location = (0, side * W2 * 0.78, 0)
    cyl("Porca" + nm, (0, side * W2 * 0.98, 0), 0.05 * K, 0.07, "y", yellow, pivot, seg=24)
    wheel_spin.append(pivot)


# disco de freio de verdade dentro da roda dianteira direita (mesmos dados/materiais do freio)
root2 = bpy.data.objects.new("DiscRootCar", None); col_car.objects.link(root2); root2.rotation_euler = (math.pi / 2, 0, 0)
spin2 = bpy.data.objects.new("DiscSpinCar", None); col_car.objects.link(spin2); parent(spin2, root2)
for o in (back, front, hubring, bell, vanes, holes):
    c = o.copy(); col_car.objects.link(c); parent(c, spin2)
lin()
spin2.rotation_euler.z = 0; spin2.keyframe_insert("rotation_euler", index=2, frame=1)
spin2.rotation_euler.z = -0.9 * T.TCUT; spin2.keyframe_insert("rotation_euler", index=2, frame=T.f(T.TCUT))
for p in wheel_spin:
    p.rotation_euler.y = 0; p.keyframe_insert("rotation_euler", index=1, frame=1)
    p.rotation_euler.y = 26.0 * T.TCUT; p.keyframe_insert("rotation_euler", index=1, frame=T.f(T.TCUT))
bez()

# pista: asfalto, zebra vermelha/branca e linha — a textura rola sob o carro (velocidade)
gm, gb, gnt = mat("Pista", (0.02, 0.02, 0.022), 0.7); car_mats.append(gm)
ground = bpy.data.objects.new("Pista", bpy.data.meshes.new("pista")); bmg = bmesh.new()
vs = [bmg.verts.new(v) for v in ((-900, -300, -FR), (900, -300, -FR), (900, 300, -FR), (-900, 300, -FR))]
bmg.faces.new(vs); bmg.to_mesh(ground.data); bmg.free(); ground.data.materials.append(gm); sc.collection.objects.link(ground); to_car(ground)
gn, gl = gnt.nodes, gnt.links
tcg = gn.new("ShaderNodeTexCoord"); mp = gn.new("ShaderNodeMapping"); gl.new(tcg.outputs["Object"], mp.inputs["Vector"])
sepg = gn.new("ShaderNodeSeparateXYZ"); gl.new(mp.outputs[0], sepg.inputs[0])
wave = gn.new("ShaderNodeTexWave"); wave.wave_type = "BANDS"; wave.bands_direction = "X"; wave.wave_profile = "SAW"
wave.inputs["Scale"].default_value = 0.07; wave.inputs["Distortion"].default_value = 0.0
gl.new(mp.outputs[0], wave.inputs["Vector"])
cr = gn.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"; cr.color_ramp.elements[0].color = (0.6, 0.02, 0.02, 1)
e = cr.color_ramp.elements.new(0.5); e.color = (0.8, 0.8, 0.82, 1)
gl.new(wave.outputs["Fac"], cr.inputs["Fac"])


def band(y0, y1):
    a = gn.new("ShaderNodeMath"); a.operation = "GREATER_THAN"; a.inputs[1].default_value = y0; gl.new(sepg.outputs["Y"], a.inputs[0])
    b = gn.new("ShaderNodeMath"); b.operation = "LESS_THAN"; b.inputs[1].default_value = y1; gl.new(sepg.outputs["Y"], b.inputs[0])
    m_ = gn.new("ShaderNodeMath"); m_.operation = "MULTIPLY"; gl.new(a.outputs[0], m_.inputs[0]); gl.new(b.outputs[0], m_.inputs[1]); return m_


kerb = band(-27.0, -21.0); line = band(-20.5, -19.6)
mix1 = gn.new("ShaderNodeMix"); mix1.data_type = "RGBA"; mix1.inputs["A"].default_value = (0.02, 0.02, 0.022, 1)
gl.new(kerb.outputs[0], mix1.inputs["Factor"]); gl.new(cr.outputs["Color"], mix1.inputs["B"])
mix2 = gn.new("ShaderNodeMix"); mix2.data_type = "RGBA"; mix2.inputs["B"].default_value = (0.8, 0.8, 0.82, 1)
gl.new(line.outputs[0], mix2.inputs["Factor"]); gl.new(mix1.outputs["Result"], mix2.inputs["A"]); gl.new(mix2.outputs["Result"], gb.inputs["Base Color"])
lin(); VEL_U = 60.0 * K
for t_, xv in ((0, 0.0), (T.TCUT, VEL_U * T.TCUT)):
    mp.inputs["Location"].default_value = (xv, 0, 0); mp.inputs["Location"].keyframe_insert("default_value", index=0, frame=T.f(t_))
bez()
# postes ao fundo que passam rapido
posts = bpy.data.objects.new("Postes", None); col_car.objects.link(posts)
pm = cmat("Poste", (0.04, 0.04, 0.045), 0.6, 0.3)
for i in range(32):
    o = box_mesh("Poste%d" % i, -2, 2, -2, 2, 0, 9); o.data.materials.append(pm); to_car(o, posts)
    o.location = (-1500 + i * 95, 42, -FR)
lin()
posts.location = (0, 0, 0); posts.keyframe_insert("location", index=0, frame=1)
posts.location = (-VEL_U * T.TCUT, 0, 0); posts.keyframe_insert("location", index=0, frame=T.f(T.TCUT))
bez()
for m in car_mats: fade_mat(m)
for fv in fade_nodes: kf_node(fv, [(0, 0.0), (T.TCUT - 0.7, 0.0), (T.TCUT - 0.12, 1.0), (T.DURATION, 1.0)])
# luzes do carro
ctgt = bpy.data.objects.new("CarLightTarget", None); col_car.objects.link(ctgt); ctgt.location = (-8, 0, -1)
for nm, loc, en, size, colr in (("CarKey", (-10, -48, 36), 90000, 28, (1.0, 0.96, 0.9)), ("CarFill", (36, -34, 6), 22000, 28, (0.75, 0.85, 1.0)), ("CarRim", (-30, 30, 20), 40000, 20, (1.0, 0.65, 0.3))):
    ld = bpy.data.lights.new(nm, "AREA"); ld.energy = en; ld.size = size; ld.color = colr
    o = bpy.data.objects.new(nm, ld); col_car.objects.link(o); o.location = loc; o.visible_glossy = False
    c = o.constraints.new("TRACK_TO"); c.target = ctgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"

# colecao do freio + alternancia por corte (constante) em TCUT
col_fr = bpy.data.collections.new("Freio"); sc.collection.children.link(col_fr)
for o in list(sc.collection.objects):
    if o.type == "LIGHT" or o.name in ("CamTarget", "Cam"): continue
    sc.collection.objects.unlink(o); col_fr.objects.link(o)
prefs.keyframe_new_interpolation_type = "CONSTANT"
fc = T.f(T.TCUT)
for coll, (a, b) in ((col_fr, (True, False)), (col_car, (False, True))):
    for ob in coll.objects:
        ob.hide_render = a; ob.keyframe_insert("hide_render", frame=1)
        ob.hide_render = b; ob.keyframe_insert("hide_render", frame=fc)
bez()
try: sc.render.use_motion_blur = True
except Exception: pass


# ---------- camera ----------
tgt = bpy.data.objects.new("CamTarget", None); sc.collection.objects.link(tgt)
cd = bpy.data.cameras.new("Cam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36
cd.dof.use_dof = True; cd.dof.focus_object = tgt; cd.dof.aperture_fstop = 4.0; cd.shift_y = -0.06
cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam); sc.camera = cam
c = cam.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
bez()
for t, p, tg, L in T.CAM:
    fr = T.f(t); cam.location = p; tgt.location = tg; cd.lens = L
    cam.keyframe_insert("location", frame=fr); tgt.keyframe_insert("location", frame=fr); cd.keyframe_insert("lens", frame=fr)
cd.clip_start = 0.05; cd.clip_end = 60

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "scene.blend"))
print("scene.blend salvo; frames", T.TOTAL_FRAMES)
