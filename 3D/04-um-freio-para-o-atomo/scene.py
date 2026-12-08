"""scene.py - Um Freio para o Atomo. Uma Collection por cena + Collection_Global. Le timeline.py.
Uso: blender -b --threads 12 -P gpu.py -P scene.py"""
import bpy, bmesh, math, os, sys, random, importlib
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
importlib.reload(T)
random.seed(11)
F = T.f


def lin(h):
    """#RRGGBB (sRGB) -> linear."""
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


BG, CIANO, VERDE, NEUTRON, ACO, ALERTA = lin("#05080F"), lin("#00D9FF"), lin("#39FF14"), lin("#FFF59D"), lin("#2E343B"), lin("#FF3B30")


# ---------------- utilidades ----------------
def col(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c


def link(o, c):
    c.objects.link(o); return o


def empty(name, loc, c):
    o = link(bpy.data.objects.new(name, None), c); o.location = loc; return o


def child(o, parent):
    bpy.context.view_layer.update(); o.parent = parent; return o


def obj(name, me, c, loc=(0, 0, 0)):
    o = link(bpy.data.objects.new(name, me), c); o.location = loc; return o


def mesh(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if smooth:
        me.shade_smooth()
        try: me.set_sharp_from_angle(angle=math.radians(35))
        except Exception: pass
    if mat: me.materials.append(mat)
    return me


def bm_mesh(name, op, mat, smooth=True, bevel=0.0, **kw):
    bm = bmesh.new(); op(bm, **kw)
    if bevel: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        me.shade_smooth()
        try: me.set_sharp_from_angle(angle=math.radians(35))
        except Exception: pass
    me.materials.append(mat); return me


def cyl(name, r, h, mat, seg=24, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h)
    if bevel:
        es = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 1.0]
        bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=2, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.shade_smooth()
    try: me.set_sharp_from_angle(angle=math.radians(35))
    except Exception: pass
    me.materials.append(mat); return me


def sphere(name, r, mat, sub=3):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.shade_smooth(); me.materials.append(mat); return me


def box(name, size, mat, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat); return me


def revolve(name, profile, mat, seg=96, closed=True):
    """profile: [(r, z)]. closed=True liga o ultimo ao primeiro (casca solida, manifold)."""
    n = len(profile); V = []; Fc = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        V += [(r * math.cos(a), r * math.sin(a), z) for r, z in profile]
    for i in range(seg):
        j = (i + 1) % seg
        for k in range(n if closed else n - 1):
            m = (k + 1) % n; Fc.append((i * n + k, j * n + k, j * n + m, i * n + m))
    return mesh(name, V, Fc, mat)


def arc(name, R, z, a0, a1, rad, mat, c, X, seg=48):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = rad; cu.bevel_resolution = 3; cu.use_fill_caps = True
    sp = cu.splines.new("POLY"); sp.points.add(seg)
    for i in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * i / seg); sp.points[i].co = (R * math.cos(a), R * math.sin(a), z, 1)
    cu.materials.append(mat); return obj(name, cu, c, (X, 0, 0))


def poly(name, pts, rad, mat, c):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = rad; cu.bevel_resolution = 2; cu.use_fill_caps = True
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    cu.materials.append(mat); return obj(name, cu, c)


def draw(o, t0, t1):
    cu = o.data
    cu.bevel_factor_end = 0.0; cu.keyframe_insert("bevel_factor_end", frame=F(t0))
    cu.bevel_factor_end = 1.0; cu.keyframe_insert("bevel_factor_end", frame=F(t1))


def kf(o, path, t, value):
    setattr(o, path, value); o.keyframe_insert(path, frame=F(t))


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


def linear(id_):
    for fc in fcs(id_):
        for k in fc.keyframe_points: k.interpolation = "LINEAR"


def vis(o, t0, t1):
    o["v0"], o["v1"] = float(t0), float(t1); return o


def apply_visibility():
    """Cada objeto so existe na janela da sua cena (e na propria janela, se tiver)."""
    for i, name in enumerate(T.CENAS):
        a, b = T.CUT[i], T.CUT[i + 1]
        fa = 1 if a == 0 else F(a) + 1; fb = F(b) + 1
        for o in col(name).objects:
            s, e = fa, fb
            if "v0" in o:
                s = max(fa, F(o["v0"])); e = min(fb, F(o["v1"]))
            keys = [(1, s > 1), (s, False), (e, True)] if e > s else [(1, True)]
            for fr, h in keys:
                if fr > T.TOTAL_FRAMES: continue
                o.hide_render = h; o.keyframe_insert("hide_render", frame=fr)
                o.hide_viewport = h; o.keyframe_insert("hide_viewport", frame=fr)


# ---------------- materiais ----------------
def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def pbr(name, color, rough=0.5, metal=0.0, emis=None, es=0.0, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = principled(m)
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec
    if emis:
        b.inputs["Emission Color"].default_value = (*emis, 1); b.inputs["Emission Strength"].default_value = es
    return m


def metal(name, color, r0, r1, bump=0.12, scale=7.0, metallic=0.9):
    """Metal usinado: rugosidade com Noise entre r0 e r1 + micro riscos no Bump (alongados em Z)."""
    m = pbr(name, color, r0, metallic); nt = m.node_tree; b = principled(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = scale; n1.inputs["Detail"].default_value = 5
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.35; mr.inputs["From Max"].default_value = 0.65
    mr.inputs["To Min"].default_value = r0; mr.inputs["To Max"].default_value = r1
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (90.0, 90.0, 4.0)
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 1.0; n2.inputs["Detail"].default_value = 2
    bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = bump; bu.inputs["Distance"].default_value = 0.02
    L = nt.links.new
    L(tc.outputs["Object"], n1.inputs["Vector"]); L(n1.outputs["Fac"], mr.inputs["Value"]); L(mr.outputs[0], b.inputs["Roughness"])
    L(tc.outputs["Object"], mp.inputs["Vector"]); L(mp.outputs[0], n2.inputs["Vector"]); L(n2.outputs["Fac"], bu.inputs["Height"]); L(bu.outputs[0], b.inputs["Normal"])
    return m


def core_glow(name, c0, c1, strength, scale=3.0):
    """Emissao Cherenkov com variacao de intensidade (ciano/verde). A forca fica no no 'S' (animavel)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    ge = nt.nodes.new("ShaderNodeNewGeometry"); no = nt.nodes.new("ShaderNodeTexNoise"); no.noise_dimensions = "4D"
    no.inputs["Scale"].default_value = scale; no.inputs["Detail"].default_value = 3
    rp = nt.nodes.new("ShaderNodeValToRGB"); e = rp.color_ramp.elements
    e[0].position = 0.40; e[0].color = (*c0, 1); e[1].position = 0.72; e[1].color = (*c1, 1)
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.32; mr.inputs["From Max"].default_value = 0.68
    mr.inputs["To Min"].default_value = 0.12; mr.inputs["To Max"].default_value = 1.0
    s = nt.nodes.new("ShaderNodeValue"); s.name = "S"; s.outputs[0].default_value = strength
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"
    L(ge.outputs["Position"], no.inputs["Vector"]); L(no.outputs["Fac"], rp.inputs["Fac"]); L(no.outputs["Fac"], mr.inputs["Value"])
    L(rp.outputs[0], em.inputs["Color"]); L(mr.outputs[0], mu.inputs[0]); L(s.outputs[0], mu.inputs[1]); L(mu.outputs[0], em.inputs["Strength"])
    L(em.outputs[0], out.inputs["Surface"])
    for t, w in ((0, 0.0), (T.DURATION, 9.0)):
        no.inputs["W"].default_value = w; no.inputs["W"].keyframe_insert("default_value", frame=F(t))
    return m


def key_strength(m, pairs):
    v = m.node_tree.nodes["S"].outputs[0]
    for t, s in pairs:
        v.default_value = s; v.keyframe_insert("default_value", frame=F(t))


def soft(name, color, strength, fresnel=True, edge=0.04, face=1.0):
    """Emissao translucida (holografico). Opacidade = object.color[0], animavel por objeto."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial"); mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1); em.inputs["Strength"].default_value = strength
    oi = nt.nodes.new("ShaderNodeObjectInfo"); sep = nt.nodes.new("ShaderNodeSeparateColor"); L(oi.outputs["Color"], sep.inputs["Color"])
    fac = sep.outputs["Red"]
    if fresnel:
        lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.22
        pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.2
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = edge; mr.inputs["To Max"].default_value = face
        no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 2.4; no.inputs["Detail"].default_value = 6
        nr = nt.nodes.new("ShaderNodeMapRange"); nr.inputs["From Min"].default_value = 0.35; nr.inputs["From Max"].default_value = 0.7
        nr.inputs["To Min"].default_value = 0.55; nr.inputs["To Max"].default_value = 1.15
        a = nt.nodes.new("ShaderNodeMath"); a.operation = "MULTIPLY"; b = nt.nodes.new("ShaderNodeMath"); b.operation = "MULTIPLY"
        L(lw.outputs["Facing"], pw.inputs[0]); L(pw.outputs[0], mr.inputs["Value"]); L(no.outputs["Fac"], nr.inputs["Value"])
        L(mr.outputs[0], a.inputs[0]); L(nr.outputs[0], a.inputs[1]); L(a.outputs[0], b.inputs[0]); L(fac, b.inputs[1]); fac = b.outputs[0]
    L(fac, mix.inputs["Fac"]); L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"; return m


