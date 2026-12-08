"""scene.py - O Misterio do Aco de Damasco (Wootz). Uma Collection por cena + Collection_Global. Le timeline.py.
Uso: blender -b --threads 12 -P gpu.py -P scene.py"""
import bpy, bmesh, math, os, sys, random, importlib
from mathutils import Vector, Matrix, noise as mn
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
importlib.reload(T)
from blocos import *
random.seed(21)
F = T.f
BG, CIANO = lin("#05070B"), lin("#00F0FF")
BRANCOAZ = lin("#BFE9FF")


# ================================================================ base + compositor
def build_base():
    sc = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for coll in list(bpy.data.collections): bpy.data.collections.remove(coll)
    sc.render.resolution_x, sc.render.resolution_y = T.RES; sc.render.fps = T.FPS
    sc.frame_start, sc.frame_end = 1, T.TOTAL_FRAMES
    try: sc.render.engine = "BLENDER_EEVEE"
    except TypeError: sc.render.engine = "BLENDER_EEVEE_NEXT"
    ee = sc.eevee
    for k, v in (("use_raytracing", True), ("use_fast_gi", True), ("use_shadows", True), ("volumetric_tile_size", "8"), ("volumetric_samples", 48),
                 ("volumetric_start", 0.5), ("volumetric_end", 30.0), ("use_volumetric_shadows", False), ("shadow_pool_size", "256")):
        try: setattr(ee, k, v)
        except Exception as e: print("eevee", k, e)
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    sc.render.motion_blur_position = "START"            # nao mistura quadros atraves do corte seco
    sc.view_settings.view_transform = "AgX"
    try: sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError as e: print("look", e)
    sc.render.image_settings.file_format = "PNG"
    w = bpy.data.worlds.new("Forja"); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputWorld"); mix = nt.nodes.new("ShaderNodeMixShader")
    fundo = nt.nodes.new("ShaderNodeBackground"); fundo.inputs["Color"].default_value = (*BG, 1)
    amb = nt.nodes.new("ShaderNodeBackground"); lp = nt.nodes.new("ShaderNodeLightPath")
    tc = nt.nodes.new("ShaderNodeTexCoord"); no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1.9
    rp = nt.nodes.new("ShaderNodeValToRGB"); e = rp.color_ramp.elements
    e[0].position = 0.40; e[0].color = (0.008, 0.012, 0.022, 1); e[1].position = 0.70; e[1].color = (0.34, 0.40, 0.50, 1)
    e2 = e.new(0.30); e2.color = (0.16, 0.05, 0.012, 1)
    L(tc.outputs["Generated"], no.inputs["Vector"]); L(no.outputs["Fac"], rp.inputs["Fac"]); L(rp.outputs[0], amb.inputs["Color"])
    L(lp.outputs["Is Camera Ray"], mix.inputs["Fac"]); L(amb.outputs[0], mix.inputs[1]); L(fundo.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs["Surface"])
    col("Collection_Global")
    for n in T.CENAS + [T.CENA7]: col(n)
    build_compositor()


def build_compositor():
    """Render -> Glare (Fog Glow, threshold 0.9) -> Exposicao -> Alpha Over (logo do canal) -> saida."""
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new("Comp_ZoomFatos", "CompositorNodeTree"); sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers"); gl = ng.nodes.new("CompositorNodeGlare")
    gl.inputs["Type"].default_value = "Fog Glow"; gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = 0.9; gl.inputs["Strength"].default_value = 0.5; gl.inputs["Size"].default_value = 0.55
    gl.name = "Glare"
    im = ng.nodes.new("CompositorNodeImage"); logo = os.path.join(HERE, "build", "caps", "logo.png")
    im.image = bpy.data.images.load(logo); im.image.pack()
    sl = ng.nodes.new("CompositorNodeScale"); sl.name = "LogoScale"
    over = ng.nodes.new("CompositorNodeAlphaOver"); go = ng.nodes.new("NodeGroupOutput")
    L = ng.links.new
    L(rl.outputs["Image"], gl.inputs["Image"]); L(im.outputs["Image"], sl.inputs["Image"])
    ex = ng.nodes.new("CompositorNodeExposure"); ex.name = "Clarao"
    L(gl.outputs["Image"], ex.inputs["Image"]); L(ex.outputs[0], over.inputs["Background"]); L(sl.outputs["Image"], over.inputs["Foreground"]); L(over.outputs[0], go.inputs[0])
    sc.render.use_compositing = True


