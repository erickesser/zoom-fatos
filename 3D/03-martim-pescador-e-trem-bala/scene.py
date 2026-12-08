"""scene.py - Trem-Bala + Martim-Pescador. Roda headless (blender -b -P gpu.py -P scene.py) ou no Blender ao vivo (via MCP),
funcao por funcao, para o usuario ver a montagem. Le timeline.py."""
import bpy, bmesh, math, os, sys, random, importlib
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
importlib.reload(T)
random.seed(7)
F = T.f
ICE = (0.55, 0.82, 1.0)


# ---------------- utilidades ----------------
def link(o, col=None):
    (col or bpy.context.scene.collection).objects.link(o); return o


def col(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c


def empty(name, loc=(0, 0, 0), c=None, parent=None):
    o = bpy.data.objects.new(name, None); link(o, c); o.location = loc
    if parent:
        bpy.context.view_layer.update(); o.parent = parent
    return o


def child(o, parent):
    """parenta mantendo a transformacao local atribuida (view_layer.update antes)."""
    bpy.context.view_layer.update(); o.parent = parent; return o


def pbr(name, color, rough=0.5, metal=0.0, alpha=1.0, emis=None, es=0.0, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha; b.inputs["Specular IOR Level"].default_value = spec
    if emis:
        b.inputs["Emission Color"].default_value = (*emis, 1); b.inputs["Emission Strength"].default_value = es
    if alpha < 1: m.surface_render_method = "BLENDED"
    return m


def soft(name, color, strength, fresnel=True):
    """emissao translucida; opacidade controlada por object.color[0] (animavel por objeto)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1); em.inputs["Strength"].default_value = strength
    oi = nt.nodes.new("ShaderNodeObjectInfo"); sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(oi.outputs["Color"], sep.inputs["Color"])
    fac = sep.outputs["Red"]
    if fresnel:
        lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.08; mr.inputs["To Max"].default_value = 1.0
        mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"
        nt.links.new(lw.outputs["Facing"], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], mu.inputs[0]); nt.links.new(fac, mu.inputs[1]); fac = mu.outputs["Value"]
    nt.links.new(fac, mix.inputs["Fac"]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"]); m.surface_render_method = "BLENDED"; return m


def mesh_obj(name, verts, faces, mat, c=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = link(bpy.data.objects.new(name, me), c); me.materials.append(mat); return o


def box(name, center, size, mat, c=None, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me), c); o.location = center; me.materials.append(mat)
    if bevel:
        md = o.modifiers.new("Bevel", "BEVEL"); md.width = bevel; md.segments = 3
    return o


def ellipsoid(name, center, radii, mat, c=None):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    bmesh.ops.scale(bm, vec=radii, verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    o = link(bpy.data.objects.new(name, me), c); o.location = center; me.materials.append(mat); return o


def torus(name, R, r, mat, c=None):
    nu, nv = 64, 8; V = []; Fc = []
    for i in range(nu):
        a = 2 * math.pi * i / nu
        for j in range(nv):
            b = 2 * math.pi * j / nv; q = R + r * math.cos(b)
            V.append((q * math.cos(a), q * math.sin(a), r * math.sin(b)))
    for i in range(nu):
        for j in range(nv):
            Fc.append((i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + (j + 1) % nv, i * nv + (j + 1) % nv))
    return mesh_obj(name, V, Fc, mat, c)


def curve(name, pts, radius, mat, c=None, taper=True):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = radius; cu.bevel_resolution = 3; cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp.bezier_points[i]; bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
        if taper: bp.radius = max(0.15, math.sin(math.pi * (i + 0.5) / len(pts)))
    o = link(bpy.data.objects.new(name, cu), c); cu.materials.append(mat); return o


def kf(o, path, t, value):
    setattr(o, path, value); o.keyframe_insert(path, frame=F(t))


def alpha(o, t, a):
    o.color = (a, a, a, 1); o.keyframe_insert("color", frame=F(t))


def draw(o, t0, t1, start=False):
    cu = o.data
    cu.bevel_factor_end = 0.0; cu.keyframe_insert("bevel_factor_end", frame=F(t0))
    cu.bevel_factor_end = 1.0; cu.keyframe_insert("bevel_factor_end", frame=F(t1))


def visible(o, t0, t1):
    for ob in [o] + list(o.children_recursive):
        for t, h in ((0, t0 > 0), (t0, False), (t1, True)):
            if t >= T.DURATION: continue
            ob.hide_render = h; ob.keyframe_insert("hide_render", frame=F(t))
            ob.hide_viewport = h; ob.keyframe_insert("hide_viewport", frame=F(t))


def fcs(id_):
    ad = id_.animation_data
    if not ad or not ad.action: return
    try:
        yield from ad.action.fcurves
    except AttributeError:
        for L in ad.action.layers:
            for st in L.strips:
                cb = st.channelbag(ad.action_slot)
                if cb: yield from cb.fcurves


def area(name, loc, energy, size, color, tgt, c=None):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = size; ld.color = color
    o = link(bpy.data.objects.new(name, ld), c); o.location = loc
    k = o.constraints.new("TRACK_TO"); k.target = tgt; k.track_axis = "TRACK_NEGATIVE_Z"; k.up_axis = "UP_Y"
    o.visible_glossy = False; return o


def three_point(prefix, x, c, key=420, fill=90, rim=520, rimc=(0.45, 0.75, 1.0)):
    r = empty(prefix + "Mira", (x, 0, 0.3), c)
    area(prefix + "Key", (x - 3.5, -4.5, 4.5), key, 4.0, (1.0, 0.96, 0.9), r, c)
    area(prefix + "Fill", (x + 5.0, -5.0, 0.4), fill, 5.0, (0.65, 0.8, 1.0), r, c)
    area(prefix + "Rim", (x + 2.0, 4.0, 2.8), rim, 3.0, rimc, r, c)


# ---------------- base ----------------
def build_base():
    sc = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for coll in list(bpy.data.collections): bpy.data.collections.remove(coll)
    for block in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.actions):
        for b in list(block):
            if b.users == 0: block.remove(b)
    sc.render.resolution_x, sc.render.resolution_y = T.RES; sc.render.fps = T.FPS
    sc.frame_start, sc.frame_end = 1, T.TOTAL_FRAMES
    try: sc.render.engine = "BLENDER_EEVEE"
    except TypeError: sc.render.engine = "BLENDER_EEVEE_NEXT"
    try: sc.eevee.use_raytracing = True
    except Exception: pass
    sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = -0.35
    sc.render.image_settings.file_format = "PNG"
    w = bpy.data.worlds.new("Fundo"); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground"); tc = nt.nodes.new("ShaderNodeTexCoord")
    sx = nt.nodes.new("ShaderNodeSeparateXYZ"); mr = nt.nodes.new("ShaderNodeMapRange"); rp = nt.nodes.new("ShaderNodeValToRGB")
    mr.inputs["From Min"].default_value = -0.45; mr.inputs["From Max"].default_value = 0.55
    nt.links.new(tc.outputs["Generated"], sx.inputs[0]); nt.links.new(sx.outputs["Z"], mr.inputs["Value"]); nt.links.new(mr.outputs[0], rp.inputs["Fac"])
    cr = rp.color_ramp; cr.elements[0].position = 0.0; cr.elements[0].color = (0.003, 0.006, 0.010, 1); cr.elements[1].position = 1.0; cr.elements[1].color = (0.004, 0.009, 0.016, 1)
    e = cr.elements.new(0.50); e.color = (0.016, 0.047, 0.068, 1)
    nt.links.new(rp.outputs[0], bg.inputs["Color"]); nt.links.new(bg.outputs[0], out.inputs["Surface"])


# ---------------- passaro ----------------
_bird_src = None
def bird_file():
    for ext in ("glb", "gltf", "fbx"):
        p = os.path.join(HERE, "assets", "martim." + ext)
        if os.path.exists(p): return p
    return None


PREP = os.path.join(HERE, "build", "martim_prep.blend")
_bird_mesh = {}
def bird_mesh(kind):
    """Malha preparada por build/prep_bird.py (scan CC-BY, RISD Nature Lab), carregada uma vez e compartilhada."""
    if kind not in _bird_mesh:
        with bpy.data.libraries.load(PREP) as (src, dst): dst.meshes = [kind]
        me = dst.meshes[0]
        for m in me.materials:
            nt = m.node_tree; b = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED")
            tex = next(q for q in nt.nodes if q.type == "TEX_IMAGE")
            for nome, val in (("Roughness", 0.55), ("Metallic", 0.0)):
                for l in list(b.inputs[nome].links): nt.links.remove(l)
                b.inputs[nome].default_value = val
            nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.16
        _bird_mesh[kind] = me
    return _bird_mesh[kind]


def bird(name, c, length=T.BIRD_LEN, kind="MartimVoo"):
    """BirdRig: bico apontando para +X, ponta do bico na origem. Usa assets/martim.*; sem arquivo, cria um MARCADOR."""
    rig = empty(name, (0, 0, 0), c)
    p = bird_file()
    if p and os.path.exists(PREP):
        o = link(bpy.data.objects.new(name + "_Ave", bird_mesh(kind)), c); o.scale = (length,) * 3; child(o, rig)
    elif p:
        before = set(bpy.data.objects)
        if p.endswith("fbx"): bpy.ops.import_scene.fbx(filepath=p)
        else: bpy.ops.import_scene.gltf(filepath=p)
        new = [o for o in bpy.data.objects if o not in before]
        holder = empty(name + "_Modelo", (0, 0, 0), c)
        for o in new:
            for cc in list(o.users_collection): cc.objects.unlink(o)
            c.objects.link(o)
            if o.parent is None: child(o, holder)
        holder.rotation_euler = T.BIRD_ROT; bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(v) for o in new if o.type == "MESH" for v in o.bound_box]
        mn = Vector([min(q[i] for q in pts) for i in range(3)]); mx = Vector([max(q[i] for q in pts) for i in range(3)])
        s = length / max(mx.x - mn.x, 1e-6); holder.scale = (s, s, s)
        holder.location = (-mx.x * s, -(mn.y + mx.y) / 2 * s, -(mn.z + mx.z) / 2 * s)
        child(holder, rig)
    else:
        mk = pbr("MarcadorPassaro", (0.12, 0.2, 0.26), 0.6, 0.0, 1.0, (0.2, 0.45, 0.65), 0.35)
        u = length
        V = [(0, 0, 0), (-0.30 * u, 0.035 * u, 0.045 * u), (-0.30 * u, -0.035 * u, 0.045 * u), (-0.30 * u, 0, -0.035 * u),
             (-0.50 * u, 0, 0.12 * u), (-0.55 * u, 0.12 * u, 0), (-0.55 * u, -0.12 * u, 0), (-0.58 * u, 0, -0.10 * u),
             (-0.85 * u, 0, 0.03 * u), (-1.0 * u, 0.06 * u, 0), (-1.0 * u, -0.06 * u, 0),
             (-0.55 * u, 0.0, 0.07 * u), (-0.95 * u, 0.0, 0.30 * u), (-0.72 * u, 0.0, 0.06 * u)]
        Fc = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 4), (1, 4, 5), (2, 6, 4), (1, 5, 3), (2, 3, 6), (3, 5, 7), (3, 7, 6),
              (4, 8, 5), (4, 6, 8), (5, 8, 7), (6, 7, 8), (8, 9, 10), (11, 12, 13)]
        o = mesh_obj(name + "_MARCADOR", V, Fc, mk, c, smooth=False); child(o, rig)
    return rig


# ---------------- agua ----------------
def water_surface(name, x, c, sizex=34, sizey=26):
    n = 140; V = []; Fc = []
    for i in range(n + 1):
        for j in range(n + 1):
            V.append((x - sizex / 2 + sizex * i / n, -sizey / 2 + sizey * j / n, 0))
    for i in range(n):
        for j in range(n):
            a = i * (n + 1) + j; Fc.append((a, a + n + 1, a + n + 2, a + 1))
    m = pbr(name + "Mat", (0.004, 0.022, 0.032), 0.12, 0.0, 1.0, spec=0.7)
    nt = m.node_tree; b = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeNewGeometry"); no = nt.nodes.new("ShaderNodeTexNoise"); no.noise_dimensions = "4D"; no.inputs["Scale"].default_value = 1.3; no.inputs["Detail"].default_value = 2
    bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.18; bu.inputs["Distance"].default_value = 0.25
    nt.links.new(tc.outputs["Position"], no.inputs["Vector"]); nt.links.new(no.outputs["Fac"], bu.inputs["Height"]); nt.links.new(bu.outputs["Normal"], b.inputs["Normal"])
    for t, wv in ((0, 0.0), (T.DURATION, 5.0)):
        no.inputs["W"].default_value = wv; no.inputs["W"].keyframe_insert("default_value", frame=F(t))
    return mesh_obj(name, V, Fc, m, c)


def build_dive():
    c = col("A_Mergulho")
    water_surface("AguaA", T.XA, c)
    rig = bird("PassaroA", c)
    ang = math.radians(52)   # mergulho em camera lenta
    rig.rotation_euler = (0, ang, 0)
    d = Vector((math.cos(ang), 0, -math.sin(ang)))
    hit = Vector((T.XA + 0.22, 0, 0.0))
    for t, s in ((0.0, -1.45), (1.6, -0.82), (T.SPLASH, 0.0), (T.TEASE, 0.78)):
        kf(rig, "location", t, hit + d * s)
    ring = soft("Ondula", ICE, 1.1, fresnel=False)
    for k, (dt, R) in enumerate(((0.0, 0.95), (0.16, 0.68), (0.34, 0.45))):
        o = torus("Anel%d" % k, 1.0, 0.006, ring, c); o.location = (hit.x, 0, 0.012 + k * 0.002)
        alpha(o, 0, 0); alpha(o, T.SPLASH + dt - 0.03, 0); alpha(o, T.SPLASH + dt + 0.05, 0.85 - k * 0.2); alpha(o, T.TEASE, 0.08)
        kf(o, "scale", T.SPLASH + dt, (0.03, 0.03, 1)); kf(o, "scale", T.TEASE, (R, R, 1))
    drop = pbr("Gota", (0.6, 0.8, 0.9), 0.1, 0.0, 0.6)
    for i in range(14):
        a = random.uniform(0, 6.28); sp = random.uniform(0.1, 0.34); h = random.uniform(0.1, 0.35)
        o = ellipsoid("Gota%d" % i, (hit.x, 0, -0.2), (0.011,) * 3, drop, c)
        for t, k in ((T.SPLASH - 0.05, 0.0), (T.SPLASH + 0.2, 0.55), (T.SPLASH + 0.45, 1.0)):
            kf(o, "location", t, (hit.x + math.cos(a) * sp * k, math.sin(a) * sp * k, 0.02 + h * math.sin(math.pi * min(k, 1) * 0.75)))
        visible(o, T.SPLASH, min(T.SPLASH + 0.6, T.TEASE))
    pm = pbr("Poeira", (0.3, 0.45, 0.55), 1.0, 0.0, 1.0, ICE, 0.35)
    for i in range(70):
        p = Vector((T.XA + random.uniform(-3, 3), random.uniform(0.6, 7), random.uniform(0.15, 4.5)))
        o = ellipsoid("PoA%d" % i, p, (random.uniform(0.003, 0.008),) * 3, pm, c)
        kf(o, "location", 0, p); kf(o, "location", T.TEASE, p + Vector((0.12, 0, -0.07)))
    three_point("A", T.XA, c, key=300, fill=70, rim=420)


# ---------------- trens ----------------
def loft(name, sections, mat, c, n=40, expo=2.4):
    """sections: [(x, meia_largura_y, meia_altura_z, centro_z)] - secao superelipse."""
    V = []; Fc = []
    for x, wy, hz, cz in sections:
        for k in range(n):
            a = 2 * math.pi * k / n; ca, sa = math.cos(a), math.sin(a)
            V.append((x, wy * math.copysign(abs(ca) ** (2 / expo), ca), cz + hz * math.copysign(abs(sa) ** (2 / expo), sa)))
    for i in range(len(sections) - 1):
        for k in range(n):
            a = i * n + k; b = i * n + (k + 1) % n; Fc.append((a, b, b + n, a + n))
    Fc.append(tuple(range(n))[::-1]); Fc.append(tuple((len(sections) - 1) * n + k for k in range(n)))
    return mesh_obj(name, V, Fc, mat, c)


def nose500(u):
    """Serie 500: u=0 ponta ... 1 corpo. retorna (meia_larg, meia_alt, centro_z)."""
    s = max(u, 0.0) ** 0.85
    wy = 0.012 + 0.468 * s ** 0.95
    top = -0.20 + 0.66 * s ** 1.12 * (1.0 if u < 1 else 1)
    bot = -0.25 - 0.17 * s ** 0.6
    return wy, (top - bot) / 2, (top + bot) / 2


def train500(name, x, c, nose=3.4, body=7.0):
    """nariz aponta para +X; ponta em x=0 local, corpo para -X."""
    rig = empty(name, (x, 0, 0), c)
    silver = pbr(name + "Prata", (0.66, 0.70, 0.74), 0.30, 0.45)
    dark = pbr(name + "Vidro", (0.008, 0.012, 0.018), 0.08, 0.3)
    blue = pbr(name + "Faixa", (0.015, 0.05, 0.14), 0.3, 0.5)
    sec = []
    N = 46
    for i in range(N + 1):
        u = 1 - i / N; wy, hz, cz = nose500(u); sec.append((-nose * u, wy, hz, cz))
    sec = [(-nose - body, 0.48, 0.44, 0.02), (-nose - 0.01, 0.48, 0.44, 0.02)] + sec
    child(loft(name + "Casco", sec, silver, c), rig)
    for sy in (-1, 1):
        pts = []
        for i in range(24):
            u = 0.12 + 1.1 * i / 23
            uu = min(u, 1.0); wy, hz, cz = nose500(uu)
            pts.append((-nose * u, sy * wy * 1.0, cz - hz * 0.32))
        child(curve(name + "Listra%d" % sy, pts, 0.022, blue, c, taper=False), rig)
        for k in range(int((body - 0.6) / 0.55)):
            w = box(name + "Janela", (-nose - 0.35 - k * 0.55, sy * 0.478, 0.16), (0.34, 0.012, 0.15), dark, c, 0.03); child(w, rig)
    u = 0.66; wy, hz, cz = nose500(u)
    can = ellipsoid(name + "Cabine", (-nose * u, 0, cz + hz * 0.90), (0.46, wy * 0.52, 0.10), dark, c); child(can, rig)
    child(box(name + "Saia", (-nose - body / 2 + 0.35, 0, -0.47), (body + 0.6, 0.72, 0.10), pbr(name + "SaiaM", (0.02, 0.025, 0.03), 0.6, 0.4), c, 0.03), rig)
    return rig


def train_old(name, c):
    rig = empty(name, (0, 0, 0), c)
    white = pbr("VelhoBranco", (0.5, 0.52, 0.52), 0.35, 0.35)
    blue = pbr("VelhoAzul", (0.012, 0.04, 0.12), 0.35, 0.3)
    dark = pbr("VelhoVidro", (0.006, 0.01, 0.015), 0.1, 0.3)
    sec = [(-5.5, 0.5, 0.48, 0.0), (-0.75, 0.5, 0.48, 0.0)]
    for i in range(1, 17):
        a = i / 16 * math.pi / 2; k = max(math.cos(a), 0.04)
        sec.append((-0.75 + 0.75 * math.sin(a), 0.5 * k ** 0.75, 0.48 * k ** 0.75, -0.05 * math.sin(a)))
    child(loft(name + "Casco", sec, white, c, expo=2.8), rig)
    for sy in (-1, 1):
        child(box(name + "Faixa", (-3.1, sy * 0.503, -0.08), (4.6, 0.012, 0.13), blue, c), rig)
        for k in range(8):
            child(box(name + "Jan", (-1.2 - k * 0.52, sy * 0.503, 0.17), (0.32, 0.012, 0.17), dark, c, 0.04), rig)
    child(ellipsoid(name + "Para", (-0.34, 0, 0.23), (0.2, 0.34, 0.11), dark, c), rig)
    child(ellipsoid(name + "Farol", (-0.02, 0, -0.08), (0.05, 0.08, 0.08), pbr("Farol", (0.9, 0.9, 0.8), 0.3, 0, 1, (1, 0.95, 0.8), 3.0), c), rig)
    return rig


def build_tunnel():
    c = col("B_Tunel"); X = T.XT
    rock = pbr("Rocha", (0.018, 0.024, 0.028), 0.92)
    nt = rock.node_tree; b = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED")
    no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 5.0; no.inputs["Detail"].default_value = 6
    ge = nt.nodes.new("ShaderNodeNewGeometry"); bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.7; bu.inputs["Distance"].default_value = 0.2
    nt.links.new(ge.outputs["Position"], no.inputs["Vector"]); nt.links.new(no.outputs["Fac"], bu.inputs["Height"]); nt.links.new(bu.outputs["Normal"], b.inputs["Normal"])
    lining = pbr("Revest", (0.06, 0.075, 0.085), 0.75)
    cut = pbr("Corte", (0.16, 0.2, 0.23), 0.6)
    x0, x1, R = X - 17.0, X + 4.6, 1.05
    # meia casca do fundo (corte longitudinal: metade da frente removida)
    n = 32; V = []; Fc = []
    for i, x in enumerate((x0, x1)):
        for k in range(n + 1):
            a = -math.pi / 2 + math.pi * k / n
            V.append((x, R * math.cos(a), 0.2 + R * math.sin(a)))
    for k in range(n): Fc.append((k, k + 1, n + 2 + k, n + 1 + k))
    mesh_obj("Casca", V, Fc, lining, c)
    L = x1 - x0; xm = (x0 + x1) / 2
    def macico(name, edge, far):
        n = 120; V = []; Fc = []
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n; z = far(x)
            V += [(x, 0.02, edge), (x, 0.02, z), (x, 1.5, z), (x, 1.5, edge)]
        for i in range(n):
            q = i * 4
            for k in range(4): Fc.append((q + k, q + 4 + k, q + 4 + (k + 1) % 4, q + (k + 1) % 4))
        Fc += [(0, 1, 2, 3), (n * 4 + 3, n * 4 + 2, n * 4 + 1, n * 4)]
        return mesh_obj(name, V, Fc, rock, c, smooth=False)
    def crista(x):
        h = 3.35 + 0.32 * math.sin(x * 0.9) + 0.18 * math.sin(x * 2.3 + 1.0) + 0.07 * math.sin(x * 6.1)
        k = min(max((x1 - x) / 2.2, 0.0), 1.0)          # encosta descendo ate a boca de saida
        return 0.2 + R + 0.45 + (h - 0.2 - R - 0.45) * k ** 0.6
    macico("MontanhaCima", 0.2 + R, crista)
    macico("MontanhaBaixo", 0.2 - R, lambda x: -9.0)
    box("BordaT", (xm, -0.0, 0.2 + R + 0.02), (L, 0.05, 0.05), cut, c)
    box("BordaB", (xm, -0.0, 0.2 - R - 0.02), (L, 0.05, 0.05), cut, c)
    rail = pbr("Trilho", (0.2, 0.23, 0.26), 0.3, 0.9)
    for yy in (-0.28, 0.28):
        box("Trilho", (X, yy, -0.60), (30, 0.04, 0.05), rail, c)
    box("Leito", (X + 8, 0.2, -0.78), (9, 2.4, 0.22), rock, c, 0.05)
    for i in range(22):
        box("Lamp", (x0 + 0.4 + i * 0.62, 0.93, 0.78), (0.16, 0.03, 0.028), pbr("Lamp", (1, 0.9, 0.7), 0.5, 0, 1, (1.0, 0.82, 0.55), 1.6), c)
    tr = train_old("TremAntigo", c)
    S1, S2 = T.S[1], T.S[2]
    for t, x in ((S1, X - 6.2), (T.AIR, X - 3.0), (T.BOOM - 0.35, X + 1.6), (T.BOOM + 0.6, X + 3.5), (S2, X + 4.3)):
        kf(tr, "location", t, (x, 0, -0.1))
    # ar comprimido a frente do trem: aneis finos que se adensam
    air = soft("Ar", ICE, 1.6, fresnel=False)
    for i in range(9):
        o = torus("Onda%d" % i, 1.0, 0.012, air, c); o.rotation_euler = (0, math.radians(90), 0)
        base = 0.22 + i * 0.2 + i * i * 0.012
        for t, x, sq in ((S1, X - 6.2, 1.9), (T.AIR, X - 3.0, 1.35), (T.BOOM - 0.35, X + 1.6, 0.55), (T.BOOM, X + 2.9, 0.5)):
            kf(o, "location", t, (x + base * sq, 0, 0.05))
        s = 0.62 + 0.025 * i; kf(o, "scale", S1, (s, s, 1))
        alpha(o, S1, 0.0); alpha(o, S1 + 0.5 + i * 0.12, 0.28 * (1 - i / 11)); alpha(o, T.AIR + 0.4, 0.5 * (1 - i / 11))
        alpha(o, T.BOOM - 0.4, 0.85 * (1 - i / 12)); alpha(o, T.BOOM + 0.1, 0.0)
    # estrondo na boca de saida
    wave = soft("Estrondo", (0.75, 0.9, 1.0), 2.4, fresnel=False)
    for k in range(5):
        pts = [(math.cos(math.radians(g)), 0.0, math.sin(math.radians(g))) for g in range(-72, 73, 12)]
        o = curve("Boom%d" % k, pts, 0.016, wave, c); o.location = (x1 - 0.15, -0.05, 0.15)
        t0 = T.BOOM - 0.08 + k * 0.17; R0, R1 = 0.3, 4.8 - k * 0.15
        kf(o, "scale", t0, (R0,) * 3); kf(o, "scale", t0 + 1.25, (R1,) * 3)
        o.data.bevel_depth = 0.034
        alpha(o, S1, 0); alpha(o, t0 - 0.04, 0); alpha(o, t0 + 0.05, 0.9 - k * 0.1); alpha(o, t0 + 0.55, 0.5 - k * 0.06); alpha(o, t0 + 1.25, 0.0)
    fl = bpy.data.lights.new("Flash", "POINT"); fl.color = (0.75, 0.9, 1.0); fo = link(bpy.data.objects.new("Flash", fl), c); fo.location = (x1 + 0.4, -0.6, 0.3)
    for t, e in ((S1, 0), (T.BOOM - 0.1, 0), (T.BOOM, 700), (T.BOOM + 0.5, 40), (T.BOOM + 1.2, 0)):
        fl.energy = e; fl.keyframe_insert("energy", frame=F(t))
    for i, x in enumerate((X - 6, X - 2.5, X + 1, X + 3.8)):
        pl = bpy.data.lights.new("LuzT%d" % i, "POINT"); pl.color = (1.0, 0.85, 0.62); pl.energy = 28; pl.shadow_soft_size = 0.3
        link(bpy.data.objects.new(pl.name, pl), c).location = (x, -0.25, 0.92)
    three_point("B", X, c, key=380, fill=140, rim=200)
    three_point("B2", X + 6, c, key=260, fill=90, rim=450)


# ---------------- aves / corte da agua ----------------
def build_water_cut():
    c = col("C_CorteAgua"); X = T.XC
    # parte 1: o passaro observado, pairando sobre a agua
    water_surface("AguaC", X - 14.0, c, sizex=20)
    hov = bird("PassaroObs", c, kind="MartimPousado")                      # pousado, observando a agua
    for t, p, rot in ((T.S[2], (X - 0.95, 0, 1.27), 0.0), (T.BIRD_IN, (X - 0.95, 0, 1.27), 0.07)):
        kf(hov, "location", t, p); kf(hov, "rotation_euler", t, (0, rot, 0))
    visible(hov, T.S[2], T.BIRD_IN)
    # parte 2: corte lateral ar/agua
    body = soft("AguaCorpo", (0.01, 0.08, 0.13), 1.0, fresnel=False)
    nt = body.node_tree; em = next(q for q in nt.nodes if q.type == "EMISSION")
    ge = nt.nodes.new("ShaderNodeNewGeometry"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); mr = nt.nodes.new("ShaderNodeMapRange"); rp = nt.nodes.new("ShaderNodeValToRGB")
    mr.inputs["From Min"].default_value = -2.6; mr.inputs["From Max"].default_value = 0.0
    nt.links.new(ge.outputs["Position"], sx.inputs[0]); nt.links.new(sx.outputs["Z"], mr.inputs["Value"]); nt.links.new(mr.outputs[0], rp.inputs["Fac"])
    rp.color_ramp.elements[0].color = (0.001, 0.008, 0.016, 1); rp.color_ramp.elements[1].color = (0.012, 0.095, 0.14, 1)
    nt.links.new(rp.outputs[0], em.inputs["Color"])
    front = box("AguaFrente", (X + 3.0, -0.9, -3.0), (13, 0.001, 6.0), body, c); front.color = (0.30, 0, 0, 1)
    back = box("AguaFundo", (X + 3.0, 2.2, -3.16), (13, 0.001, 6.0), pbr("AguaFundoM", (0.001, 0.008, 0.015), 1.0, spec=0.0), c)
    line = soft("Linha", ICE, 1.3, fresnel=False)
    pts = [(X - 3.5 + i * 0.5, -0.9, 0.012 * math.sin(i * 1.9)) for i in range(27)]
    ln = curve("LinhaDagua", pts, 0.007, line, c, taper=False); ln.color = (0.8, 0, 0, 1)
    for o in (front, back, ln): visible(o, T.BIRD_IN, T.S[3])
    rig = bird("PassaroCorte", c)
    ang = math.radians(38); rig.rotation_euler = (0, ang, 0)
    d = Vector((math.cos(ang), 0, -math.sin(ang))); hit = Vector((X - 0.12, 0, 0.0))
    tin = T.at("para", T.BIRD_IN + 1.0)
    for t, s in ((T.BIRD_IN, -0.62), (tin, 0.02), (T.DENSE - 0.2, 0.62), (T.S[3], 1.55)):
        kf(rig, "location", t, hit + d * s)
    visible(rig, T.BIRD_IN, T.S[3])
    # linhas de fluxo suaves contornando o bico (acompanham o passaro)
    flow = soft("Fluxo", ICE, 1.5, fresnel=False)
    for i, off in enumerate((0.05, 0.12, 0.22, -0.05, -0.12, -0.22)):
        p = []
        for k in range(12):
            x = 0.22 - k * 0.13
            spread = abs(off) + 0.16 * min(max((0.12 - x) / 0.55, 0), 1)
            p.append((x, -0.19 - 0.03 * i / 5, math.copysign(spread, off) - 0.03))
        o = curve("Fluxo%d" % i, p, 0.0055, flow, c); child(o, rig)
        o.color = (0.85 - abs(off) * 2, 0, 0, 1)
        draw(o, tin + 0.15 + abs(off), tin + 1.5 + abs(off) * 2)
        visible(o, tin, T.S[3])
    bub = pbr("Densa", (0.2, 0.45, 0.6), 0.4, 0.0, 1.0, ICE, 0.5)
    for i in range(190):
        under = i < 170
        p = Vector((X + random.uniform(-2.2, 3.2), random.uniform(-0.6, 1.8), random.uniform(-3.0, -0.08) if under else random.uniform(0.15, 2.2)))
        o = ellipsoid("PoC%d" % i, p, (random.uniform(0.003, 0.009),) * 3, bub, c)
        kf(o, "location", T.BIRD_IN, p); kf(o, "location", T.S[3], p + Vector((-0.1, 0, random.uniform(0.0, 0.12))))
        visible(o, T.BIRD_IN, T.S[3])
    three_point("C", X, c, key=330, fill=90, rim=380)
    for nm, off, en in (("CSubKey", (-0.9, -0.75, 0.55), 38), ("CSubRim", (0.7, 0.9, -0.3), 45)):
        pl = bpy.data.lights.new(nm, "AREA"); pl.energy = en; pl.size = 0.9; pl.color = (0.85, 0.95, 1.0)
        o = link(bpy.data.objects.new(nm, pl), c); o.visible_glossy = False; o.location = off; child(o, rig)
        k = o.constraints.new("TRACK_TO"); k.target = rig; k.track_axis = "TRACK_NEGATIVE_Z"; k.up_axis = "UP_Y"


# ---------------- estudio: bico -> nariz ----------------
def build_studio():
    c = col("D_Estudio"); X = T.XD
    floor = box("PisoD", (X, 0, -0.62), (40, 30, 0.05), pbr("PisoDm", (0.008, 0.012, 0.016), 0.22, 0.2), c)
    tr = train500("Trem500D", X + 3.4, c)
    s3, s4 = T.S[3], T.S[4]
    kf(tr, "location", T.TEASE, (X + 3.3, 0, 0)); kf(tr, "location", T.S[1], (X + 3.5, 0, 0))
    kf(tr, "location", s3, (X + 3.4, 0, 0))
    ln = soft("Contorno", ICE, 2.6, fresnel=False)
    nose = 3.4
    def prof(side):
        pts = []
        for i in range(22):
            u = i / 21; wy, hz, cz = nose500(u); pts.append((-nose * u, 0, cz + side * hz))
        return pts
    g = empty("ContornoBico", (X + 3.4, -0.62, 0), c)
    for side in (1, -1):
        o = curve("Perfil%d" % side, prof(side), 0.011, ln, c, taper=False); child(o, g)
        draw(o, s3 + 0.15, s3 + 1.2)
        alpha(o, s3, 1.0); alpha(o, s3 + 2.9, 0.9); alpha(o, s4 - 0.2, 0.0)
    # comeca do tamanho do bico (junto ao passaro) e cresce ate o nariz do trem
    ghost = bird("PassaroD", c, length=1.5)
    kf(ghost, "location", s3, (X + 3.4, -0.7, 1.02)); kf(ghost, "location", s3 + 1.7, (X + 3.4, -0.7, 1.12))
    kf(g, "location", s3 + 1.2, (X + 3.4, -0.72, 1.02)); kf(g, "scale", s3 + 1.2, (0.135, 1, 0.135))
    kf(g, "location", s3 + 2.5, (X + 3.4, -0.62, 0.0)); kf(g, "scale", s3 + 2.5, (1, 1, 1))
    visible(ghost, s3, s3 + 1.9)
    visible(g, s3, s4)
    three_point("D", X + 2.2, c, key=520, fill=110, rim=700)
    area("DTopo", (X - 0.5, -0.5, 4.0), 240, 6.0, (0.8, 0.9, 1.0), empty("DTopoMira", (X - 0.5, 0, 0), c), c)


# ---------------- final: trem em velocidade ----------------
def build_run():
    c = col("E_Velocidade"); X = T.XE
    ground = box("Via", (X, 0.3, -0.72), (60, 3.2, 0.2), pbr("ViaM", (0.016, 0.022, 0.027), 0.8), c)
    rail = pbr("TrilhoE", (0.22, 0.26, 0.3), 0.28, 0.9)
    for yy in (-0.3, 0.3): box("TrilhoE", (X, yy, -0.57), (60, 0.045, 0.06), rail, c)
    s4, end = T.S[4], T.DURATION
    scroll = empty("Rolagem", (0, 0, 0), c)
    tie = pbr("Dorm", (0.035, 0.045, 0.055), 0.7)
    for i in range(300):
        o = box("Dorm%d" % i, (X - 30 + i * 0.42, 0, -0.61), (0.13, 1.0, 0.03), tie, c); child(o, scroll)
    post = pbr("Poste", (0.025, 0.04, 0.052), 0.6, 0.3)
    for i in range(34):
        o = box("Poste%d" % i, (X - 25 + i * 4.3, 3.6, 0.5), (0.09, 0.09, 2.6), post, c); child(o, scroll)
    for fc in ():
        pass
    kf(scroll, "location", s4, (28.0, 0, 0)); kf(scroll, "location", end, (-14.0, 0, 0))
    for fc in fcs(scroll):
        for k in fc.keyframe_points: k.interpolation = "LINEAR"
    tr = train500("Trem500E", X + 3.2, c)
    kf(tr, "location", s4, (X + 2.9, 0, 0)); kf(tr, "location", end, (X + 3.5, 0, 0))
    flow = soft("FluxoE", ICE, 1.4, fresnel=False)
    nose = 3.4
    for i, (side, off) in enumerate(((1, 0.07), (1, 0.19), (1, 0.34), (-1, 0.05))):
        pts = [(1.5, -0.5, -0.2 + side * off * 0.7), (0.55, -0.5, -0.2 + side * off * 0.75)]
        for k in range(14):
            u = k / 9; wy, hz, cz = nose500(min(u, 1.0))
            z = cz + side * (hz + off) if side > 0 else cz - hz - off * 0.4
            pts.append((-nose * u, -wy - 0.06, z))
        o = curve("FluxoE%d" % i, pts, 0.0065, flow, c); child(o, tr); o.color = (0.75 - i * 0.12, 0, 0, 1)
        draw(o, s4 + 0.2 + i * 0.15, s4 + 1.6 + i * 0.15)
    streak = soft("Rastro", ICE, 0.9, fresnel=False)
    for i in range(46):
        x = X + random.uniform(-9, 14); y = random.uniform(-1.6, 2.4); z = random.uniform(0.55, 3.0) if i % 4 else random.uniform(-0.45, 0.0)
        if y < 0.6 and -0.45 < z < 0.6: y = -1.3
        o = box("Risco%d" % i, (x, y, z), (random.uniform(0.15, 0.5), 0.004, 0.004), streak, c); o.color = (random.uniform(0.12, 0.35), 0, 0, 1)
        kf(o, "location", s4, (x + 16, y, z)); kf(o, "location", end, (x - 14, y, z))
        for fc in fcs(o):
            if fc.data_path == "location":
                for k in fc.keyframe_points: k.interpolation = "LINEAR"
    three_point("E", X + 1.8, c, key=900, fill=300, rim=900)
    area("EFrente", (X + 4.5, -3.2, 1.6), 220, 3.5, (0.92, 0.96, 1.0), empty("EFrenteMira", (X + 1.6, 0, -0.1), c), c)
    area("ETopo", (X - 2.0, -1.0, 4.0), 260, 7.0, (0.8, 0.9, 1.0), empty("ETopoMira", (X - 2.0, 0, 0), c), c)


# ---------------- camera ----------------
def build_camera():
    sc = bpy.context.scene
    tgt = link(bpy.data.objects.new("CamAlvo", None))
    cd = bpy.data.cameras.new("Cam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36
    cd.dof.use_dof = True; cd.dof.focus_object = None
    cam = link(bpy.data.objects.new("Cam", cd)); sc.camera = cam
    k = cam.constraints.new("TRACK_TO"); k.target = tgt; k.track_axis = "TRACK_NEGATIVE_Z"; k.up_axis = "UP_Y"
    cuts = set()
    for a, b, keys in T.SEGS:
        f0 = F(a) if a == 0 else F(a) + 1; f1 = F(b) if b < T.DURATION else T.TOTAL_FRAMES
        for idx, (t, p, tg, lens, fstop) in enumerate(keys):
            fr = f0 if idx == 0 else (f1 if idx == len(keys) - 1 else F(t))
            cam.location = p; tgt.location = tg; cd.lens = lens
            cd.dof.focus_distance = (Vector(p) - Vector(tg)).length; cd.dof.aperture_fstop = fstop
            cam.keyframe_insert("location", frame=fr); tgt.keyframe_insert("location", frame=fr)
            for pth in ("lens",): cd.keyframe_insert(pth, frame=fr)
            cd.dof.keyframe_insert("focus_distance", frame=fr); cd.dof.keyframe_insert("aperture_fstop", frame=fr)
        cuts.add(f1)
    for ob in (cam, tgt, cd):
        for fc in fcs(ob):
            for kp in fc.keyframe_points:
                if int(round(kp.co[0])) in cuts: kp.interpolation = "CONSTANT"
    cd.clip_start = 0.05; cd.clip_end = 60       # sets separados por 100 m
    sc.frame_set(1)


def save():
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "scene.blend"))
    print("scene.blend salvo; frames", bpy.context.scene.frame_end, "| passaro:", bird_file() or "MARCADOR (sem modelo)")


STEPS = (build_base, build_dive, build_tunnel, build_water_cut, build_studio, build_run, build_camera, save)
if __name__ == "__main__":
    for step in STEPS: step()