def alpha(o, t, a):
    o.color = (a, a, a, 1); o.keyframe_insert("color", frame=F(t))


def volume(c, name, center, size, density, color=CIANO, emis=0.0, glow=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); v = nt.nodes.new("ShaderNodeVolumePrincipled"); v.name = "V"
    v.inputs["Density"].default_value = density; v.inputs["Color"].default_value = (*color, 1)
    if glow:
        v.inputs["Emission Color"].default_value = (*glow, 1); v.inputs["Emission Strength"].default_value = emis
    nt.links.new(v.outputs[0], out.inputs["Volume"])
    obj(name, box(name, size, m), c, center)
    return v


def key_input(node, name, pairs):
    for t, v in pairs:
        node.inputs[name].default_value = v; node.inputs[name].keyframe_insert("default_value", frame=F(t))


# ---------------- luzes ----------------
def area(c, name, loc, energy, size, color, tgt, glossy=True):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = size; ld.color = color; ld.shape = "DISK"
    o = link(bpy.data.objects.new(name, ld), c); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_glossy = glossy; return o


def point(c, name, loc, energy, color, radius=0.25, shadow=True):
    ld = bpy.data.lights.new(name, "POINT"); ld.energy = energy; ld.color = color; ld.shadow_soft_size = radius; ld.use_shadow = shadow
    o = link(bpy.data.objects.new(name, ld), c); o.location = loc; return o


def key_energy(o, pairs):
    for t, e in pairs:
        o.data.energy = e; o.data.keyframe_insert("energy", frame=F(t))


def three_point(c, X, key=500, fill=90, rim=700, z=0.0):
    p = "L%d" % int(X)
    area(c, p + "Key", (X - 5.0, -5.5, 4.5 + z), key, 3.5, (0.93, 0.95, 1.0), (X, 0, z))
    area(c, p + "Fill", (X + 6.0, -4.0, 0.0 + z), fill, 5.0, (0.55, 0.72, 1.0), (X, 0, z), glossy=False).data.use_shadow = False
    area(c, p + "Rim", (X + 3.5, 4.5, 2.5 + z), rim, 2.0, (0.3, 0.75, 1.0), (X, 0, z))
    area(c, p + "Rim2", (X - 4.5, 3.0, 0.5 + z), rim * 0.45, 1.5, (1.0, 0.72, 0.5), (X, 0, z))


def dust(c, X, n, mat, t0, t1, spread=(4.0, 3.0, 4.0)):
    me = sphere("Po%d" % int(X), 1.0, mat, sub=1)
    for i in range(n):
        p = Vector((X + random.uniform(-spread[0], spread[0]), random.uniform(-spread[1], spread[1] * 2), random.uniform(-spread[2], spread[2])))
        o = obj("Poeira%d_%d" % (int(X), i), me, c, p); s = random.uniform(0.004, 0.011); o.scale = (s, s, s)
        kf(o, "location", t0, p); kf(o, "location", t1, p + Vector((random.uniform(-0.25, 0.25), 0, random.uniform(0.05, 0.3))))


NEU_ME = {}
def neutron(c, name, keys, r=0.045):
    """keys: [(t, pos)]. Interpolacao linear: o rastro vem do motion blur."""
    if r not in NEU_ME:
        NEU_ME[r] = sphere("Neutron%d" % len(NEU_ME), r, pbr("NeutronM%d" % len(NEU_ME), NEUTRON, 0.4, 0.0, NEUTRON, 14.0), sub=2)
    o = obj(name, NEU_ME[r], c)
    for t, p in keys: kf(o, "location", t, p)
    linear(o); rastro(c, name + "R", keys, r); return vis(o, keys[0][0], keys[-1][0])


RAS = {}
def rastro(c, name, keys, r):
    """cauda afilada atras do neutron (o motion blur sozinho quase nao risca nesta velocidade)."""
    if "me" not in RAS:
        V = [(math.cos(i * math.pi / 5), math.sin(i * math.pi / 5), 0.0) for i in range(10)] + [(0.0, 0.0, -1.0)]
        RAS["me"] = mesh("RastroM", V, [(i, (i + 1) % 10, 10) for i in range(10)], soft("RastroMat", NEUTRON, 3.0, fresnel=False))
    o = obj(name, RAS["me"], c); o.color = (0.42, 0, 0, 1)
    for k, (t, p) in enumerate(keys):
        kf(o, "location", t, p)
        if k < len(keys) - 1:
            v = (Vector(keys[k + 1][1]) - Vector(p)) / max(keys[k + 1][0] - t, 1e-3)
            kf(o, "rotation_euler", t, v.to_track_quat("Z", "Y").to_euler())
            kf(o, "scale", t, (r * 0.75, r * 0.75, min(r * 3.0 + v.length * 0.055, 0.5)))
    linear(o)
    for fc in fcs(o):
        if fc.data_path != "location":
            for q in fc.keyframe_points: q.interpolation = "CONSTANT"
    vis(o, keys[0][0] + 0.03, keys[-1][0])


def flash(c, name, pos, t, size=0.12, color=NEUTRON, energy=18.0):
    m = soft(name + "M", color, 9.0, fresnel=False)
    o = obj(name, sphere(name, 1.0, m, sub=4), c, pos)
    for dt, s, a in ((0.0, 0.25, 1.0), (0.07, 1.0, 0.8), (0.28, 1.5, 0.0)):
        kf(o, "scale", t + dt, (size * s,) * 3); alpha(o, t + dt, a)
    vis(o, t, t + 0.3)
    if energy:
        l = point(c, name + "L", Vector(pos) + Vector((0, -0.12, 0)), 0.0, color, 0.05, shadow=False)
        key_energy(l, ((t - 0.04, 0.0), (t + 0.04, energy), (t + 0.3, 0.0))); vis(l, t - 0.05, t + 0.32)