def build_camera():
    sc = bpy.context.scene; g = col("Collection_Global")
    tgt = link(bpy.data.objects.new("CamAlvo", None), g)
    cd = bpy.data.cameras.new("Cam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36
    cd.dof.use_dof = True
    cam = link(bpy.data.objects.new("Cam", cd), g); sc.camera = cam
    k = cam.constraints.new("TRACK_TO"); k.target = tgt; k.track_axis = "TRACK_NEGATIVE_Z"; k.up_axis = "UP_Y"
    cuts = set()
    for a, b, keys in T.SEGS:
        f0 = 1 if a == 0 else F(a) + 1; f1 = F(b) if b < T.DURATION else T.TOTAL_FRAMES
        for idx, (t, p, tg, lens, fstop) in enumerate(keys):
            fr = f0 if idx == 0 else (f1 if idx == len(keys) - 1 else F(t))
            cam.location = p; tgt.location = tg; cd.lens = lens
            cd.dof.focus_distance = (Vector(p) - Vector(tg)).length; cd.dof.aperture_fstop = fstop
            cam.keyframe_insert("location", frame=fr); tgt.keyframe_insert("location", frame=fr)
            cd.keyframe_insert("lens", frame=fr)
            cd.dof.keyframe_insert("focus_distance", frame=fr); cd.dof.keyframe_insert("aperture_fstop", frame=fr)
        cuts.add(f1)
    for ob in (cam, tgt, cd):
        for fc in fcs(ob):
            for kp in fc.keyframe_points:
                if int(round(kp.co[0])) in cuts: kp.interpolation = "CONSTANT"
    # clarao curto na passagem macro -> micro
    sc.view_settings.exposure = -0.3
    ex = sc.compositing_node_group.nodes["Clarao"].inputs["Exposure"]
    for t, e in ((0.0, 0.0), (T.MICRO - 0.35, 0.0), (T.MICRO - 0.02, 1.7), (T.MICRO + 0.06, 1.2), (T.MICRO + 0.5, 0.0), (T.DURATION, 0.0)):
        ex.default_value = e; ex.keyframe_insert("default_value", frame=F(t))
    cd.clip_start = 0.02; cd.clip_end = 70
    sc.frame_set(1)


# ================================================================ comuns
def area(c, name, loc, target, energy, color, size=2.0, size_y=None, glossy=True):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.color = color; l.size = size
    if size_y: l.shape = "RECTANGLE"; l.size_y = size_y
    o = link(bpy.data.objects.new(name, l), c); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_glossy = glossy
    return o


def point(c, name, loc, energy, color, radius=0.3):
    l = bpy.data.lights.new(name, "POINT"); l.energy = energy; l.color = color; l.shadow_soft_size = radius
    o = link(bpy.data.objects.new(name, l), c); o.location = loc; return o


def key_val(sock, pairs):
    for t, v in pairs:
        sock.default_value = v; sock.keyframe_insert("default_value", frame=F(t))


def emis(name, color, strength):
    """Emissao com forca animavel no no 'S'."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1)
    s = nt.nodes.new("ShaderNodeValue"); s.name = "S"; s.outputs[0].default_value = strength
    L(s.outputs[0], em.inputs["Strength"]); L(em.outputs[0], out.inputs["Surface"]); return m


class NT:
    """atalho para montar nos."""
    def __init__(s, m): s.nt = m.node_tree
    def n(s, tipo, **inp):
        no = s.nt.nodes.new(tipo)
        for k, v in inp.items(): no.inputs[k.replace("_", " ")].default_value = v
        return no
    def l(s, a, b): s.nt.links.new(a, b)
    def math(s, op, a, b=None):
        no = s.nt.nodes.new("ShaderNodeMath"); no.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): no.inputs[i].default_value = v
            else: s.nt.links.new(v, no.inputs[i])
        return no.outputs[0]
    def vmath(s, op, a, b=None, scale=None):
        no = s.nt.nodes.new("ShaderNodeVectorMath"); no.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, tuple): no.inputs[i].default_value = v
            else: s.nt.links.new(v, no.inputs[i])
        if scale is not None: no.inputs["Scale"].default_value = scale
        return no.outputs[0]
    def mr(s, v, a, b, c, d):
        no = s.nt.nodes.new("ShaderNodeMapRange"); s.nt.links.new(v, no.inputs["Value"])
        for k, x in (("From Min", a), ("From Max", b), ("To Min", c), ("To Max", d)): no.inputs[k].default_value = x
        return no.outputs[0]
    def ramp(s, v, stops):
        no = s.nt.nodes.new("ShaderNodeValToRGB"); e = no.color_ramp.elements
        while len(e) < len(stops): e.new(0.5)
        for i, (p, c) in enumerate(stops): e[i].position = p; e[i].color = (*c, 1)
        s.nt.links.new(v, no.inputs["Fac"]); return no.outputs[0]


# ================================================================ aco wootz
def damasco(name, micro=False):
    """PBR: Wave distorcida por Noise -> Base Color, Roughness 0.15-0.35 e Bump. Usa o atributo 'rest' (nao escorrega ao envergar)."""
    m = pbr(name, (0.3, 0.32, 0.35), 0.25, 0.95); k = NT(m); b = principled(m)
    at_ = k.n("ShaderNodeAttribute"); at_.attribute_name = "rest"; P = at_.outputs["Vector"]
    S = k.vmath("MULTIPLY", P, (0.55, 1.6, 1.0))
    n1 = k.n("ShaderNodeTexNoise", Scale=1.7, Detail=3.0); k.l(S, n1.inputs["Vector"])
    d1 = k.vmath("SCALE", k.vmath("SUBTRACT", n1.outputs["Color"], (0.5, 0.5, 0.5)), scale=0.85)
    n2 = k.n("ShaderNodeTexNoise", Scale=7.5, Detail=2.0); k.l(S, n2.inputs["Vector"])
    d2 = k.vmath("SCALE", k.vmath("SUBTRACT", n2.outputs["Color"], (0.5, 0.5, 0.5)), scale=0.16)
    W = k.vmath("ADD", k.vmath("ADD", S, d1), d2)

    def wave(sc, dist):
        w = k.n("ShaderNodeTexWave"); w.wave_type = "BANDS"; w.bands_direction = "Z"
        w.inputs["Scale"].default_value = sc; w.inputs["Distortion"].default_value = dist
        w.inputs["Detail"].default_value = 3.0; w.inputs["Detail Scale"].default_value = 1.6
        k.l(W, w.inputs["Vector"]); return w.outputs["Fac"]
    a = wave(3.7, 6.0); c = wave(9.0, 10.0)
    mix = k.math("ADD", k.math("MULTIPLY", a, 0.62), k.math("MULTIPLY", c, 0.38))
    grain = k.n("ShaderNodeTexNoise", Scale=60.0, Detail=4.0); k.l(P, grain.inputs["Vector"])
    mix = k.math("ADD", mix, k.mr(grain.outputs["Fac"], 0.3, 0.7, -0.07, 0.07))
    k.l(k.ramp(mix, [(0.34, (0.045, 0.052, 0.062)), (0.50, (0.12, 0.135, 0.155)), (0.64, (0.40, 0.42, 0.45))]), b.inputs["Base Color"])
    k.l(k.mr(mix, 0.35, 0.65, 0.35, 0.16), b.inputs["Roughness"])
    bu = k.n("ShaderNodeBump", Strength=0.22, Distance=0.015); k.l(mix, bu.inputs["Height"]); k.l(bu.outputs[0], b.inputs["Normal"])
    if micro:   # veios ciano que aparecem no mergulho
        vo = k.n("ShaderNodeTexVoronoi", Scale=14.0); vo.feature = "DISTANCE_TO_EDGE"; k.l(W, vo.inputs["Vector"])
        line = k.mr(vo.outputs["Distance"], 0.0, 0.035, 1.0, 0.0)
        s = k.n("ShaderNodeValue"); s.name = "S"; s.outputs[0].default_value = 0.0
        b.inputs["Emission Color"].default_value = (*CIANO, 1); k.l(k.math("MULTIPLY", line, s.outputs[0]), b.inputs["Emission Strength"])
    return m


def mat_tensao():
    """linhas de tensao: pulsos ciano que correm ao longo da lamina. 'S' = intensidade, 'PH' = fase."""
    m = bpy.data.materials.new("Tensao"); m.use_nodes = True; m.node_tree.nodes.clear(); k = NT(m)
    out = k.n("ShaderNodeOutputMaterial"); mix = k.n("ShaderNodeMixShader"); tr = k.n("ShaderNodeBsdfTransparent")
    em = k.n("ShaderNodeEmission", Strength=5.0); em.inputs["Color"].default_value = (*CIANO, 1)
    at_ = k.n("ShaderNodeAttribute"); at_.attribute_name = "rest"; sep = k.n("ShaderNodeSeparateXYZ"); k.l(at_.outputs["Vector"], sep.inputs[0])
    ph = k.n("ShaderNodeValue"); ph.name = "PH"; s = k.n("ShaderNodeValue"); s.name = "S"; s.outputs[0].default_value = 0.0
    wave = k.math("SINE", k.math("SUBTRACT", k.math("MULTIPLY", sep.outputs["X"], 4.2), ph.outputs[0]))
    p = k.math("POWER", k.math("ADD", k.math("MULTIPLY", wave, 0.5), 0.5), 5.0)
    fac = k.math("MULTIPLY", k.math("ADD", p, 0.12), s.outputs[0])
    k.l(fac, mix.inputs["Fac"]); k.l(tr.outputs[0], mix.inputs[1]); k.l(em.outputs[0], mix.inputs[2]); k.l(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"; return m


def blade_dims(u):
    zc = -0.15 + 0.66 * u ** 2.3
    tp = 1.0 if u < 0.7 else max(0.0, 1 - ((u - 0.7) / 0.3) ** 1.7)
    w = (0.58 + 0.17 * math.sin(math.pi * min(u / 0.86, 1.0) * 0.75)) * (0.015 + 0.985 * tp)
    th = (0.12 - 0.055 * u) * (0.1 + 0.9 * tp ** 0.5)
    return zc, w, th


# (altura relativa: +0.5 dorso .. -0.5 fio, meia-espessura relativa) - canal (fuller) e chanfro do fio
SECAO = [(0.50, 0.30), (0.47, 0.46), (0.37, 0.50), (0.31, 0.50), (0.27, 0.34), (0.20, 0.34), (0.16, 0.48), (-0.06, 0.44), (-0.17, 0.40), (-0.32, 0.25), (-0.46, 0.07), (-0.5, 0.004)]


def sword(c, name, mats, tensao=None):
    """cimitarra inteira numa malha so (lamina, guarda, punho): o Simple Deform enverga tudo junto."""
    V, Fc, MI = [], [], []

    def add(vs, fs, mi):
        o = len(V); V.extend(vs); Fc.extend([tuple(i + o for i in f) for f in fs]); MI.extend([mi] * len(fs))

    def loft(rings, mi, caps=True):
        n = len(rings[0]); vs = [p for r in rings for p in r]; fs = []
        for i in range(len(rings) - 1):
            for j in range(n):
                q = (j + 1) % n; fs.append((i * n + j, i * n + q, (i + 1) * n + q, (i + 1) * n + j))
        if caps: fs.append(tuple(range(n - 1, -1, -1))); fs.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
        add(vs, fs, mi)

    NX = 460; rings = []
    for i in range(NX + 1):
        u = i / NX; x = -3 + 6 * u; zc, w, th = blade_dims(u)
        rings.append([(x, -h * th, zc + v * w) for v, h in SECAO] + [(x, h * th, zc + v * w) for v, h in reversed(SECAO)])
    loft(rings, 0)
    z0 = blade_dims(0)[0]

    def superel(cx, cz, ry, rz, n=24, p=1.0):
        out = []
        for j in range(n):
            a = 2 * math.pi * j / n; ca, sa = math.cos(a), math.sin(a)
            out.append((cx, ry * math.copysign(abs(ca) ** p, ca), cz + rz * math.copysign(abs(sa) ** p, sa)))
        return out
    loft([superel(-2.86, z0, 0.082, 0.31, p=0.5), superel(-2.985, z0, 0.10, 0.33, p=0.5)], 1)      # virola
    g = []
    for i in range(33):                                                                             # guarda
        v = -1 + i / 16; zz = z0 + 0.66 * v; e = 0.75 + 0.55 * abs(v) ** 8
        cx = -3.06 + 0.09 * v * v; r = 0.085 * e * (1.0 if abs(v) < 0.99 else 0.4)
        g.append([(cx + r * math.cos(a), 1.2 * r * math.sin(a), zz) for a in [2 * math.pi * j / 20 for j in range(20)]])
    loft(g, 1)
    gr = []
    for i in range(121):                                                                            # punho com couro
        u = i / 120; x = -3.13 - 1.12 * u; cz = z0 - 0.17 * u * u
        rid = 1.0 + 0.075 * abs(math.sin(u * math.pi * 17))
        gr.append(list(reversed(superel(x, cz, 0.105 * rid, (0.17 - 0.025 * math.sin(math.pi * u)) * rid, p=0.8))))
    loft(gr, 2)
    pm = []
    for i in range(13):                                                                             # pomo
        u = i / 12; x = -4.23 - 0.30 * u; k_ = math.sin(math.pi * (0.12 + 0.86 * u)) ** 0.7
        pm.append(list(reversed(superel(x, z0 - 0.17 - 0.07 * u, 0.15 * k_, 0.235 * k_, p=0.8))))
    loft(pm, 1)
    if tensao:
        for side in (-1, 1):
            for v0, h0 in ((0.405, 0.515), (0.06, 0.475), (-0.21, 0.375)):
                vs = []; fs = []
                for i in range(221):
                    u = 0.04 + 0.78 * i / 220; x = -3 + 6 * u; zc, w, th = blade_dims(u); zz = zc + v0 * w
                    for dz in (-0.013, 0.013): vs.append((x, side * (h0 * th + 0.006), zz + dz))
                for i in range(220): fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
                add(vs, fs, 3)
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], Fc); me.update()
    for m in mats: me.materials.append(m)
    if tensao: me.materials.append(tensao)
    me.polygons.foreach_set("material_index", MI)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index != 3]); bm.to_mesh(me); bm.free()
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(24))
    a = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    flat = []
    for v in me.vertices: flat.extend(v.co)
    a.data.foreach_set("vector", flat)
    o = obj(name, me, c)
    bv = o.modifiers.new("Chanfro", "BEVEL"); bv.width = 0.006; bv.segments = 2; bv.limit_method = "ANGLE"; bv.angle_limit = math.radians(30)
    return o


def sword_mats(name, micro=False):
    brass = metal("Latao" + name, (0.36, 0.23, 0.075), 0.24, 0.5, 0.5, 9.0, 0.95)
    couro = pbr("Couro" + name, (0.035, 0.017, 0.008), 0.62, 0.0); k = NT(couro)
    tc = k.n("ShaderNodeTexCoord"); no = k.n("ShaderNodeTexNoise", Scale=38.0, Detail=5.0); k.l(tc.outputs["Object"], no.inputs["Vector"])
    bu = k.n("ShaderNodeBump", Strength=0.5, Distance=0.02); k.l(no.outputs["Fac"], bu.inputs["Height"]); k.l(bu.outputs[0], principled(couro).inputs["Normal"])
    return [damasco("Wootz" + name, micro), brass, couro]


def dust(c, name, center, box_, n, color, strength, r=(0.004, 0.014), rise=0.25):
    """poeira/cinza em suspensao: sobe devagar."""
    m = emis(name + "M", color, strength); me = sphere(name + "S", 1.0, m, 1)
    a, b = T.CUT[int(name[-1]) - 1], T.CUT[int(name[-1])]
    for i in range(n):
        p = Vector(center) + Vector([random.uniform(-s, s) for s in box_])
        o = obj("%s_%d" % (name, i), me, c, p); s = random.uniform(*r); o.scale = (s, s, s)
        kf(o, "location", a, p)
        kf(o, "location", b, p + Vector((random.uniform(-.2, .2), random.uniform(-.2, .2), rise * (b - a) * random.uniform(.3, 1))))
        linear(o)


def lights_blade(c, X, tag):
    area(c, "Key" + tag, (X - 3.5, -4.5, 3.0), (X, 0, 0), 230, (0.88, 0.93, 1.0), 2.2)
    area(c, "Fill" + tag, (X + 4.0, -3.5, -2.0), (X, 0, 0), 55, (1.0, 0.62, 0.35), 3.0)
    area(c, "RimF" + tag, (X + 3.2, 2.2, 0.5), (X, 0, 0), 340, (1.0, 0.36, 0.08), 0.5, 4.5)
    area(c, "RimC" + tag, (X - 3.0, 2.0, 2.5), (X, 0, 0), 260, (0.35, 0.62, 1.0), 0.5, 4.0)
    area(c, "Softbox" + tag, (X + 1.2, -6.0, 1.0), (X, 0, 0), {"2": 62, "3": 170}.get(tag, 120), (0.8, 0.86, 1.0), 0.7, 7.0)
    point(c, "Brasa" + tag, (X + 1.5, 1.5, -4.2), 260, (1.0, 0.28, 0.03), 0.8)


# ================================================================ cena 1
def build_c1():
    c = col(T.CENAS[0]); X = X1
    rig = empty("EspadaRig1", (X, 0, 0), c); rig.rotation_euler = (0, math.radians(-68), 0)
    spin = child(empty("EspadaGiro1", (0, 0, 0), c), rig); spin.location = (0, 0, 0)
    o = sword(c, "Espada1", sword_mats("1")); child(o, spin)
    for fr_ in (o, spin): fr_.matrix_parent_inverse = Matrix.Identity(4)
    for t, a in ((0.0, -40), (T.C1B, -6), (T.C1C, 14), (T.CUT[1], 34)):
        spin.rotation_euler = (math.radians(a), 0, 0); spin.keyframe_insert("rotation_euler", frame=F(t))
    lights_blade(c, X, "1")
    fe = area(c, "Feixe1", (X, -1.3, -3), (X, 0, -3), 90, (1.0, 0.95, 0.88), 1.4, 0.12)     # feixe que desliza pelo fio
    fe.rotation_euler = (math.radians(90), math.radians(-68), 0)

    def on_axis(s): return Vector((X + 0.37 * s + 0.35, -1.25, 0.93 * s - 0.15))
    for t, s in ((0.0, -2.4), (T.C1B - 0.03, 2.6), (T.C1B, -2.0), (T.C1C - 0.03, 1.8), (T.C1C, -3.8), (T.CUT[1], 3.4)):
        kf(fe, "location", t, on_axis(s))
    volume(c, "Nevoa1", (X, 1.5, 0), (14, 9, 14), 0.012, (0.55, 0.68, 0.95))
    dust(c, "Po1", (X, 0.5, 0), (3.5, 2.5, 5), 170, (1.0, 0.45, 0.12), 2.2)


# ================================================================ cena 2
def build_c2():
    c = col(T.CENAS[1]); X = X2
    rig = empty("EspadaRig2", (X, 0, 0), c); rig.scale = (1.0, 1.0, 1.22)
    ten = mat_tensao()
    o = sword(c, "Espada2", sword_mats("2"), ten); child(o, rig); o.matrix_parent_inverse = Matrix.Identity(4)
    kf(rig, "rotation_euler", T.CUT[1], (0, math.radians(-68), 0)); kf(rig, "rotation_euler", T.C2B, (0, math.radians(-90), 0))
    kf(rig, "location", T.CUT[1], (X, 0, 0)); kf(rig, "location", T.C2B, (X, 0, 0.45))
    for fc in fcs(rig):
        for p in fc.keyframe_points: p.interpolation = "CONSTANT"
    md = o.modifiers.new("Flexao", "SIMPLE_DEFORM"); md.deform_method = "BEND"; md.deform_axis = "Z"; md.limits = (0.2, 0.99)
    pico = math.radians(64)
    for t, a in ((T.CUT[1], 0), (T.FLEX0, 0), ((T.FLEX0 + T.FLEXP) / 2, pico * 0.55), (T.FLEXP, pico), (T.FLEXP + 0.22, pico * 0.96),
                 (T.FLEXP + 0.46, -pico * 0.16), (T.FLEXP + 0.62, pico * 0.07), (T.FLEX1 - 0.03, 0), (T.CUT[2], 0)):
        md.angle = a; md.keyframe_insert("angle", frame=F(t))
    key_val(ten.node_tree.nodes["S"].outputs[0], [(T.CUT[1], 0), (T.FLEX0 - 0.1, 0), (T.FLEX0 + 0.7, 0.55), (T.FLEXP, 0.95), (T.FLEXP + 0.45, 0.35), (T.CUT[2], 0.0)])
    key_val(ten.node_tree.nodes["PH"].outputs[0], [(T.CUT[1], 0.0), (T.CUT[2], 70.0)]); linear(ten.node_tree)
    lights_blade(c, X, "2")
    fe = area(c, "Feixe2", (X, -1.4, -3), (X, 0, -3), 22, (1.0, 0.95, 0.9), 1.4, 0.14); fe.rotation_euler = (math.radians(90), math.radians(-68), 0)
    kf(fe, "location", T.CUT[1], (X - 0.6, -1.3, -2.8)); kf(fe, "location", T.C2B, (X + 1.2, -1.3, 2.0)); kf(fe, "location", T.CUT[2], (X + 0.3, -1.6, 3.2))
    area(c, "Lado2", (X - 5.0, -1.0, 0.5), (X, 0, 0.3), 110, (0.75, 0.85, 1.0), 0.6, 6.0)
    volume(c, "Nevoa2", (X, 1.5, 0), (16, 11, 15), 0.009, (0.55, 0.68, 0.95))
    dust(c, "Po2", (X, 0.5, 0), (3.5, 3, 5), 150, (1.0, 0.45, 0.12), 2.0)


# ================================================================ cena 3
def nanotube(c, name, pts, R, N, bond_r, atom_r, mat_b, mat_a):
    """favo de mel enrolado ao longo de uma linha curva (pts = (funcao u->Vector, comprimento))."""
    path, L = pts
    b = 2 * math.pi * R / (N * math.sqrt(3)); K = max(4, int(L / (1.5 * b)))

    def pos(s, i):
        u = min(1.0, s / L)
        T_ = (path(min(1, u + 0.002)) - path(max(0, u - 0.002))).normalized()
        ref = Vector((0, 1, 0)) if abs(T_.y) < 0.9 else Vector((1, 0, 0))
        n = (ref - T_ * ref.dot(T_)).normalized(); bi = T_.cross(n); a = 2 * math.pi * i / N
        return path(u) + (n * math.cos(a) + bi * math.sin(a)) * R
    A, B = {}, {}
    for k in range(K):
        off = 0.5 * (k % 2)
        for i in range(N):
            A[k, i] = pos(k * 1.5 * b, i + off); B[k, i] = pos(k * 1.5 * b + b, i + off)
    bonds = []
    for k in range(K):
        for i in range(N):
            bonds.append((A[k, i], B[k, i]))
            if k + 1 < K:
                bonds.append((B[k, i], A[k + 1, i])); bonds.append((B[k, i], A[k + 1, (i - 1) % N if k % 2 == 0 else (i + 1) % N]))
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = bond_r; cu.bevel_resolution = 1
    for p, q in bonds:
        sp = cu.splines.new("POLY"); sp.points.add(1); sp.points[0].co = (*p, 1); sp.points[1].co = (*q, 1)
    cu.materials.append(mat_b); o1 = obj(name + "_lig", cu, c)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=atom_r)
    bm.verts.ensure_lookup_table(); bm.verts.index_update()
    base_v = [v.co.copy() for v in bm.verts]; base_f = [[v.index for v in f.verts] for f in bm.faces]; bm.free()
    V = []; Fc = []
    for p in list(A.values()) + list(B.values()):
        o_ = len(V); V += [p + v for v in base_v]; Fc += [[i + o_ for i in f] for f in base_f]
    o2 = obj(name + "_atm", mesh(name + "_atm", V, Fc, mat_a), c)
    return o1, o2


def curva(p0, d, L, wob, seed):
    d = Vector(d).normalized(); p0 = Vector(p0)

    def f(u):
        w = Vector((mn.noise(Vector((u * 2.1, seed, 0.37))), mn.noise(Vector((u * 2.1, seed, 7.3))), mn.noise(Vector((u * 2.1, seed, 13.9)))))
        return p0 + d * ((u - 0.5) * L) + w * wob
    return f, L


def filamento(c, name, f, r, mat, seg=40):
    return poly(name, [tuple(f[0](i / seg)) for i in range(seg + 1)], r, mat, c)


def rocha(name, r, mat, seed, amp=0.35, sub=3):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    for v in bm.verts:
        n = v.co.normalized()
        v.co *= 1 + amp * mn.noise(n * 1.8 + Vector((seed, 0.31, 0))) * 1.6 + amp * 0.4 * mn.noise(n * 5 + Vector((0.17, seed, 0)))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat); return me


def build_c3():
    c = col(T.CENAS[2]); X = X3
    # macro: superficie do aco e mergulho
    rig = empty("EspadaRig3", (X, 0, 0), c); rig.rotation_euler = (0, math.radians(-68), 0)
    mats = sword_mats("3", micro=True); o = sword(c, "Espada3", mats); child(o, rig); o.matrix_parent_inverse = Matrix.Identity(4); vis(o, T.CUT[2], T.MICRO)
    key_val(mats[0].node_tree.nodes["S"].outputs[0], [(T.CUT[2], 0), (T.C3B + 0.5, 0.0), (T.MICRO - 0.9, 0.7), (T.MICRO, 7.0)])
    lights_blade(c, X, "3")
    vis(area(c, "Macro3", (X - 0.8, -0.9, 0.7), (X, 0, 0), 6, (0.8, 0.9, 1.0), 0.5), T.CUT[2], T.MICRO)
    dust(c, "Po3", (X, -0.5, 0), (2.5, 1.8, 2.5), 90, (0.5, 0.8, 1.0), 1.4, (0.002, 0.007), 0.12)
    # micro: matriz do metal com nanotubos
    giro = empty("GiroMicro", (XM, 0, 0), c)
    hero_b = core_glow("TuboHeroi", lin("#0077C8"), lin("#9FFBFF"), 3.0, 1.6); hero_a = emis("AtomoHeroi", BRANCOAZ, 3.4)
    tb = core_glow("TuboB", lin("#00557F"), CIANO, 1.5, 1.2); ta = emis("AtomoB", CIANO, 1.3)

    def put_(o):
        child(o, giro); o.matrix_parent_inverse = Matrix.Translation((-XM, 0, 0)); vis(o, T.MICRO, T.CUT[3])
    for o_ in nanotube(c, "NanoHeroi", curva((XM + 0.05, -1.2, 0.1), (0.36, 0.12, 1.0), 9.0, 0.35, 3.0), 0.56, 12, 0.017, 0.037, hero_b, hero_a): put_(o_)
    postos = [(-2.4, 0.6, 2.0), (2.5, 1.2, -1.2), (-1.9, 2.6, -3.0), (2.0, 2.2, 3.6), (-3.4, 3.5, 0.0), (3.6, 4.0, 1.5), (0.3, 3.8, -0.4),
              (-0.8, 5.0, 4.5), (1.4, 5.5, -4.6), (-2.9, 1.0, -5.5), (2.9, 0.8, 6.0)]
    for i, p in enumerate(postos):
        d = (random.uniform(-1, 1), random.uniform(-0.35, 0.35), random.uniform(-1, 1))
        for o_ in nanotube(c, "Nano%d" % i, curva((XM + p[0], p[1], p[2]), d, random.uniform(4.5, 7.5), 0.8, i * 4.1), random.uniform(0.17, 0.32), 8, 0.009, 0.019, tb, ta): put_(o_)
    fio = emis("Cementita", lin("#6FB8FF"), 1.1); fio2 = emis("CementitaF", lin("#2B6FAE"), 0.6)
    for i in range(70):
        p = (XM + random.uniform(-5.5, 5.5), random.uniform(-0.2, 7.5), random.uniform(-8, 8))
        f = curva(p, [random.uniform(-1, 1), random.uniform(-.4, .4), random.uniform(-1, 1)], random.uniform(2, 6), 1.1, i * 1.7)
        put_(filamento(c, "Fio%d" % i, f, random.uniform(0.006, 0.022), fio if i % 2 else fio2))
    grao = metal("Matriz", (0.09, 0.115, 0.15), 0.25, 0.5, 0.3, 4.0)
    for i in range(150):
        me = rocha("Grao%d" % i, random.uniform(0.2, 0.75), grao, i * 3.3, 0.3, 2)
        p = (XM + random.uniform(-9, 9), random.uniform(4.0, 12), random.uniform(-11, 11))
        o = obj("Grao%d" % i, me, c, p); o.rotation_euler = (random.random() * 6, random.random() * 6, 0); put_(o)
    for t, a_ in ((T.MICRO, -9), (T.CUT[3], 11)):
        giro.rotation_euler = (0, 0, math.radians(a_)); giro.keyframe_insert("rotation_euler", frame=F(t))
    me = sphere("MoteM", 1.0, emis("MoteMicro", BRANCOAZ, 2.4), 1)
    for i in range(260):
        p = (XM + random.uniform(-5, 5), random.uniform(-3.5, 5), random.uniform(-7, 7)); o = obj("Mote%d" % i, me, c, p)
        s_ = random.uniform(0.006, 0.022); o.scale = (s_, s_, s_); put_(o)
    for nm, loc, e, colr in (("MK", (XM - 4, -5, 4), 450, (0.4, 0.65, 1.0)), ("MR", (XM + 5, 3, -2), 700, (0.1, 0.8, 1.0)), ("MF", (XM + 2, 2, 5), 300, (1.0, 0.5, 0.2))):
        vis(area(c, nm, loc, (XM, 1, 0), e, colr, 3.0), T.MICRO, T.CUT[3])
    volume(c, "NevoaMicro", (XM, 2.5, 0), (20, 14, 22), 0.012, (0.2, 0.55, 0.8))
    vis(bpy.data.objects["NevoaMicro"], T.MICRO, T.CUT[3])


# ================================================================ cenas 4 e 5
def mat_ceramica(tag):
    """ceramica refrataria aspera e rachada; 'S' = brilho das rachaduras."""
    m = pbr("Ceramica" + tag, (0.09, 0.05, 0.032), 0.9, 0.0, spec=0.25); k = NT(m); b = principled(m)
    tc = k.n("ShaderNodeTexCoord"); P = tc.outputs["Object"]
    n1 = k.n("ShaderNodeTexNoise", Scale=2.3, Detail=8.0); k.l(P, n1.inputs["Vector"])
    k.l(k.ramp(n1.outputs["Fac"], [(0.35, (0.022, 0.014, 0.011)), (0.55, (0.085, 0.048, 0.03)), (0.72, (0.19, 0.12, 0.075))]), b.inputs["Base Color"])
    n2 = k.n("ShaderNodeTexNoise", Scale=14.0, Detail=6.0); k.l(P, n2.inputs["Vector"])
    warp = k.vmath("ADD", P, k.vmath("SCALE", k.vmath("SUBTRACT", n1.outputs["Color"], (0.5, 0.5, 0.5)), scale=0.7))
    vo = k.n("ShaderNodeTexVoronoi", Scale=1.9); vo.feature = "DISTANCE_TO_EDGE"; k.l(warp, vo.inputs["Vector"])
    crack = k.mr(vo.outputs["Distance"], 0.0, 0.028, 1.0, 0.0)
    h = k.math("SUBTRACT", k.math("MULTIPLY", n2.outputs["Fac"], 0.55), crack)
    bu = k.n("ShaderNodeBump", Strength=0.9, Distance=0.08); k.l(h, bu.inputs["Height"]); k.l(bu.outputs[0], b.inputs["Normal"])
    sep = k.n("ShaderNodeSeparateXYZ"); k.l(P, sep.inputs[0])
    alto = k.mr(sep.outputs["Z"], -0.4, 1.05, 0.15, 1.0)
    s = k.n("ShaderNodeValue"); s.name = "S"; s.outputs[0].default_value = 2.0
    b.inputs["Emission Color"].default_value = (*lin("#FF4300"), 1)
    k.l(k.math("MULTIPLY", k.math("MULTIPLY", crack, alto), s.outputs[0]), b.inputs["Emission Strength"])
    return m


def mat_fundido(tag):
    """metal liquido: veios FF5500 -> FFD000 (forca ate 16) com crosta escura. 'H' = calor."""
    m = pbr("Fundido" + tag, (0.035, 0.032, 0.032), 0.42, 0.75); k = NT(m); b = principled(m)
    tc = k.n("ShaderNodeTexCoord"); P = tc.outputs["Object"]
    wn = k.n("ShaderNodeTexNoise", Scale=1.4, Detail=3.0); wn.noise_dimensions = "4D"; k.l(P, wn.inputs["Vector"])
    warp = k.vmath("ADD", P, k.vmath("SCALE", k.vmath("SUBTRACT", wn.outputs["Color"], (0.5, 0.5, 0.5)), scale=1.1))
    no = k.n("ShaderNodeTexNoise", Scale=2.1, Detail=6.0); no.noise_dimensions = "4D"; k.l(warp, no.inputs["Vector"])
    fac = no.outputs["Fac"]
    h = k.n("ShaderNodeValue"); h.name = "H"; h.outputs[0].default_value = 1.0
    k.l(k.ramp(fac, [(0.40, lin("#4A0800")), (0.52, lin("#FF2A00")), (0.63, lin("#FF5500")), (0.73, lin("#FFB000"))]), b.inputs["Emission Color"])
    st = k.ramp(fac, [(0.39, (0.012, 0.012, 0.012)), (0.51, (0.045, 0.045, 0.045)), (0.62, (0.13, 0.13, 0.13)), (0.74, (1.0, 1.0, 1.0))])
    k.l(k.math("MULTIPLY", k.math("MULTIPLY", st, 15.5), k.math("POWER", h.outputs[0], 1.6)), b.inputs["Emission Strength"])
    bu = k.n("ShaderNodeBump", Strength=0.7, Distance=0.1); k.l(fac, bu.inputs["Height"]); k.l(bu.outputs[0], b.inputs["Normal"])
    for node, w1 in ((wn, 1.1), (no, 1.9)):
        key_val(node.inputs["W"], [(0.0, 0.0), (T.DURATION, w1 * T.DURATION * 0.14)])
    linear(m.node_tree)
    return m


def disco(name, R, nr, na, z, mat, dome=0.05):
    V = [(0, 0, z + dome)]; Fc = []
    for i in range(1, nr + 1):
        r = R * i / nr
        for j in range(na):
            a = 2 * math.pi * j / na; V.append((r * math.cos(a), r * math.sin(a), z + dome * (1 - (r / R) ** 2)))
    for j in range(na): Fc.append((0, 1 + j, 1 + (j + 1) % na))
    for i in range(nr - 1):
        a0, a1 = 1 + i * na, 1 + (i + 1) * na
        for j in range(na): q = (j + 1) % na; Fc.append((a0 + j, a1 + j, a1 + q, a0 + q))
    return mesh(name, V, Fc, mat)


def cadinho(c, X, tag, t0, t1, calor):
    """calor: [(t, h)] - h=1 incandescente, 0 frio."""
    cer = mat_ceramica(tag)
    prof = [(0.02, -1.25), (0.9, -1.22), (1.38, -0.95), (1.68, -0.35), (1.82, 0.35), (1.9, 0.82), (2.0, 0.9), (2.0, 1.04), (1.88, 1.12), (1.68, 1.08),
            (1.60, 0.92), (1.56, 0.45), (1.46, 0.05), (1.15, -0.45), (0.7, -0.65), (0.02, -0.7)]
    fino = []
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for s in range(6): fino.append((r0 + (r1 - r0) * s / 6, z0 + (z1 - z0) * s / 6))
    fino.append(prof[-1])
    me = revolve("Cadinho" + tag, fino, cer, 160, closed=False)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update()
    for v in bm.verts:
        d = 0.045 * mn.noise(v.co * 2.6 + Vector((0.13, 0.7, 0.4))) + 0.018 * mn.noise(v.co * 9.0)
        rad = Vector((v.co.x, v.co.y, 0))
        if v.co.z > 0.85: v.co.z += 0.5 * d
        if rad.length > 0.05: v.co += rad.normalized() * d
    bm.to_mesh(me); bm.free()
    obj("Cadinho" + tag, me, c, (X, 0, 0))
    fm = mat_fundido(tag)
    liq = obj("Metal" + tag, disco("Metal" + tag, 1.575, 70, 150, 0.52, fm), c, (X, 0, 0))
    tex = bpy.data.textures.new("Borbulha" + tag, "CLOUDS"); tex.noise_scale = 0.42; tex.noise_depth = 2
    mover = empty("BorbulhaMov" + tag, (X, 0, 0), c)
    md = liq.modifiers.new("NoiseDisplace", "DISPLACE"); md.texture = tex; md.texture_coords = "OBJECT"; md.texture_coords_object = mover
    md.direction = "Z"; md.mid_level = 0.5
    for t, h in calor:
        md.strength = 0.05 + 0.2 * h; md.keyframe_insert("strength", frame=F(t))
    kf(mover, "location", t0, (X, 0, 0)); kf(mover, "location", t1, (X + 0.5, 0.3, 0.3 * (t1 - t0))); linear(mover)
    key_val(fm.node_tree.nodes["H"].outputs[0], calor)
    key_val(cer.node_tree.nodes["S"].outputs[0], [(t, 3.0 * h * h) for t, h in calor])
    br = mat_ceramica(tag + "Brasa"); principled(br).inputs["Base Color"].default_value = (0.01, 0.008, 0.008, 1)
    key_val(br.node_tree.nodes["S"].outputs[0], [(t, 4.5 * h ** 1.5 + 0.03) for t, h in calor])
    metas = [rocha("Carvao%s%d" % (tag, i), 1.0, br, i * 2.7, 0.35, 2) for i in range(8)]
    for i in range(230):
        a = random.uniform(0, 6.283); r = random.uniform(2.15, 5.2); s = random.uniform(0.14, 0.34)
        o = obj("Brasa%s_%d" % (tag, i), metas[i % 8], c, (X + r * math.cos(a), r * math.sin(a), -1.35 + random.uniform(-0.12, 0.14) + (0.12 if r < 2.8 else 0)))
        o.scale = (s, s, s * 0.7); o.rotation_euler = (random.random() * 6, random.random() * 6, random.random() * 6)
    chao = metal("Piso" + tag, (0.012, 0.011, 0.012), 0.55, 0.85, 0.6, 2.0, 0.1)
    obj("Chao" + tag, box("Chao" + tag, (40, 40, 0.4), chao), c, (X, 0, -1.75))
    fogo = point(c, "LuzMetal" + tag, (X, 0, 1.45), 0, (1.0, 0.36, 0.05), 0.9)
    baixo = point(c, "LuzBrasa" + tag, (X, -2.6, -0.5), 0, (1.0, 0.22, 0.02), 0.6)
    for t, h in calor:
        fogo.data.energy = 95 * h * h; fogo.data.keyframe_insert("energy", frame=F(t))
        baixo.data.energy = 90 * h * h; baixo.data.keyframe_insert("energy", frame=F(t))
    area(c, "CadKey" + tag, (X - 5, -4, 6), (X, 0, 0), 260, (0.5, 0.66, 1.0), 2.5)
    area(c, "CadRim" + tag, (X + 4.5, 4.5, 2.5), (X, 0, 0.3), 520, (0.35, 0.6, 1.0), 1.5)
    area(c, "CadFill" + tag, (X + 5, -5, 1.5), (X, 0, 0), 70, (1.0, 0.6, 0.35), 3.0)
    return fm


def faiscas(c, X, tag, t0, t1, n, forca):
    me = sphere("FaiscaS" + tag, 1.0, emis("Faisca" + tag, lin("#FFA21A"), 14.0), 1)
    for i in range(n):
        o = obj("Faisca%s_%d" % (tag, i), me, c)
        a = random.uniform(0, 6.283); r = random.uniform(0.1, 1.3); vz = random.uniform(1.2, 3.2); vida = random.uniform(0.6, 1.5)
        ph = random.uniform(0, vida); vr = random.uniform(0.1, 0.7); s = random.uniform(0.008, 0.02)
        fr = F(t0)
        while fr <= F(t1):
            t = (fr - 1) / T.FPS; u = ((t + ph) % vida) / vida; dt = u * vida
            sw = 0.14 * math.sin(7 * dt + i)
            o.location = (X + (r + vr * dt) * math.cos(a) + sw, (r + vr * dt) * math.sin(a) + sw, 0.62 + vz * dt)
            k = s * (1 - u) * forca(t) * min(1.0, u * 12)
            o.scale = (k * 0.8, k * 0.8, k * 2.6)
            o.keyframe_insert("location", frame=fr); o.keyframe_insert("scale", frame=fr); fr += 2
        linear(o)


def build_c4():
    c = col(T.CENAS[3]); X = X4; t0, t1 = T.CUT[3], T.CUT[4]
    cadinho(c, X, "4", t0, t1, [(t0, 0.9), (T.CAIR, 0.95), (T.IMPUREZA + 1.0, 1.0), (t1, 1.0)])
    ore = pbr("Minerio", (0.045, 0.038, 0.036), 0.62, 0.65); k = NT(ore); b = principled(ore)
    tc = k.n("ShaderNodeTexCoord"); no = k.n("ShaderNodeTexNoise", Scale=5.0, Detail=7.0); k.l(tc.outputs["Object"], no.inputs["Vector"])
    bu = k.n("ShaderNodeBump", Strength=0.8, Distance=0.1); k.l(no.outputs["Fac"], bu.inputs["Height"]); k.l(bu.outputs[0], b.inputs["Normal"])
    geo = k.n("ShaderNodeNewGeometry"); sep = k.n("ShaderNodeSeparateXYZ"); k.l(geo.outputs["Position"], sep.inputs[0])
    quente = k.mr(sep.outputs["Z"], 0.55, 0.95, 1.0, 0.0)
    b.inputs["Emission Color"].default_value = (*lin("#FF4A00"), 1)
    k.l(k.math("ADD", k.math("MULTIPLY", quente, 1.7), k.mr(no.outputs["Fac"], 0.60, 0.74, 0.0, 0.7)), b.inputs["Emission Strength"])
    # (x, y, raio, instante em que cai, instante em que some no metal)
    pedras = [(-0.75, 0.35, 0.34, t0 - 2, t0 + 5.2), (0.65, 0.55, 0.27, t0 - 2, t0 + 3.6), (0.2, -0.65, 0.22, t0 - 2, t0 + 4.4),
              (-0.2, 0.05, 0.36, T.CAIR, T.CAIR + 2.9), (0.55, -0.2, 0.28, T.CAIR + 0.45, T.CAIR + 3.4), (-0.55, -0.4, 0.24, T.CAIR + 0.95, t1 + 0.8),
              (0.05, 0.6, 0.26, T.CAIR + 1.6, t1 + 1.5), (0.8, 0.15, 0.2, T.CAIR + 2.4, t1 + 2.0)]
    for i, (x, y, r, tc_, td) in enumerate(pedras):
        o = obj("Minerio%d" % i, rocha("Minerio%d" % i, r, ore, i * 5.7, 0.38, 3), c)
        fr = F(t0)
        while fr <= F(t1):
            t = (fr - 1) / T.FPS; chega = tc_ + 0.62
            if t < tc_: z = 7.0
            elif t < chega: z = 3.6 - 3.0 * ((t - tc_) / 0.62) ** 2
            else:
                afunda = min(1.0, max(0.0, (t - chega) / max(0.3, td - chega)))
                z = 0.68 - 0.1 * math.exp(-(t - chega) * 3) * math.cos((t - chega) * 11) - (r * 1.9) * afunda ** 1.6 + 0.02 * math.sin(3 * t + i)
            o.location = (X + x * (1 + 0.06 * math.sin(t * 0.8 + i)), y, z); o.rotation_euler = (0.35 * t + i, 0.22 * t + 2 * i, 0.15 * t)
            o.keyframe_insert("location", frame=fr); o.keyframe_insert("rotation_euler", frame=fr); fr += 2
        linear(o)
        if tc_ > t0: vis(o, tc_, t1)
    # elementos-traco: correntes de conveccao (3 bracos em espiral)
    meo = sphere("TracoO", 1.0, emis("TracoOuro", lin("#FFB300"), 5.5), 1); mec = sphere("TracoC", 1.0, emis("TracoCiano", CIANO, 4.0), 1)
    for i in range(300):
        o = obj("Traco%d" % i, mec if i % 2 else meo, c)
        braco = i % 3; r0 = random.uniform(0.12, 1.42); a0 = braco * 2.094 + r0 * 2.6 + random.gauss(0, 0.16)
        w = (0.75 - 0.3 * r0) * 1.3; s = random.uniform(0.011, 0.03); nasce = T.IMPUREZA - 0.9 + random.uniform(0, 1.8)
        if i < 45: nasce = t0 - 1
        fr = F(t0)
        while fr <= F(t1):
            t = (fr - 1) / T.FPS; idade = t - nasce; a = a0 + w * (t - t0)
            r = r0 * (0.9 + 0.1 * math.sin(1.3 * t + i))
            alt = 0.72 + 0.07 * math.sin(2.1 * t + i * 0.7) + (1.9 * max(0.0, 1 - idade / 0.8) ** 2 if i >= 45 else 0)
            o.location = (X + r * math.cos(a), r * math.sin(a), alt)
            k_ = s * min(1.0, max(0.0, idade / 0.3)) * (0.8 + 0.35 * math.sin(4 * t + i)); o.scale = (k_, k_, k_)
            o.keyframe_insert("location", frame=fr); o.keyframe_insert("scale", frame=fr); fr += 3
        linear(o)
    faiscas(c, X, "4", t0, t1, 130, lambda t: 1.0 if t < T.CAIR else 1.35)
    volume(c, "Nevoa4", (X, 1.0, 1.5), (13, 11, 7), 0.012, (1.0, 0.65, 0.45))
    dust(c, "Po4", (X, 0, 1.8), (4, 4, 2.5), 100, (1.0, 0.45, 0.1), 3.0, (0.006, 0.018), 0.35)


def fumaca(c, X, t0, t1):
    m = bpy.data.materials.new("Fumaca"); m.use_nodes = True; m.node_tree.nodes.clear(); k = NT(m)
    out = k.n("ShaderNodeOutputMaterial"); v = k.n("ShaderNodeVolumePrincipled"); v.inputs["Color"].default_value = (0.55, 0.58, 0.65, 1)
    v.inputs["Anisotropy"].default_value = 0.35
    geo = k.n("ShaderNodeNewGeometry"); P = k.vmath("SUBTRACT", geo.outputs["Position"], (X, 0.0, 0.0))
    mp = k.n("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.15, 1.15, 0.65); k.l(P, mp.inputs["Vector"])
    kv = mp.inputs["Location"]
    for t in (t0, t1): kv.default_value = (0.0, 0.0, -0.5 * (t - t0)); kv.keyframe_insert("default_value", frame=F(t))
    no = k.n("ShaderNodeTexNoise", Scale=1.25, Detail=4.0, Distortion=0.7); k.l(mp.outputs[0], no.inputs["Vector"])
    sep = k.n("ShaderNodeSeparateXYZ"); k.l(P, sep.inputs[0])
    raio = k.math("SQRT", k.math("ADD", k.math("POWER", sep.outputs["X"], 2.0), k.math("POWER", sep.outputs["Y"], 2.0)))
    larg = k.math("ADD", 0.8, k.math("MULTIPLY", sep.outputs["Z"], 0.32))
    col_ = k.mr(k.math("DIVIDE", raio, larg), 0.45, 1.35, 1.0, 0.0)
    base_ = k.mr(sep.outputs["Z"], 0.55, 1.1, 0.0, 1.0); topo = k.mr(sep.outputs["Z"], 3.0, 5.4, 1.0, 0.0)
    dens = k.math("MULTIPLY", k.math("MULTIPLY", k.mr(no.outputs["Fac"], 0.47, 0.68, 0.0, 1.0), col_), k.math("MULTIPLY", base_, topo))
    s = k.n("ShaderNodeValue"); s.name = "S"
    k.l(k.math("MULTIPLY", dens, s.outputs[0]), v.inputs["Density"]); k.l(v.outputs[0], out.inputs["Volume"])
    key_val(s.outputs[0], [(t0, 0.15), (T.C5B, 0.85), (t1 - 1.5, 1.15), (t1, 0.9)])
    obj("Fumaca", box("Fumaca", (6, 6, 5.2), m), c, (X, 0, 3.1))


def build_c5():
    c = col(T.CENAS[4]); X = X5; t0, t1 = T.CUT[4], T.CUT[5]
    cadinho(c, X, "5", t0, t1, [(t0, 0.95), (t0 + 1.2, 0.74), (T.C5B, 0.5), (T.SOME, 0.28), (t1 - 1.0, 0.1), (t1, 0.04)])
    faiscas(c, X, "5", t0, t0 + 4.4, 50, lambda t: max(0.0, 1 - (t - t0) / 4.0))
    fumaca(c, X, t0, t1)
    fm = core_glow("Estrutura", lin("#007FC0"), lin("#B8FCFF"), 4.0, 2.0)
    at_ = emis("EstruturaNo", BRANCOAZ, 6.0); me = sphere("NoS", 1.0, at_, 1)
    nos = []
    for i in range(34):
        a = i * 2.39996; r = 1.15 * math.sqrt((i + 0.5) / 34); z = 1.05 + 1.35 * random.random() * (1 - r / 1.6)
        nos.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    pares = set()
    for i, p in enumerate(nos):
        for j in sorted(range(len(nos)), key=lambda j: (nos[j] - p).length)[1:4]: pares.add((min(i, j), max(i, j)))
    for n_, (i, j) in enumerate(sorted(pares)):
        mid = (nos[i] + nos[j]) / 2
        pts = [nos[i].lerp(nos[j], s / 10) + Vector((mn.noise(Vector((s * .3, n_, 0.4))), mn.noise(Vector((s * .3, n_, 5.2))), mn.noise(Vector((s * .3, n_, 9.1))))) * 0.12 * math.sin(math.pi * s / 10) - mid for s in range(11)]
        o = poly("Elo%d" % n_, [tuple(p) for p in pts], 0.012, fm, c)
        q = Vector((X, 0, 0)) + mid
        quebra = T.SOME + random.uniform(-0.7, 1.5); fim = min(t1 - 0.1, quebra + 1.1)
        kf(o, "location", t0, q); kf(o, "location", quebra, q + Vector((0, 0, 0.12)))
        kf(o, "location", t1, q + Vector((mid.x * 0.45, mid.y * 0.45, random.uniform(0.2, 1.0))))
        cu = o.data
        for t, v in ((t0, 1.0), (quebra, 1.0), (fim, 0.0)):
            cu.bevel_factor_end = v; cu.keyframe_insert("bevel_factor_end", frame=F(t))
            cu.bevel_depth = 0.012 * v; cu.keyframe_insert("bevel_depth", frame=F(t))
        vis(o, t0, min(t1, fim + 0.05))
    for i, p in enumerate(nos):
        o = obj("No%d" % i, me, c, Vector((X, 0, 0)) + p); quando = T.SOME + random.uniform(-0.3, 2.0)
        for t, s in ((t0, 0.04), (quando, 0.04), (min(t1 - 0.05, quando + 0.7), 0.0)): o.scale = (s, s, s); o.keyframe_insert("scale", frame=F(t))
        base_loc = Vector((X, 0, 0)) + p
        kf(o, "location", t0, base_loc); kf(o, "location", t1, base_loc + Vector((p.x * 0.4, p.y * 0.4, 0.6)))
    key_strength(fm, [(t0, 4.0), (T.C5B, 3.4), (T.SOME, 2.6), (t1 - 0.8, 0.5), (t1, 0.1)])
    key_val(at_.node_tree.nodes["S"].outputs[0], [(t0, 6.0), (T.SOME, 4.0), (t1, 0.3)])
    area(c, "FumRim", (X - 3.5, 3.0, 4.5), (X, 0, 2.5), 260, (0.55, 0.7, 1.0), 1.5)
    volume(c, "Nevoa5", (X, 1.0, 1.5), (13, 11, 7), 0.008, (0.55, 0.65, 0.9))
    dust(c, "Po5", (X, 0, 2.0), (4, 4, 2.5), 90, (0.6, 0.45, 0.38), 0.7, (0.006, 0.018), 0.15)


# ================================================================ cena 6
ZT, ZB, ZC = 3.25, -3.25, 0.4


def hw(z):
    """meia-largura do corte transversal da lamina (dorso em cima, fio embaixo)."""
    tab = [(-3.25, 0.012), (-2.3, 0.37), (-1.0, 0.70), (0.6, 0.92), (2.2, 1.06), (2.95, 1.10), (3.25, 0.82)]
    for (z0, w0), (z1, w1) in zip(tab, tab[1:]):
        if z <= z1: return w0 + (w1 - w0) * max(0, z - z0) / (z1 - z0)
    return tab[-1][1]


ZS = [ZB + (ZT - ZB) * i / 80 for i in range(81)]


def prisma(name, x0, x1, d, mat):
    rows = [(max(x0, -hw(z)), min(x1, hw(z)), z) for z in ZS]
    rows = [r for r in rows if r[1] - r[0] > 0.004]
    V = []; Fc = []
    for a, b, z in rows: V += [(a, -d, z), (b, -d, z), (b, d, z), (a, d, z)]
    for i in range(len(rows) - 1):
        o = 4 * i
        for j in range(4): Fc.append((o + j, o + (j + 1) % 4, o + 4 + (j + 1) % 4, o + 4 + j))
    Fc.append((3, 2, 1, 0)); o = 4 * (len(rows) - 1); Fc.append((o, o + 1, o + 2, o + 3))
    return mesh(name, V, Fc, mat, smooth=False)


def preso(o, parent):
    """filho com coordenadas locais do pai."""
    o.parent = parent; o.matrix_parent_inverse = Matrix.Identity(4); return o


def contorno(c, name, parent, d, mat, r):
    pts = [(-hw(z), z) for z in ZS] + [(hw(z), z) for z in reversed(ZS)]; pts.append(pts[0])
    for k_, y in enumerate((-d, d)):
        preso(poly("%s_%d" % (name, k_), [(x, y, z) for x, z in pts], r, mat, c), parent)
    for k_, (x, z) in enumerate(((-hw(ZT), ZT), (hw(ZT), ZT), (0, ZB), (-hw(0.6), 0.6), (hw(0.6), 0.6))):
        preso(poly("%s_l%d" % (name, k_), [(x, -d, z), (x, d, z)], r, mat, c), parent)


def build_c6():
    c = col(T.CENAS[5]); X = X6; t0, t1 = T.CUT[5], T.DURATION; D = 0.75
    esq = empty("Moderno", (X - 1.38, 0, ZC), c); dire = empty("WootzOriginal", (X + 1.38, 0, ZC), c)
    for o, yaw0, yaw1 in ((esq, 30, 17), (dire, -30, -15)):
        for t, a in ((t0, yaw0), (t1, yaw1)): o.rotation_euler = (0, 0, math.radians(a)); o.keyframe_insert("rotation_euler", frame=F(t))
    escuro = metal("CamadaEscura", (0.05, 0.056, 0.066), 0.28, 0.42, 0.12, 6.0)
    claro = metal("CamadaClara", (0.44, 0.46, 0.49), 0.2, 0.32, 0.12, 6.0)
    linha = emis("LinhaTec", (0.75, 0.8, 0.86), 1.25)
    N = 17; W = 2.2 / N
    for i in range(N):
        x0 = -1.1 + i * W; x1 = x0 + W - 0.012
        o = preso(obj("Camada%d" % i, prisma("Camada%d" % i, x0, x1, D, claro if i % 2 else escuro), c), esq)
        off = (i - (N - 1) / 2) * 0.052
        pecas = [o]
        pts = [(min(max((x0 + x1) / 2, -hw(z)), hw(z)), -D - 0.006, z) for z in ZS if hw(z) > abs((x0 + x1) / 2)]
        if i % 2 and len(pts) > 1: pecas.append(preso(poly("Reta%d" % i, pts, 0.004, linha, c), esq))
        for p_ in pecas:
            for t, k_ in ((t0, 1.0), (T.CAMADAS, 1.0), (T.CAMADAS + 0.32, 1.45), (T.CAMADAS + 1.15, 0.0), (t1, 0.0)):
                p_.location = (off * k_, 0, 0); p_.keyframe_insert("location", frame=F(t))
    contorno(c, "BordaModerno", esq, D + 0.012, linha, 0.011)
    # wootz: casca de raio-x (Layer Weight + Transparent) e rede organica
    casca = soft("CascaRX", lin("#1AA7D9"), 0.9, True, edge=0.012, face=0.6)
    o = preso(obj("CascaWootz", prisma("CascaWootz", -1.1, 1.1, D, casca), c), dire); alpha(o, t0, 0.75)
    neon = core_glow("RedeWootz", lin("#0069A8"), lin("#A8FBFF"), 2.6, 1.8)
    borda = emis("BordaWootz", CIANO, 2.0); contorno(c, "BordaW", dire, D + 0.012, borda, 0.011)

    def dentro(p):
        z = min(max(p.z, ZB + 0.12), ZT - 0.1); w = hw(z) - 0.06
        return Vector((min(max(p.x, -w), w), min(max(p.y, -D + 0.07), D - 0.07), z))
    for i in range(120):
        z = random.uniform(ZB + 0.2, ZT - 0.1); p = dentro(Vector((random.uniform(-1, 1) * hw(z), random.uniform(-D, D), z)))
        v = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.5, 0.5))).normalized(); pts = [p]
        for s in range(26):
            v = (v + Vector((mn.noise(p * 1.7 + Vector((i, 0.3, 0))), mn.noise(p * 1.7 + Vector((0.6, i, 0))), mn.noise(p * 1.7 + Vector((0, 0.9, i))))) * 0.75).normalized()
            p = dentro(p + v * 0.075); pts.append(p)
        preso(poly("Rede%d" % i, [tuple(q) for q in pts], random.choice((0.006, 0.008, 0.013)), neon, c), dire)
    cem = metal("Carbeto", (0.5, 0.55, 0.6), 0.22, 0.4, 0.2, 9.0); me = sphere("CarbetoS", 1.0, cem, 2)
    meb = sphere("NoRedeS", 1.0, emis("NoRede", BRANCOAZ, 4.0), 1)
    for faixa in range(9):
        zc = ZB + 0.75 + faixa * 0.66
        for i in range(75):
            x = random.uniform(-1, 1) * hw(zc); z = zc + 0.22 * math.sin(x * 3.1 + faixa * 1.7) + 0.12 * mn.noise(Vector((x * 2.5, faixa, 0.5))) + random.gauss(0, 0.025)
            p = dentro(Vector((x, random.uniform(-D, D), z)))
            o = obj("Carb%d_%d" % (faixa, i), meb if i % 6 == 0 else me, c, p); s = random.uniform(0.012, 0.034) * (0.6 if i % 6 == 0 else 1); o.scale = (s * 1.5, s, s * 0.8); preso(o, dire)
    key_strength(neon, [(t0, 2.0), (T.WOOTZ - 0.15, 2.2), (T.WOOTZ + 0.45, 4.2), (t1, 3.6)])
    key_val(borda.node_tree.nodes["S"].outputs[0], [(t0, 1.4), (T.CAMADAS, 1.2), (T.WOOTZ - 0.15, 1.2), (T.WOOTZ + 0.45, 2.8), (t1, 2.4)])
    key_val(linha.node_tree.nodes["S"].outputs[0], [(t0, 0.9), (T.CAMADAS + 0.4, 1.7), (T.WOOTZ, 1.2), (t1, 0.8)])
    poly("Divisor", [(X, 0, -4.3), (X, 0, 5.0)], 0.006, emis("Divisor", (0.35, 0.45, 0.55), 0.8), c)
    area(c, "K6", (X - 4, -6, 4), (X, 0, 0), 330, (0.85, 0.92, 1.0), 2.5)
    area(c, "F6", (X + 5, -5, -2), (X, 0, 0), 80, (0.5, 0.75, 1.0), 3.0)
    area(c, "S6", (X - 6, -2.0, 0), (X - 1.4, 0, 0), 220, (1.0, 0.95, 0.88), 0.6, 6.0)
    area(c, "R6", (X + 3.5, 3.0, 2), (X, 0, 0), 300, (0.2, 0.65, 1.0), 0.6, 6.0)
    area(c, "R6b", (X - 3.5, 3.0, -1), (X, 0, 0), 220, (1.0, 0.45, 0.15), 0.6, 6.0)
    chao = metal("Mesa6", (0.012, 0.015, 0.022), 0.12, 0.3, 0.05, 1.5, 0.8)
    obj("Mesa6", box("Mesa6", (40, 40, 0.3), chao), c, (X, 0, ZC + ZB - 0.45))
    volume(c, "Nevoa6", (X, 2.0, 0.5), (16, 11, 12), 0.008, (0.35, 0.6, 0.85))
    dust(c, "Po6", (X, 0.5, 0), (4.5, 3, 5), 140, (0.55, 0.8, 1.0), 1.3, (0.004, 0.012), 0.1)


def build_c7():
    """A cartela (logo + pergunta) e composta no encode.py, em sRGB, para a marca nao passar pelo AgX."""
    empty("Cartela_composta_no_encode_py", (0, 0, 0), col(T.CENA7))


def save():
    apply_visibility()
    for o in col(T.CENA7).objects: o.hide_render = True; o.hide_viewport = True
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "scene.blend"))
    print("scene.blend salvo; frames", bpy.context.scene.frame_end, "objetos", len(bpy.data.objects))


X1, X2, X3, X4, X5, X6 = T.XS
XM = T.XM
STEPS = (build_base, build_c1, build_c2, build_c3, build_c4, build_c5, build_c6, build_c7, build_camera, save)
if __name__ == "__main__":
    for step in STEPS:
        print("etapa", step.__name__, flush=True); step()
    print("SCENE_OK")