# ---------------- base + compositor ----------------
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
    sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = -0.25
    try: sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError as e: print("look", e)
    sc.render.image_settings.file_format = "PNG"
    w = bpy.data.worlds.new("Camara"); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputWorld"); mix = nt.nodes.new("ShaderNodeMixShader")
    fundo = nt.nodes.new("ShaderNodeBackground"); fundo.inputs["Color"].default_value = (*BG, 1)
    amb = nt.nodes.new("ShaderNodeBackground"); lp = nt.nodes.new("ShaderNodeLightPath")
    tc = nt.nodes.new("ShaderNodeTexCoord"); no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 2.2
    rp = nt.nodes.new("ShaderNodeValToRGB"); e = rp.color_ramp.elements
    e[0].position = 0.42; e[0].color = (0.006, 0.012, 0.022, 1); e[1].position = 0.72; e[1].color = (0.22, 0.34, 0.46, 1)
    L(tc.outputs["Generated"], no.inputs["Vector"]); L(no.outputs["Fac"], rp.inputs["Fac"]); L(rp.outputs[0], amb.inputs["Color"])
    L(lp.outputs["Is Camera Ray"], mix.inputs["Fac"]); L(amb.outputs[0], mix.inputs[1]); L(fundo.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs["Surface"])
    col("Collection_Global")
    for n in T.CENAS: col(n)
    build_compositor()


def build_compositor():
    """Render -> Glare (Fog Glow, threshold 0.9) -> Alpha Over (logo do canal) -> saida."""
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new("Comp_ZoomFatos", "CompositorNodeTree"); sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers"); gl = ng.nodes.new("CompositorNodeGlare")
    gl.inputs["Type"].default_value = "Fog Glow"; gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = 0.9; gl.inputs["Strength"].default_value = 0.55; gl.inputs["Size"].default_value = 0.55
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


# ---------------- reator ----------------
MAT = {}
def materials():
    MAT["aco"] = metal("AcoVaso", (0.20, 0.23, 0.26), 0.30, 0.52, 0.18, 3.5)
    MAT["acoE"] = metal("AcoEscuro", (0.075, 0.09, 0.105), 0.32, 0.55, 0.15, 6.0)
    MAT["corte"] = metal("FaceCorte", (0.42, 0.47, 0.52), 0.22, 0.34, 0.25, 12.0)
    MAT["boro"] = metal("BarraBoro", ACO, 0.25, 0.45, 0.35, 8.0)
    MAT["marca"] = pbr("Marca", ALERTA, 0.38, 0.35, ALERTA, 0.55)
    MAT["haste"] = metal("Haste", (0.45, 0.5, 0.55), 0.2, 0.32, 0.1, 14.0)
    MAT["molhado"] = metal("AcoMolhado", (0.12, 0.14, 0.16), 0.08, 0.24, 0.08, 2.5, 0.92)
    MAT["borda"] = soft("BordaCiano", CIANO, 2.2, fresnel=False)
    MAT["holo"] = soft("Holo", CIANO, 1.1, True, edge=0.015, face=0.65)
    MAT["po"] = pbr("PoM", (0.3, 0.45, 0.6), 1.0, 0.0, (0.35, 0.7, 1.0), 0.8)
    MAT["capa"] = metal("Revestimento", (0.35, 0.42, 0.46), 0.18, 0.3, 0.05, 20.0)


def control_rod(c, name, length=1.9, r=0.075):
    """Barra de boro: corpo usinado, aneis de marcacao laranja e cabecote. Origem na ponta de baixo."""
    rig = empty(name, (0, 0, 0), c)
    if "rod_body" not in MAT:
        MAT["rod_body"] = cyl("BarraCorpo", 1.0, 1.0, MAT["boro"], 28, 0.01)
        MAT["rod_ring"] = cyl("BarraAnel", 1.0, 1.0, MAT["marca"], 28)
        MAT["rod_cap"] = cyl("BarraCabeca", 1.0, 1.0, MAT["haste"], 8, 0.015)
        MAT["rod_tip"] = sphere("BarraPonta", 1.0, MAT["boro"], 3)
    parts = [("rod_body", (r, r, length), length / 2), ("rod_ring", (r * 1.04, r * 1.04, 0.035), length * 0.86),
             ("rod_ring", (r * 1.04, r * 1.04, 0.014), length * 0.82), ("rod_cap", (r * 1.35, r * 1.35, 0.09), length + 0.045),
             ("rod_cap", (r * 0.45, r * 0.45, 0.5), length + 0.34), ("rod_tip", (r, r, r * 0.7), 0.0)]
    for i, (k, s, z) in enumerate(parts):
        o = obj("%s_p%d" % (name, i), MAT[k], c, (0, 0, z)); o.scale = s; child(o, rig)
    return rig


def fuel_rod(c, name, pos, glow_me, length, r):
    o = obj(name, glow_me, c, (pos[0], pos[1], pos[2])); o.scale = (r, r, length)
    for dz in (-length / 2, -length / 6, length / 6, length / 2):
        g = obj(name + "g", MAT["grade_ring"], c, (pos[0], pos[1], pos[2] + dz)); g.scale = (r * 1.18, r * 1.18, 0.028)


def lattice(R, pitch):
    """posicoes (i, j, x, y, eh_barra) num circulo de raio R; 1 barra a cada 3 canais nos dois eixos."""
    n = int(R / pitch) + 1; out = []
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x, y = i * pitch, j * pitch
            if x * x + y * y <= R * R: out.append((i, j, x, y, (i % 3 == 0 and j % 3 == 0)))
    return out


def core(c, X, tag, strength, R=1.2, pitch=0.235, zc=-0.85, length=1.5, ys=None):
    """Nucleo: varetas incandescentes; devolve material, posicoes dos canais de barra e luzes."""
    if "grade_ring" not in MAT: MAT["grade_ring"] = cyl("AnelGrade", 1.0, 1.0, MAT["capa"], 12)
    m = core_glow("Comb" + tag, CIANO, VERDE, strength, 2.6)
    me = cyl("Vareta" + tag, 1.0, 1.0, m, 12)
    canais = []
    for i, j, x, y, barra in lattice(R, pitch):
        if ys and not (ys[0] <= y <= ys[1]): continue
        if barra: canais.append((X + x, y))
        else: fuel_rod(c, "F%s_%d_%d" % (tag, i, j), (X + x, y, zc), me, length, pitch * 0.17)
    for k, z in enumerate((zc - length / 2 - 0.10, zc - length / 2 - 0.24)):
        obj("Placa%s%d" % (tag, k), cyl("PlacaB%s%d" % (tag, k), R + 0.12 - k * 0.1, 0.07, MAT["acoE"], 72, 0.012), c, (X, 0, z))
    for x, y in canais:                                   # tubos-guia (canais das barras)
        obj("Guia%s" % tag, revolve("GuiaM", [(0.088, -0.045), (0.112, -0.045), (0.112, 0.045), (0.088, 0.045)], MAT["capa"], 24), c, (x, y, zc + length / 2 + 0.02))
        obj("GuiaT%s" % tag, revolve("GuiaT", [(0.095, -length / 2), (0.095, length / 2)], MAT["holo"], 20, closed=False), c, (x, y, zc)).color = (0.55, 0, 0, 1)
    luzes = [point(c, "Cher%s%d" % (tag, k), (X + p[0], p[1], zc + p[2]), 70, CIANO, 0.5, shadow=False) for k, p in enumerate(((0, -0.35, 0.05), (-0.7, 0.3, -0.3), (0.7, 0.3, 0.45)))]
    return m, canais, luzes


def vessel_shell(c, X, name, mat, ro, ri, z0, z1, cut=True):
    """Casca do vaso (fundo e tampa hemisfericos) com corte de 90 graus por Boolean Difference."""
    def side(r, zb, zt, k):
        pts = [(max(r * math.sin(i / 20 * math.pi / 2), 0.02), zb - k * math.cos(i / 20 * math.pi / 2)) for i in range(21)]
        pts += [(r, zb + (zt - zb) * i / 6) for i in range(1, 6)]
        pts += [(max(r * math.cos(i / 20 * math.pi / 2), 0.02), zt + k * 0.72 * math.sin(i / 20 * math.pi / 2)) for i in range(21)]
        return pts
    prof = side(ro, z0, z1, ro * 0.78) + side(ri, z0, z1, ri * 0.78)[::-1]
    me = revolve(name, prof, mat, 96)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    o = obj(name, me, c, (X, 0, 0))
    if cut:
        cm = box(name + "Cortador", (6, 6, 12), MAT["corte"])
        cm.transform(Matrix.Translation((3, 3, 0)))
        k = obj(name + "Cortador", cm, bpy.context.scene.collection, (X, 0, 0)); k.rotation_euler = (0, 0, math.radians(-135))
        me.materials.append(MAT["corte"])
        md = o.modifiers.new("Corte90", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = k; md.solver = "EXACT"
        try: md.material_mode = "TRANSFER"
        except Exception: pass
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        novo = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = novo
        try: novo.set_sharp_from_angle(angle=math.radians(35))
        except Exception: pass
        bpy.data.objects.remove(k)
    return o, prof


def fora_do_corte(a_deg, folga=3.0):
    a = (a_deg + 180) % 360 - 180
    return not (-135 - folga < a < -45 + folga)


def build_c1():
    c = col(T.CENAS[0]); X = T.XS[0]
    ro, ri, z0, z1 = 1.95, 1.74, -1.65, 1.55
    _, prof = vessel_shell(c, X, "Vaso", MAT["aco"], ro, ri, z0, z1)
    # arestas do corte acesas (holografico)
    for ang in (-135, -45):
        a = math.radians(ang)
        pts = [(X + r * math.cos(a), r * math.sin(a), z) for r, z in prof]
        for k, seg in enumerate((pts[:len(pts) // 2], pts[len(pts) // 2:])):
            poly("Aresta%d_%d" % (ang, k), seg, 0.008, MAT["borda"], c).color = (0.75, 0, 0, 1)
    # aneis estruturais + parafusos
    porca = cyl("Parafuso", 0.055, 0.17, MAT["haste"], 6, 0.008)
    haste = cyl("Pino", 0.028, 0.27, MAT["acoE"], 10)
    for z, h, R in ((1.55, 0.26, 2.13), (0.55, 0.10, 2.02), (-0.75, 0.10, 2.02), (-1.62, 0.16, 2.05)):
        for a0, a1 in ((-45, 225),):
            n = 72; prof_r = [(ro - 0.02, -h / 2), (R, -h / 2), (R, h / 2), (ro - 0.02, h / 2)]
            V = []; Fc = []
            for i in range(n + 1):
                a = math.radians(a0 + (a1 - a0) * i / n); V += [(r * math.cos(a), r * math.sin(a), q) for r, q in prof_r]
            for i in range(n):
                for k in range(4): Fc.append((i * 4 + k, (i + 1) * 4 + k, (i + 1) * 4 + (k + 1) % 4, i * 4 + (k + 1) % 4))
            Fc += [(3, 2, 1, 0), (n * 4, n * 4 + 1, n * 4 + 2, n * 4 + 3)]
            obj("Anel%d" % int(z * 100), mesh("AnelM", V, Fc, MAT["acoE"]), c, (X, 0, z))
        if h > 0.12:
            for i in range(46):
                ang = i * 360 / 46
                if not fora_do_corte(ang): continue
                a = math.radians(ang); p = (X + (R - 0.07) * math.cos(a), (R - 0.07) * math.sin(a))
                obj("Porca", porca, c, (p[0], p[1], z + h / 2 + 0.06)); obj("Pino", haste, c, (p[0], p[1], z + h / 2 + 0.07))
    # bocais e tubulacoes
    for ang, z in ((5, 0.95), (175, 0.95), (40, 0.95), (140, 0.95)):
        a = math.radians(ang); d = Vector((math.cos(a), math.sin(a), 0))
        for r, L, off, m in ((0.30, 0.55, 2.12, "aco"), (0.40, 0.09, 2.40, "acoE"), (0.23, 1.2, 3.0, "acoE")):
            o = obj("Bocal", cyl("BocalM", r, L, MAT[m], 40, 0.02), c, Vector((X, 0, z)) + d * off)
            o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        for i in range(10):
            b = i * 2 * math.pi / 10; side = Vector((-d.y, d.x, 0))
            q = Vector((X, 0, z)) + d * 2.47 + side * 0.34 * math.cos(b) + Vector((0, 0, 0.34 * math.sin(b)))
            o = obj("PorcaB", porca, c, q); o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); o.scale = (0.6, 0.6, 0.6)
    # barril do nucleo (holografico, cortado)
    barril = revolve("Barril", [(1.40, -1.85), (1.43, -1.85), (1.43, 0.15), (1.40, 0.15)], MAT["holo"], 96)
    obj("Barril", barril, c, (X, 0, 0)).color = (0.9, 0, 0, 1)
    for z in (0.15, -1.85): arc("BarrilAro%d" % int(z * 100), 1.43, z, 0, 360, 0.010, MAT["borda"], c, X, 96).color = (0.55, 0, 0, 1)
    m, canais, luzes = core(c, X, "1", 5.5, R=1.22, zc=-0.98, length=1.45)
    # barras suspensas que comecam a descer
    for k, (x, y) in enumerate(canais):
        rig = control_rod(c, "B1_%d" % k, 1.55, 0.072)
        for t, z in ((0.0, 0.06), (0.5, 0.06), (T.CUT[1], -0.82)): kf(rig, "location", t, (x, y, z))
    for i in range(37):                                             # mecanismos de acionamento na tampa
        a = i * 2.39996; r = 0.16 * math.sqrt(i)
        if not fora_do_corte(math.degrees(a), 8) and r > 0.2: continue
        zt = z1 + ro * 0.78 * 0.72 * math.sqrt(max(0, 1 - (r / ro) ** 2))
        obj("CRDM", cyl("CRDMm", 0.062, 0.85, MAT["acoE"], 14, 0.012), c, (X + r * math.cos(a), r * math.sin(a), zt + 0.38))
        obj("CRDMc", cyl("CRDMcm", 0.082, 0.13, MAT["haste"], 14, 0.012), c, (X + r * math.cos(a), r * math.sin(a), zt + 0.84))
    volume(c, "Agua1", (X, 0.15, -0.9), (2.4, 2.2, 2.0), 0.035, CIANO, 0.10, CIANO)
    volume(c, "Nevoa1", (X, 0, 0), (14, 12, 12), 0.006, (0.5, 0.75, 1.0))
    dust(c, X, 150, MAT["po"], 0, T.CUT[1])
    for i in range(16):
        t = random.uniform(0.0, T.CUT[1] - 0.6); a = Vector((X + random.uniform(-0.8, 0.8), random.uniform(-0.8, 0.5), random.uniform(-1.6, -0.35)))
        d = Vector((random.uniform(-1, 1), random.uniform(-0.5, 0.5), random.uniform(-0.6, 0.6))).normalized()
        neutron(c, "N1_%d" % i, ((t, a), (t + 0.5, a + d * 0.9)), 0.020)
    three_point(c, X, key=520, fill=110, rim=850)
    area(c, "Frente1", (X + 1.5, -8.0, 3.5), 160, 4.0, (0.8, 0.9, 1.0), (X, 0, 0.5))


# ---------------- fissao ----------------
def nucleon_mats():
    if "prot" in MAT: return
    for key, cor, em in (("prot", lin("#1FBF7A"), 0.42), ("neut", lin("#2C8FD6"), 0.34)):
        m = pbr("Nucleon_" + key, cor, 0.34, 0.0, cor, em); b = principled(m)
        b.inputs["Subsurface Weight"].default_value = 0.6; b.inputs["Subsurface Scale"].default_value = 0.08
        nt = m.node_tree; no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 14
        bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.25; bu.inputs["Distance"].default_value = 0.03
        nt.links.new(no.outputs["Fac"], bu.inputs["Height"]); nt.links.new(bu.outputs[0], b.inputs["Normal"])
        MAT[key] = m


def cluster_points(n, R, rn):
    pts = []; tries = 0
    while len(pts) < n and tries < 40000:
        tries += 1
        p = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)))
        if p.length > 1: continue
        p *= R
        if all((p - q).length > rn * 1.35 for q in pts): pts.append(p)
    return pts


def nucleus(c, name, center, R, rn, n, t_hit, t_end, axis, dist, t_start):
    """Nucleo que recebe um neutron, deforma e se parte em dois fragmentos que recuam."""
    nucleon_mats()
    me = [sphere(name + "P", rn, MAT["prot"]), sphere(name + "N", rn, MAT["neut"])]
    axis = Vector(axis).normalized(); center = Vector(center)
    halves = [empty(name + "H%d" % k, center, c) for k in range(2)]
    pts = cluster_points(n, R, rn)
    for i, p in enumerate(pts):
        h = 0 if p.dot(axis) >= 0 else 1
        o = obj("%s_%d" % (name, i), me[i % 2], c, p); o.parent = halves[h]
        s = random.uniform(0.94, 1.06); o.scale = (s, s, s)
        for k in range(5):                                  # vibracao propria
            t = t_start + (t_end - t_start) * k / 4
            kf(o, "location", t, p + Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))) * rn * 0.12)
    for k, h in enumerate(halves):
        sg = 1 if k == 0 else -1
        kf(h, "location", t_start, center); kf(h, "location", t_hit + 0.18, center)
        kf(h, "location", t_hit + 0.55, center + axis * sg * dist * 0.78); kf(h, "location", t_end, center + axis * sg * dist)
        kf(h, "rotation_euler", t_start, (0, 0, 0)); kf(h, "rotation_euler", t_end, (0.2 * sg, 0.35 * sg, 0.55 * sg))
        kf(h, "scale", t_start, (1, 1, 1)); kf(h, "scale", t_hit, (1, 1, 1))
        kf(h, "scale", t_hit + 0.09, (1.22, 0.9, 0.84)); kf(h, "scale", t_hit + 0.19, (0.86, 1.08, 1.18)); kf(h, "scale", t_hit + 0.5, (1, 1, 1))
    fm = soft(name + "Campo", CIANO, 1.5, True, edge=0.0, face=0.55)
    campo = obj(name + "Campo", sphere(name + "CampoM", R * 1.45, fm, 4), c, center)
    alpha(campo, t_start, 0.75); alpha(campo, t_hit, 1.0); alpha(campo, t_hit + 0.2, 0.0)
    kf(campo, "scale", t_start, (1, 1, 1)); kf(campo, "scale", t_hit + 0.2, (1.55, 1.55, 1.55)); vis(campo, t_start, t_hit + 0.25)
    sw = soft(name + "Onda", (0.45, 0.9, 1.0), 3.2, True, edge=0.0, face=0.9)
    onda = obj(name + "Onda", sphere(name + "OndaM", 1.0, sw, 4), c, center)
    kf(onda, "scale", t_hit + 0.06, (R * 0.4,) * 3); kf(onda, "scale", t_hit + 0.75, (R * 3.9,) * 3)
    alpha(onda, t_hit + 0.06, 0.95); alpha(onda, t_hit + 0.4, 0.45); alpha(onda, t_hit + 0.75, 0.0); vis(onda, t_hit + 0.05, t_hit + 0.77)
    l = point(c, name + "Luz", center + Vector((0, -0.2, 0)), 20, CIANO, 0.3, shadow=False)
    key_energy(l, ((t_start, 14), (t_hit, 14), (t_hit + 0.1, 420), (t_hit + 0.6, 50), (t_end, 14)))
    flash(c, name + "Flash", center, t_hit + 0.02, R * 0.75, (0.75, 0.97, 1.0), 0)


def build_c2():
    c = col(T.CENAS[1]); X = T.XS[1]; a, b = T.CUT[1], T.CUT[2]
    nucleus(c, "U1", (X, 0, 0), 0.88, 0.165, 120, T.HIT, b, (-0.35, 0, 1.0), 1.38, a)
    neutron(c, "Entrada", ((a, (X - 3.3, -0.2, 0.9)), (T.HIT, (X - 0.72, -0.1, 0.18))), 0.085)
    alvo2 = Vector((X + 1.5, 0, -2.9))
    nucleus(c, "U2", alvo2, 0.56, 0.12, 70, T.HIT2, b, (0.9, 0, 0.5), 0.85, a)
    for o in c.objects:
        if o.name.startswith("U2"):
            vis(o, max(o.get("v0", T.SEG2), T.SEG2), o.get("v1", b))
    te = T.HIT + 0.2
    neutron(c, "Sai1", ((te, (X + 0.1, -0.15, -0.1)), (T.EMITE + 0.5, (X + 0.42, -0.15, -0.85)), (T.HIT2, alvo2 + Vector((-0.4, -0.1, 0.35)))), 0.08)
    neutron(c, "Sai2", ((te, (X - 0.1, -0.15, 0.0)), (b, (X - 2.9, -0.4, -1.9))), 0.08)
    neutron(c, "Sai3", ((te, (X + 0.15, -0.15, 0.1)), (b, (X + 3.1, 0.3, 1.5))), 0.08)
    for k, d in enumerate(((1.0, 0, 0.45), (0.15, 0, -1.0), (-0.7, 0.3, -0.7))):
        d = Vector(d).normalized()
        neutron(c, "Sai2b%d" % k, ((T.HIT2 + 0.18, alvo2), (b, alvo2 + d * 2.6)), 0.06)
    volume(c, "Nevoa2", (X, 0, -1), (14, 10, 14), 0.008, (0.5, 0.75, 1.0))
    dust(c, X, 170, MAT["po"], a, b, (3.5, 2.5, 4.5))
    three_point(c, X, key=260, fill=55, rim=520, z=-0.8)


# ---------------- arvore ----------------
def build_c3():
    c = col(T.CENAS[2]); X = T.XS[2]; a, b = T.CUT[2], T.CUT[3]
    nucleon_mats()
    gm = [core_glow("Gen%d" % g, CIANO, VERDE, 3.2, 6.0) for g in range(5)]
    feixe = soft("Feixe", NEUTRON, 2.4, fresnel=False)
    halo = soft("Halo", CIANO, 1.3, True, edge=0.0, face=0.5)
    raios = [0.34, 0.255, 0.19, 0.14, 0.105]
    largura = [0.0, 1.05, 0.58, 0.31, 0.15]       # afastamento em X de cada filho por geracao
    queda = [0.0, 1.10, 1.15, 1.20, 1.28]
    nmes = [(sphere("NoP%d" % g, raios[g] * 0.42, MAT["prot"], 2), sphere("NoN%d" % g, raios[g] * 0.42, MAT["neut"], 2)) for g in range(5)]
    cores = [sphere("NoC%d" % g, raios[g] * 0.55, gm[g], 3) for g in range(5)]
    luzes = {g: [] for g in range(5)}

    def no_(g, pos, ident):
        """cria o atomo e, recursivamente, os dois filhos da geracao seguinte."""
        t = T.GER[g]
        root = empty("At" + ident, pos, c)
        o = obj("Core" + ident, cores[g], c); o.parent = root
        for i, p in enumerate(cluster_points(11, raios[g] * 0.8, raios[g] * 0.42)):
            q = obj("Nc%s_%d" % (ident, i), nmes[g][i % 2], c, p); q.parent = root
            vis(q, a if g == 0 else t, b)
        h = obj("Hl" + ident, sphere("HlM" + ident, raios[g] * 1.75, halo, 3), c); h.parent = root
        alpha(h, a, 0.35); alpha(h, t, 0.35); alpha(h, t + 0.1, 1.0); alpha(h, t + 0.6, 0.38)
        for x in (o, h): vis(x, a if g == 0 else t, b)
        if g > 0:
            for tt, s in ((t, 0.2), (t + 0.12, 1.35), (t + 0.3, 1.0)): kf(root, "scale", tt, (s,) * 3)
        else:
            for tt, s in ((a, 1.0), (t, 1.0), (t + 0.12, 1.4), (t + 0.35, 1.0)): kf(root, "scale", tt, (s,) * 3)
        if g == 4: return
        for k, sg in enumerate((-1, 1)):
            filho = Vector(pos) + Vector((sg * largura[g + 1], random.uniform(-0.35, 0.35), -queda[g + 1]))
            tc = T.GER[g + 1]; t0 = max(T.GER[g] + 0.1, tc - (0.75 if g == 0 else 0.45))
            r = poly("Fx%s%d" % (ident, k), [tuple(pos), tuple(filho)], 0.011 * (1 - g * 0.13), feixe, c)
            r.color = (0.6, 0, 0, 1); draw(r, t0, tc); vis(r, t0, b)
            neutron(c, "Nt%s%d" % (ident, k), ((t0, Vector(pos)), (tc, filho)), 0.042 - g * 0.006)
            no_(g + 1, filho, ident + str(k))

    topo = Vector((X, 0, 2.75))
    no_(0, topo, "r")
    neutron(c, "Primeiro", ((a, topo + Vector((-1.3, -0.2, 1.5))), (T.GER[0], topo + Vector((-0.18, -0.1, 0.2)))), 0.06)
    for g in range(5):
        l = point(c, "Pulso%d" % g, (X, -0.7, 2.75 - sum(queda[:g + 1])), 4, CIANO, 0.4, shadow=False)
        t = T.GER[g]; key_energy(l, ((a, 3), (t - 0.05, 3), (t + 0.08, 150 + 60 * g), (t + 0.7, 25)))
    volume(c, "Nevoa3", (X, 0.5, 0.0), (11, 5, 12), 0.018, (0.45, 0.8, 1.0))
    dust(c, X, 220, MAT["po"], a, b, (3.8, 2.5, 4.8))
    three_point(c, X, key=220, fill=60, rim=380)


# ---------------- boro absorve neutrons ----------------
def build_c4():
    c = col(T.CENAS[3]); X = T.XS[3]; a, b = T.CUT[3], T.CUT[4]
    m = core_glow("Comb4", CIANO, VERDE, 2.0, 3.2)
    if "grade_ring" not in MAT: MAT["grade_ring"] = cyl("AnelGrade", 1.0, 1.0, MAT["capa"], 12)
    me = cyl("Vareta4", 1.0, 1.0, m, 20)
    P = 0.46; fuel = []; boro = []
    for i in range(-6, 7):
        for j in range(0, 8):
            x, y = X + i * P, j * P - 0.55
            if (i % 2 == 0 and j % 2 == 0):
                boro.append((i, j, x, y))
                rig = control_rod(c, "B4_%d_%d" % (i, j), 2.1, 0.115); rig.location = (x, y, -1.05)
                obj("Luva", revolve("LuvaM", [(0.135, -0.05), (0.175, -0.05), (0.175, 0.05), (0.135, 0.05)], MAT["capa"], 28), c, (x, y, -1.0))
            else:
                fuel.append((i, j, x, y))
                fuel_rod(c, "F4_%d_%d" % (i, j), (x, y, -0.1), me, 1.85, 0.075)
    for k, z in enumerate((-1.1, -1.28)):
        obj("Base4%d" % k, box("Base4M%d" % k, (7.2 - k * 0.3, 5.6 - k * 0.3, 0.1), MAT["acoE"], 0.025), c, (X, 0.55, z))
    # neutrons: saem de uma vareta e morrem na superficie de uma barra vizinha, com micro-clarao
    alvo = {(i, j): (x, y) for i, j, x, y in boro}
    perto = [(0, 0), (-2, 0), (2, 0), (0, 2), (-2, 2), (2, 2), (0, 4), (2, 4), (-2, 4), (4, 0)]
    for n, t in enumerate(T.absorcoes()):
        k = perto[n % len(perto)]
        if t >= T.ENGOLEM: k = [(0, 0), (0, 0), (-2, 0), (2, 0), (0, 2), (0, 0)][n % 6]
        bx, by = alvo[k]; z = random.uniform(-0.55, 0.5)
        ang = math.radians(random.uniform(185, 355))
        d = Vector((math.cos(ang), math.sin(ang), 0))
        hit = Vector((bx, by, z)) + d * 0.122
        start = hit + d * random.uniform(0.7, 1.15) + Vector((0, 0, random.uniform(-0.25, 0.25)))
        voo = 0.34
        neutron(c, "N4_%d" % n, ((t - voo, start), (t, hit)), 0.025)
        flash(c, "Abs%d" % n, hit + d * 0.02, t, 0.062, NEUTRON, 9.0 if n % 2 == 0 else 0)
    for i in range(46):                                    # neutrons cruzando o nucleo
        t0 = random.uniform(a, b - 0.5); p = Vector((X + random.uniform(-2.4, 2.4), random.uniform(0.0, 2.6), random.uniform(-0.5, 1.5)))
        d = Vector((random.choice((-1, 1)), random.uniform(-0.5, 0.5), random.uniform(-0.2, 0.2))).normalized()
        neutron(c, "Cr4_%d" % i, ((t0, p), (t0 + 0.55, p + d * 1.5)), 0.016)
    for k, p in enumerate(((-1.2, -0.2, -0.75), (1.3, 0.6, 0.4), (0.0, 1.8, -0.2))):
        point(c, "Cher4%d" % k, (X + p[0], p[1], p[2]), 32, CIANO, 0.35, shadow=False)
    volume(c, "Nevoa4", (X, 0.8, 0.1), (9, 7, 3.4), 0.030, CIANO)
    dust(c, X, 120, MAT["po"], a, b, (2.6, 1.8, 1.8))
    three_point(c, X, key=300, fill=70, rim=520)
    area(c, "Topo4", (X - 1.0, -2.0, 3.6), 120, 2.0, (0.85, 0.92, 1.0), (X, 0, 0.3))


# ---------------- barras descem ----------------
def neutrons_caindo(c, X, tag, t0, t1, n, janela, zc, fim=None):
    """Densidade de neutrons: n no inicio; apos 'fim' (curva 0..1) sobram poucos."""
    for i in range(n):
        s = random.uniform(t0 - 0.2, t1 - 0.1)
        if fim and random.random() > fim(s): continue
        p = Vector((X + random.uniform(-janela[0], janela[0]), random.uniform(-0.75, -0.25), zc + random.uniform(-janela[1], janela[1])))
        d = Vector((random.uniform(-1, 1), random.uniform(-0.2, 0.2), random.uniform(-1, 1))).normalized()
        neutron(c, "N%s_%d" % (tag, i), ((s, p), (s + 0.42, p + d * random.uniform(0.6, 1.2))), 0.020)


def build_c5():
    c = col(T.CENAS[4]); X = T.XS[4]; a, b = T.CUT[4], T.CUT[5]
    barril = revolve("Barril5", [(1.78, -2.35), (1.92, -2.35), (1.92, 1.0), (1.78, 1.0)], MAT["aco"], 96)
    bm = bmesh.new(); bm.from_mesh(barril); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -0.05], context="VERTS"); bm.to_mesh(barril); bm.free()
    obj("Barril5", barril, c, (X, 0, 0))
    for sx in (-1, 1):
        obj("FaceB5", box("FaceB5M", (0.15, 0.12, 3.35), MAT["corte"], 0.012), c, (X + sx * 1.85, -0.06, -0.675))
    for z in (1.0, -2.35): arc("Aro5%d" % int(z * 10), 1.92, z, 0, 180, 0.022, MAT["borda"], c, X).color = (0.5, 0, 0, 1)
    m, canais, luzes = core(c, X, "5", 12.0, R=1.62, pitch=0.205, zc=-1.05, length=1.9, ys=(-0.05, 0.65))
    key_strength(m, ((a, 12.0), (T.DESCE, 12.0), (b - 0.35, 2.5), (b, 2.5)))
    for k, l in enumerate(luzes): key_energy(l, ((a, 130), (T.DESCE, 130), (b - 0.35, 22)))
    for k, (x, y) in enumerate(canais):
        rig = control_rod(c, "B5_%d" % k, 1.95, 0.066)
        for t, z in ((a, 0.02), (T.DESCE, 0.02), (b - 0.35, -1.98), (b, -2.0)): kf(rig, "location", t, (x, y, z))
    obj("Ponte5", box("Ponte5M", (3.9, 0.5, 0.16), MAT["acoE"], 0.03), c, (X, 0.35, 2.62))
    for x, y in canais: obj("Camisa5", cyl("Camisa5M", 0.095, 0.34, MAT["capa"], 20, 0.015), c, (x, y, 2.5))
    agua = volume(c, "Agua5", (X, 0.25, -1.05), (3.3, 1.2, 2.3), 0.04, CIANO, 0.55, CIANO)
    key_input(agua, "Emission Strength", ((a, 0.55), (T.DESCE, 0.55), (b - 0.35, 0.05)))
    key_input(agua, "Density", ((a, 0.05), (T.DESCE, 0.05), (b - 0.35, 0.012)))
    volume(c, "Nevoa5", (X, 0.5, 0), (12, 6, 12), 0.007, (0.5, 0.75, 1.0))
    neutrons_caindo(c, X, "5", a, b, 190, (1.45, 0.9), -1.05, lambda s: 1.0 if s < T.DESCE else max(0.07, 1 - (s - T.DESCE) / (b - 0.35 - T.DESCE)))
    dust(c, X, 130, MAT["po"], a, b, (3.4, 2.5, 4.5))
    three_point(c, X, key=420, fill=90, rim=650)


# ---------------- queda por gravidade / nucleo sem barras ----------------
def topo_do_nucleo(c, X, tag, strength):
    """Placa superior com furos, aro aparafusado e o brilho do nucleo por baixo."""
    R = 1.85; pitch = 0.235
    placa = obj("Placa" + tag, cyl("PlacaT" + tag, R, 0.12, MAT["molhado"], 96, 0.015), c, (X, 0, 0.0))
    furos = [(x, y) for i, j, x, y, barra in lattice(1.5, pitch * 1.0) if (i % 2 == 0 and j % 2 == 0)]
    cut = bmesh.new()
    for x, y in furos:
        bmesh.ops.create_cone(cut, cap_ends=True, segments=24, radius1=0.115, radius2=0.115, depth=0.5, matrix=Matrix.Translation((x, y, 0)))
    cm = bpy.data.meshes.new("Furos" + tag); cut.to_mesh(cm); cut.free()
    k = obj("Furos" + tag, cm, bpy.context.scene.collection, (X, 0, 0))
    md = placa.modifiers.new("Furos", "BOOLEAN"); md.operation = "DIFFERENCE"; md.object = k; md.solver = "EXACT"
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    novo = bpy.data.meshes.new_from_object(placa.evaluated_get(dg)); placa.modifiers.clear(); placa.data = novo; bpy.data.objects.remove(k)
    try: novo.shade_smooth(); novo.set_sharp_from_angle(angle=math.radians(35))
    except Exception: pass
    m = core_glow("Comb" + tag, CIANO, VERDE, strength, 2.4)
    me = cyl("Vareta" + tag, 1.0, 1.0, m, 12)
    if "grade_ring" not in MAT: MAT["grade_ring"] = cyl("AnelGrade", 1.0, 1.0, MAT["capa"], 12)
    for i, j, x, y, _ in lattice(1.55, pitch / 1.0):
        if not (i % 2 == 0 and j % 2 == 0): obj("F%s" % tag, me, c, (X + x, y, -1.0)).scale = (0.055, 0.055, 1.5)
    for x, y in furos:
        obj("Colar" + tag, revolve("ColarM", [(0.115, -0.03), (0.15, -0.03), (0.15, 0.05), (0.115, 0.05)], MAT["haste"], 28), c, (X + x, y, 0.075))
        obj("Poco" + tag, cyl("PocoM" + tag, 0.100, 0.02, m, 24), c, (X + x, y, -0.34))
    porca = cyl("PorcaT" + tag, 0.065, 0.14, MAT["haste"], 6, 0.01)
    obj("Aro" + tag, revolve("AroM" + tag, [(R, -0.45), (R + 0.28, -0.45), (R + 0.28, 0.16), (R, 0.16)], MAT["aco"], 96), c, (X, 0, 0))
    for i in range(40):
        an = i * 2 * math.pi / 40; obj("PT" + tag, porca, c, (X + (R + 0.14) * math.cos(an), (R + 0.14) * math.sin(an), 0.23))
    obj("Costado" + tag, revolve("CostM" + tag, [(R + 0.05, -3.0), (R + 0.2, -3.0), (R + 0.2, -0.45), (R + 0.05, -0.45)], MAT["acoE"], 96), c, (X, 0, 0))
    luzes = [point(c, "Cher%s%d" % (tag, i), (X + p[0], p[1], -0.3), 40, CIANO, 0.3, shadow=False) for i, p in enumerate(((0, 0), (-0.8, -0.4), (0.8, 0.4)))]
    return m, furos, luzes


def build_c6():
    c = col(T.CENAS[5]); X = T.XS[5]; a, b = T.CUT[5], T.CUT[6]; t0, t1 = T.CAI, T.IMPACTO
    m, furos, luzes = topo_do_nucleo(c, X, "6", 11.0)
    H = 2.3
    key_strength(m, ((a, 11.0), (t1, 11.0), (t1 + 0.07, 1.6), (t1 + 0.18, 0.10), (b, 0.06)))
    for l in luzes: key_energy(l, ((a, 55), (t1, 55), (t1 + 0.15, 1.0), (b, 0.6)))
    for k, (x, y) in enumerate(furos):
        x += X
        rig = control_rod(c, "B6_%d" % k, 1.7, 0.085); atraso = random.uniform(0.0, 0.03)
        kf(rig, "location", a, (x, y, 0.62)); kf(rig, "location", t0 - 0.14, (x, y, 0.62)); kf(rig, "location", t0 - 0.06, (x, y, 0.58))
        for fr in range(F(t0 + atraso), F(t1) + 1):                     # queda: z = z0 - g.t^2/2
            u = min(max(((fr - 1) / T.FPS - t0 - atraso) / (t1 - t0 - atraso), 0), 1)
            rig.location = (x, y, 0.58 - H * u * u * 0.96); rig.keyframe_insert("location", frame=fr)
        for lado in (-1, 1):                                            # garras que soltam a haste e recolhem
            g = obj("Garra6", box("GarraM", (0.055, 0.07, 0.17), MAT["acoE"], 0.012), c, (x + lado * 0.07, y, 2.93))
            for tt, p in ((a, (x + lado * 0.07, y, 2.93)), (t0 - 0.18, (x + lado * 0.07, y, 2.93)), (t0 - 0.02, (x + lado * 0.15, y, 2.95)), (t0 + 0.55, (x + lado * 0.15, y, 5.6))):
                kf(g, "location", tt, p)
            vis(g, a, t0 + 0.3)                                         # saem de quadro e somem
    # luzes de alerta vermelhas
    lamp = pbr("Alerta", ALERTA, 0.4, 0.0, ALERTA, 9.0)
    nt = lamp.node_tree; bs = principled(lamp)
    for i, (x, y, z) in enumerate(((-2.55, 0.9, 0.55), (2.55, 0.9, 0.55), (-1.7, 2.1, 1.5), (1.7, 2.1, 1.5))):
        obj("Giro%d" % i, sphere("GiroM%d" % i, 0.10, lamp, 3), c, (X + x, y, z))
        obj("GiroB%d" % i, cyl("GiroBm%d" % i, 0.13, 0.18, MAT["acoE"], 24, 0.02), c, (X + x, y, z - 0.15))
        l = area(c, "Alerta%d" % i, (X + x * 1.05, y - 0.35, z + 0.65), 0, 0.5, ALERTA, (X, 0, 0))
        t = a; k = 0
        while t < b + 0.2:
            on = (k + i) % 2 == 0; key_energy(l, ((t, 190 if on else 18),)); t += 0.28; k += 1
    t = a; k = 0
    while t < b + 0.2:
        bs.inputs["Emission Strength"].default_value = 9.0 if k % 2 == 0 else 3.0; bs.inputs["Emission Strength"].keyframe_insert("default_value", frame=F(t)); t += 0.28; k += 1
    obj("Piso6", box("Piso6M", (14, 14, 0.2), pbr("PisoM", (0.008, 0.011, 0.015), 0.55, 0.3)), c, (X, 0, -3.1))
    flash(c, "Impacto6", (X, 0, -0.2), t1, 0.5, (0.7, 0.95, 1.0), 0)
    nev = volume(c, "Nevoa6", (X, 0.3, 0.8), (10, 9, 6), 0.012, (0.65, 0.75, 0.9))
    neutrons_caindo(c, X, "6", a, t1, 55, (1.2, 0.35), 0.3, lambda s: 1.0 if s < t0 else 0.35)
    dust(c, X, 120, MAT["po"], a, b, (3.4, 2.5, 3.0))
    three_point(c, X, key=330, fill=55, rim=420, z=0.8)


def build_c7():
    c = col(T.CENAS[6]); X = T.XS[6]; a, b = T.CUT[6], T.DURATION
    m, furos, luzes = topo_do_nucleo(c, X, "7", 5.0)
    frames = range(F(a), T.TOTAL_FRAMES + 1)
    v = m.node_tree.nodes["S"].outputs[0]
    for fr in frames:
        u = min(max(((fr - 1) / T.FPS - a) / (b - a - 0.05), 0), 1)
        v.default_value = 5.0 * (14.0 ** (u ** 1.25)); v.keyframe_insert("default_value", frame=fr)       # 5 -> 70
        for l in luzes:
            l.data.energy = 30.0 * (22.0 ** (u ** 1.35)); l.data.keyframe_insert("energy", frame=fr)
    agua = volume(c, "Brilho7", (X, 0, 0.55), (3.4, 3.4, 1.2), 0.02, CIANO, 0.04, CIANO)
    key_input(agua, "Emission Strength", ((a, 0.12), (b - 0.9, 0.55), (b, 2.6)))
    for i in range(520):                                      # tempestade de neutrons que se multiplica
        s = a - 0.15 + (b - a) * math.sqrt(random.random())
        x, y = random.choice(furos) if i % 3 else (random.uniform(-1.4, 1.4), random.uniform(-1.4, 1.4))
        p = Vector((X + x, y, 0.05))
        d = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(0.15, 1.5))).normalized()
        neutron(c, "N7_%d" % i, ((s, p), (s + 0.55, p + d * random.uniform(1.6, 3.4))), 0.022)
    volume(c, "Nevoa7", (X, 0.3, 0.8), (10, 9, 6), 0.014, (0.5, 0.8, 1.0))
    dust(c, X, 120, MAT["po"], a, b, (3.4, 2.5, 3.0))
    three_point(c, X, key=260, fill=60, rim=480, z=0.4)


# ---------------- camera / exposicao ----------------
def shake(t):
    """deslocamento do tremor: pancada curta no impacto (C6) e vibracao crescente (C7)."""
    amp = 0.0
    if T.IMPACTO <= t < T.CUT[6]: amp = 0.17 * math.exp(-(t - T.IMPACTO) / 0.16)
    elif t >= T.CUT[6]: amp = 0.008 + 0.075 * ((t - T.CUT[6]) / (T.DURATION - T.CUT[6])) ** 2.2
    elif T.HIT <= t < T.HIT + 0.35: amp = 0.045 * math.exp(-(t - T.HIT) / 0.1)
    return amp * Vector((math.sin(t * 83.0), 0, math.sin(t * 61.0 + 1.3)))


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
    # tremor aplicado como delta (nao mexe nas curvas Bezier)
    for fr in range(1, T.TOTAL_FRAMES + 1):
        d = shake((fr - 1) / T.FPS)
        cam.delta_location = d; cam.keyframe_insert("delta_location", frame=fr)
        tgt.delta_location = d * 0.45; tgt.keyframe_insert("delta_location", frame=fr)
    # exposicao: o clarao final estoura na lente e a Cena 1 nasce ainda "queimando" (loop)
    sc.view_settings.exposure = -0.25
    ex = sc.compositing_node_group.nodes["Clarao"].inputs["Exposure"]
    pts = [(0.0, 1.5), (0.12, 0.55), (0.34, 0.0), (T.DURATION - 0.75, 0.0), (T.DURATION - 0.38, 0.9), (T.DURATION - 0.18, 2.4), ((T.TOTAL_FRAMES - 1) / T.FPS, 4.6)]
    for t, e in pts:
        ex.default_value = e; ex.keyframe_insert("default_value", frame=F(t))
    gl = sc.compositing_node_group.nodes["Glare"]
    for t, s, th in ((0.0, 0.55, 0.9), (T.DURATION - 0.8, 0.55, 0.9), ((T.TOTAL_FRAMES - 1) / T.FPS, 1.0, 0.45)):
        gl.inputs["Strength"].default_value = s; gl.inputs["Strength"].keyframe_insert("default_value", frame=F(t))
        gl.inputs["Threshold"].default_value = th; gl.inputs["Threshold"].keyframe_insert("default_value", frame=F(t))
    cd.clip_start = 0.05; cd.clip_end = 55
    sc.frame_set(1)


def save():
    apply_visibility()
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "scene.blend"))
    print("scene.blend salvo; frames", bpy.context.scene.frame_end, "objetos", len(bpy.data.objects))


STEPS = (build_base, materials, build_c1, build_c2, build_c3, build_c4, build_c5, build_c6, build_c7, build_camera, save)
if __name__ == "__main__":
    for step in STEPS:
        print("etapa", step.__name__, flush=True); step()
    print("SCENE_OK")
