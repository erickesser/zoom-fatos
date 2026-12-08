"""scene.py - O Cabo Submarino (Blender 5.1, EEVEE). Uma Collection por cena + Collection_Global. Le timeline.py.
Uso: blender -b --threads 12 -P gpu.py -P scene.py"""
import bpy, bmesh, math, os, sys, random, importlib
from mathutils import Vector, Matrix, noise as mn
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
importlib.reload(T)
from blocos import *
random.seed(11)
F = T.f
BG = lin("#02050A")
CIANO2 = (0.35, 0.85, 1.0)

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
    sc.view_settings.exposure = -0.3
    cd.clip_start = 0.02; cd.clip_end = 70
    sc.frame_set(1)



# ================================================================ comuns
def area(c, name, loc, target, energy, color, size=2.0, size_y=None):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.color = color; l.size = size
    if size_y: l.shape = "RECTANGLE"; l.size_y = size_y
    o = link(bpy.data.objects.new(name, l), c); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_glossy = False
    return o


def emis(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1)
    s = nt.nodes.new("ShaderNodeValue"); s.name = "S"; s.outputs[0].default_value = strength
    L(s.outputs[0], em.inputs["Strength"]); L(em.outputs[0], out.inputs["Surface"]); return m


def key_val(sock, pairs):
    for t, v in pairs:
        sock.default_value = v; sock.keyframe_insert("default_value", frame=F(t))


def terreno(x, y): return 0.16 * mn.noise(Vector((x * 0.35, y * 0.35, 1.3))) + 0.05 * mn.noise(Vector((x * 1.7, y * 1.7, 4.1))) - 0.45


def mat_areia():
    m = pbr("Lodo", lin("#1b1d1c"), 0.92, 0.0); nt = m.node_tree; b = principled(m); L = nt.links.new
    tc = nt.nodes.new("ShaderNodeTexCoord"); n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 60; n1.inputs["Detail"].default_value = 8
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 3
    rp = nt.nodes.new("ShaderNodeValToRGB"); e = rp.color_ramp.elements; e[0].color = (0.012, 0.014, 0.014, 1); e[1].color = (0.05, 0.05, 0.045, 1)
    bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.6; bu.inputs["Distance"].default_value = 0.02
    L(tc.outputs["Object"], n1.inputs["Vector"]); L(tc.outputs["Object"], n2.inputs["Vector"]); L(n2.outputs["Fac"], rp.inputs["Fac"]); L(rp.outputs[0], b.inputs["Base Color"])
    L(n1.outputs["Fac"], bu.inputs["Height"]); L(bu.outputs[0], b.inputs["Normal"]); return m


def fundo_marinho(c, Y, x0, x1, w=16, res=1.0):
    bm = bmesh.new(); nx = int((x1 - x0) / res); ny = int(2 * w / res)
    vs = [[bm.verts.new((x0 + i * res, Y - w + j * res, terreno(x0 + i * res, Y - w + j * res - Y))) for j in range(ny + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(ny): bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    me = bpy.data.meshes.new("Fundo"); bm.to_mesh(me); bm.free(); me.shade_smooth(); me.materials.append(mat_areia())
    return obj("Fundo", me, c)


def mat_cabo():
    m = pbr("PE", lin("#33363a"), 0.5, 0.0); nt = m.node_tree; b = principled(m); L = nt.links.new
    tc = nt.nodes.new("ShaderNodeTexCoord"); n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 120; n.inputs["Detail"].default_value = 6
    bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.35; bu.inputs["Distance"].default_value = 0.01
    L(tc.outputs["Object"], n.inputs["Vector"]); L(n.outputs["Fac"], bu.inputs["Height"]); L(bu.outputs[0], b.inputs["Normal"]); return m


def cabo_curva(c, Y, x0, x1, raio=0.09, amp=1.2, freq=0.22, fase=0.0, nome="Cabo", mat=None):
    pts = []
    n = int((x1 - x0) / 0.8) + 2
    for i in range(n):
        x = x0 + (x1 - x0) * i / (n - 1); y = Y + amp * math.sin(x * freq + fase) + 0.4 * mn.noise(Vector((x * 0.1, fase, 0)))
        pts.append((x, y, terreno(x, y - Y) + raio * 0.8))
    cu = bpy.data.curves.new(nome, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = raio; cu.bevel_resolution = 5; cu.use_fill_caps = True
    sp = cu.splines.new("NURBS"); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    sp.order_u = 4; sp.use_endpoint_u = True; sp.resolution_u = 6
    cu.materials.append(mat or mat_cabo()); return obj(nome, cu, c), pts


def rochas(c, Y, x0, x1, n, mat):
    for i in range(n):
        x = random.uniform(x0, x1); y = Y + random.choice((-1, 1)) * random.uniform(1.8, 9)
        r = random.uniform(0.15, 0.7)
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        for v in bm.verts: v.co *= 1 + 0.35 * mn.noise(v.co * 1.7 + Vector((i, 0, 0)))
        me = bpy.data.meshes.new("R%d" % i); bm.to_mesh(me); bm.free(); me.shade_smooth(); me.materials.append(mat)
        o = obj("Rocha%d" % i, me, c, (x, y, terreno(x, y - Y) + r * 0.25)); o.scale = (r * 1.3, r, r * 0.6); o.rotation_euler[2] = random.uniform(0, 3)


def mat_basalto():
    return metal("Basalto", lin("#161819"), 0.45, 0.85, 0.5, 4.0, 0.0)


def neve(c, Y, x0, x1, n, w=5, z0=-0.3, z1=3.0, f0=None, f1=None):
    """Marine snow: particulas organicas em suspensao, derivando devagar."""
    m = emis("Neve", (0.55, 0.7, 0.8), 1.4); me = sphere("Neve", 0.008, m, 1)
    cams = []
    for a, b, keys in T.SEGS:
        for (t0_, p0, _g, _l, _f), (t1_, p1, _g2, _l2, _f2) in zip(keys, keys[1:]):
            if abs(p0[1] - Y) < 30: cams += [Vector(p0).lerp(Vector(p1), k / 8) for k in range(9)]
    for i in range(n):
        p = (random.uniform(x0, x1), Y + random.uniform(-w, w), random.uniform(z0, z1))
        if any((Vector(p) - q).length < 1.6 for q in cams): continue
        o = obj("Neve%d" % i, me, c, p); o.scale = [random.uniform(0.5, 1.2)] * 3
        o.keyframe_insert("location", frame=F(f0 if f0 is not None else T.CUT[0]))
        o.location = (p[0] + random.uniform(-0.25, 0.25), p[1] + random.uniform(-0.2, 0.2), p[2] - random.uniform(0.1, 0.4))
        o.keyframe_insert("location", frame=F(f1 if f1 is not None else T.DURATION))
    linear_all(c)


def linear_all(c):
    for o in c.objects: linear(o)


def agua(c, center, size, dens=0.005, cor=(0.05, 0.12, 0.17)):
    return volume(c, "Agua", center, size, dens, cor)


PULSO = None
def pulso_mat(forca=14.0, cor=(0.55, 0.95, 1.0)): return emis("Pulso", cor, forca)


def pulso(c, name, path, t0, t1, mat, rad=0.03, alongar=4.0):
    """Pulso de luz: esfera alongada que corre de path[0] a path[1] (linear) entre t0 e t1."""
    me = sphere(name, rad, mat, 1); o = obj(name, me, c, path[0]); o.scale = (alongar, 1, 1)
    o.keyframe_insert("location", frame=F(t0)); o.location = path[1]; o.keyframe_insert("location", frame=F(t1))
    linear(o); vis(o, t0, t1); return o


def spot_rov(cam, energy, cor=(0.8, 0.95, 1.0)):
    l = bpy.data.lights.new("ROV", "SPOT"); l.energy = energy; l.color = cor; l.spot_size = math.radians(48); l.spot_blend = 0.6; l.shadow_soft_size = 0.15
    o = bpy.data.objects.new("ROV", l); col("Collection_Global").objects.link(o)
    bpy.context.view_layer.update(); o.parent = cam; o.location = (0.0, 0.25, 0.0); o.rotation_euler = (0, 0, 0)
    for t, e in ((0, 1.7), (T.CUT[1] - 0.02, 1.7), (T.CUT[1], 0.0), (T.CUT[4] - 0.02, 0.0), (T.CUT[4], 1.5), (T.CUT[5] - 0.02, 1.5), (T.CUT[5], 2.4), (T.DURATION, 2.4)):
        l.energy = energy * e; l.keyframe_insert("energy", frame=F(t))
    for fc in fcs(l):
        for k in fc.keyframe_points: k.interpolation = "CONSTANT"
    return o


# ================================================================ Cena 1 - cabo abissal
def build_c1():
    c = col(T.CENAS[0]); Y = T.Y1
    fundo_marinho(c, Y, -16, 24, 12, 0.5)
    cabo_curva(c, Y, -14, 22, 0.09, 1.1, 0.25, 0.4, "Cabo1")
    rochas(c, Y, -12, 22, 26, mat_basalto())
    neve(c, Y, -12, 20, 420, 5, -0.3, 2.2, 0.0, T.CUT[1])
    agua(c, (4, Y, 0.8), (40, 24, 6), 0.0045)
    area(c, "Rim1", (6, Y + 6, 3), (4, Y, 0), 180, (0.1, 0.35, 0.55), 4)


# ================================================================ Cena 2 - globo e 95%
def great_circle(a, b, n=64, lift=0.05):
    a, b = Vector(a).normalized(), Vector(b).normalized(); ang = a.angle(b); pts = []
    for i in range(n + 1):
        u = i / n; v = (a * math.sin((1 - u) * ang) + b * math.sin(u * ang)) / math.sin(ang)
        pts.append(v.normalized() * (1 + lift + 0.10 * math.sin(math.pi * u)))
    return pts


def ll(lat, lon):
    la, lo = math.radians(lat), math.radians(lon); return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))


def build_c2():
    c = col(T.CENAS[1]); Y = T.Y2; R = 2.7; ZC = 1.0
    m = pbr("Globo", lin("#04101c"), 0.55, 0.0); nt = m.node_tree; b = principled(m); L = nt.links.new
    tc = nt.nodes.new("ShaderNodeTexCoord"); n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 1.6; n1.inputs["Detail"].default_value = 8
    rp = nt.nodes.new("ShaderNodeValToRGB"); e = rp.color_ramp.elements; e[0].position = 0.5; e[1].position = 0.53; e[0].color = (0.012, 0.045, 0.085, 1); e[1].color = (0.07, 0.085, 0.09, 1)
    L(tc.outputs["Object"], n1.inputs["Vector"]); L(n1.outputs["Fac"], rp.inputs["Fac"]); L(rp.outputs[0], b.inputs["Base Color"])
    g = obj("Globo", sphere("Globo", R, m, 5), c, (0, Y, ZC))
    rotd = 360.0
    pares = [((40, -74), (51, 0)), ((-23, -43), (6, 3)), ((35, 139), (37, -122)), ((1, 103), (-33, 18)), ((-34, 151), (22, 114)), ((19, 73), (43, 5)), ((-8, -35), (-34, 18)), ((60, -150), (35, 139))]
    mc = emis("FeixeDados", (0.45, 0.9, 1.0), 6.0)
    for i, (p, q) in enumerate(pares):
        pts = [(Y_ * R, ) for Y_ in []]
        pp = [Vector(v) * R for v in great_circle(ll(*p), ll(*q))]
        o = poly("Rota%d" % i, [(v.x, v.y, v.z) for v in pp], 0.011, mc, c); o.location = (0, Y, ZC)
        draw(o, T.CUT[1] + 0.3 + 0.18 * i, T.CUT[1] + 1.4 + 0.18 * i)
    # rotacao lenta do globo + rotas (pai comum)
    for o in [x for x in c.objects if x.name.startswith("Rota") or x.name == "Globo"]: vis(o, T.CUT[1], T.C2B)
    pai = empty("GloboPai", (0, Y, ZC), c); bpy.context.view_layer.update()
    for o in [x for x in c.objects if x.name.startswith("Rota") or x.name == "Globo"]:
        mw = o.matrix_world.copy(); o.parent = pai; o.matrix_parent_inverse = pai.matrix_world.inverted()
    pai.rotation_euler = (0, 0, math.radians(-20)); pai.keyframe_insert("rotation_euler", frame=F(T.CUT[1]))
    pai.rotation_euler = (0, 0, math.radians(35)); pai.keyframe_insert("rotation_euler", frame=F(T.CUT[2])); linear(pai)
    # barra de vidro 95% x 5%
    W = 4.8; z = -2.2
    vidro = pbr("Vidro95", lin("#9fe8ff"), 0.05, 0.0, (0.35, 0.85, 1.0), 2.2); pb = principled(vidro)
    for nm, v in (("Transmission Weight", 0.5), ("IOR", 1.46)):
        try: pb.inputs[nm].default_value = v
        except Exception as ex: print("vidro", nm, ex)
    b95 = obj("Barra95", box("Barra95", (W * 0.95, 0.35, 0.5), vidro, 0.04), c, (-W / 2 + W * 0.95 / 2, Y, z))
    b5 = obj("Barra5", box("Barra5", (W * 0.05, 0.35, 0.5), pbr("Sat", lin("#4a4f55"), 0.3, 0.6), 0.02), c, (W / 2 - W * 0.025, Y, z))
    b95.scale = (0.001, 1, 1); b95.location.x = -W / 2 + 0.0005; b95.keyframe_insert("scale", frame=F(T.C2B)); b95.keyframe_insert("location", frame=F(T.C2B))
    b95.scale = (1, 1, 1); b95.location.x = -W / 2 + W * 0.95 / 2; b95.keyframe_insert("scale", frame=F(T.C2B + 0.7)); b95.keyframe_insert("location", frame=F(T.C2B + 0.7))
    vis(b5, T.C2B, T.CUT[2]); vis(b95, T.C2B - 0.01, T.CUT[2])
    def texto(nm, s, size, loc, mat):
        cu = bpy.data.curves.new(nm, "FONT"); cu.body = s; cu.size = size; cu.align_x = "CENTER"; cu.extrude = 0.02; cu.materials.append(mat)
        o = obj(nm, cu, c, loc); o.rotation_euler = (math.pi / 2, 0, 0); return o
    t95 = texto("T95", "95%+", 1.5, (0, Y - 0.1, z + 0.95), emis("T95", (0.9, 0.98, 1.0), 3.0)); vis(t95, T.C2B + 0.1, T.CUT[2])
    texto("Tcabos", "cabos submarinos", 0.34, (-1.0, Y - 0.1, z - 0.62), emis("Tc", (0.7, 0.9, 1.0), 1.6)); vis(c.objects["Tcabos"], T.C2B + 0.2, T.CUT[2])
    texto("Tsat", "satélites", 0.26, (1.9, Y - 0.1, z - 0.55), emis("Ts", (0.6, 0.62, 0.66), 1.2)); vis(c.objects["Tsat"], T.C2B + 0.2, T.CUT[2])
    area(c, "K2", (-5, Y - 8, 6), (0, Y, ZC), 700, (0.85, 0.93, 1.0), 4)
    area(c, "R2", (6, Y + 5, 3), (0, Y, ZC), 900, (0.1, 0.45, 0.9), 3)
    area(c, "F2", (3, Y - 8, -3), (0, Y, -1), 160, (0.7, 0.85, 1.0), 4)
    for o in c.objects:
        if o.name.startswith("Nada"): pass


# ================================================================ Cena 3 - fibras de vidro
def build_c3():
    c = col(T.CENAS[2]); Y = T.Y3; L0, L1 = -4.0, 4.0
    cap = pbr("CapaCorte", lin("#33363a"), 0.5, 0.0)
    ocos = obj("Capa", revolve("Capa", [(0.62, L0), (0.62, -0.2), (0.46, -0.2), (0.46, L0)], cap, 64), c, (0, Y, 0)); ocos.rotation_euler = (0, math.pi / 2, 0)
    ocos2 = obj("Aco", revolve("Aco", [(0.46, L0), (0.46, 0.35), (0.38, 0.35), (0.38, L0)], metal("Aco", lin("#9aa0a6"), 0.25, 0.45, 0.4, 8, 0.95), 64), c, (0, Y, 0)); ocos2.rotation_euler = (0, math.pi / 2, 0)
    # feixe de fibras: nucleo (gel) translucido e 19 fibras
    vidro = pbr("FibraVidro", (1, 1, 1), 0.02, 0.0); pb = principled(vidro)
    for nm, v in (("Transmission Weight", 1.0), ("IOR", 1.46)):
        try: pb.inputs[nm].default_value = v
        except Exception as ex: print("fibra", nm, ex)
    nuc = emis("NucleoFibra", (0.5, 0.92, 1.0), 4.0)
    pm = pulso_mat(26.0); fibras = []
    ring = [(0, 0)] + [(0.1 * math.cos(a), 0.1 * math.sin(a)) for a in [i * math.pi / 3 for i in range(6)]] + [(0.2 * math.cos(a), 0.2 * math.sin(a)) for a in [i * math.pi / 6 for i in range(12)]]
    for i, (py, pz) in enumerate(ring):
        o = obj("Fibra%d" % i, cyl("Fibra%d" % i, 0.034, L1 - L0, vidro, 14), c, ((L0 + L1) / 2, Y + py, pz)); o.rotation_euler = (0, math.pi / 2, 0)
        k = obj("NucFib%d" % i, cyl("NucFib%d" % i, 0.006, L1 - L0, nuc, 8), c, ((L0 + L1) / 2, Y + py, pz)); k.rotation_euler = (0, math.pi / 2, 0)
        fibras.append((py, pz))
    t0 = T.C3B
    for i, (py, pz) in enumerate(fibras):
        n = 5; per = 1.15
        for j in range(n):
            ts = t0 + j * 0.42 + (i % 7) * 0.05
            if ts + per > T.CUT[3]: break
            pulso(c, "Pulso%d_%d" % (i, j), ((L0, Y + py, pz), (L1, Y + py, pz)), ts, ts + per, pm, 0.026, 6.0)
    area(c, "K3", (-3, Y - 3, 3), (0, Y, 0), 380, (0.85, 0.92, 1.0), 2.5)
    area(c, "R3", (3, Y + 3, 1.5), (1, Y, 0), 520, (0.2, 0.6, 1.0), 2.0)
    area(c, "F3", (1, Y - 3, -2.5), (1, Y, 0), 120, (1.0, 0.8, 0.55), 3.0)
    agua(c, (0, Y, 0), (14, 8, 6), 0.02, (0.04, 0.11, 0.18))


# ================================================================ Cena 4 - camadas (corte escalonado, eixo Z)
def build_c4():
    c = col(T.CENAS[3]); Y = T.Y4; Z0 = 0.0
    pai = empty("CaboPai", (0, Y, 0), c)
    pe = pbr("PE4", lin("#3d4146"), 0.45, 0.0)
    aco = metal("Aco4", lin("#aeb4ba"), 0.22, 0.4, 0.5, 9, 0.95)
    pc = pbr("Policarb", lin("#c9d6dc"), 0.2, 0.0); pp = principled(pc)
    for nm, v in (("Transmission Weight", 0.6), ("IOR", 1.58)):
        try: pp.inputs[nm].default_value = v
        except Exception as ex: print("pc", nm, ex)
    cu = metal("Cobre4", lin("#B87333"), 0.2, 0.32, 0.25, 12, 0.95)
    vidro = pbr("Fib4", (1, 1, 1), 0.02, 0.0); pv = principled(vidro)
    try: pv.inputs["Transmission Weight"].default_value = 1.0; pv.inputs["IOR"].default_value = 1.46
    except Exception as ex: print(ex)
    nuc = emis("Nuc4", (0.5, 0.92, 1.0), 5.0)
    # alturas: a camada externa termina primeiro (corte escalonado)
    camadas = [("PE", 0.55, 0.47, 0.2, pe), ("Aco", 0.47, 0.39, 0.8, None), ("Policarb", 0.39, 0.32, 1.4, pc), ("Cobre", 0.32, 0.24, 2.0, cu)]
    zb = -2.4
    for nm, ro, ri, zt, m in camadas:
        if m is None: continue
        o = obj(nm, revolve(nm, [(ro, zb), (ro, zt), (ri, zt), (ri, zb)], m, 72), c, (0, 0, 0)); child(o, pai)
    # armadura: 28 fios de aco trancados sobre o anel
    for i in range(28):
        a = 2 * math.pi * i / 28; r = 0.43
        o = obj("Fio%d" % i, cyl("Fio%d" % i, 0.036, 0.8 - zb, aco, 10), c, (r * math.cos(a), r * math.sin(a), (zb + 0.8) / 2)); o.scale[2] = 1.0
        child(o, pai)
    bpy.context.view_layer.update()
    # nucleo: tubo de cobre cheio de fibras
    for i, (py, pz) in enumerate([(0, 0)] + [(0.09 * math.cos(a), 0.09 * math.sin(a)) for a in [i * math.pi / 3 for i in range(6)]]):
        o = obj("F4_%d" % i, cyl("F4_%d" % i, 0.03, 4.6 + 0.0, vidro, 12), c, (py, pz, (zb + 2.2) / 2 + 0.0)); child(o, pai)
        k = obj("N4_%d" % i, cyl("N4_%d" % i, 0.006, 4.6, nuc, 8), c, (py, pz, (zb + 2.2) / 2)); child(k, pai)
    pai.rotation_euler[2] = 0; pai.keyframe_insert("rotation_euler", frame=F(T.CUT[3]))
    pai.rotation_euler[2] = math.radians(150); pai.keyframe_insert("rotation_euler", frame=F(T.CUT[4])); linear(pai)
    area(c, "K4", (-3, Y - 4, 4), (0, Y, 1), 520, (1.0, 0.96, 0.9), 2.5)
    area(c, "R4", (3.5, Y + 2.5, 2.5), (0, Y, 1), 600, (0.2, 0.65, 1.0), 1.5, 5.0)
    area(c, "F4", (2.5, Y - 4, 0), (0, Y, 1), 160, (1.0, 0.6, 0.3), 3.0)
    chao = metal("Mesa4", lin("#06080a"), 0.2, 0.4, 0.05, 2, 0.8); obj("Mesa4", box("Mesa4", (30, 30, 0.2), chao), c, (0, Y, zb - 0.15))
    agua(c, (0, Y, 0.5), (14, 10, 8), 0.012, (0.04, 0.10, 0.16))


# ================================================================ Cena 5 - repetidor
def build_c5():
    c = col(T.CENAS[4]); Y = T.Y5
    fundo_marinho(c, Y, -14, 14, 10, 0.5)
    cabo_curva(c, Y, -13, -2.2, 0.09, 0.5, 0.3, 1.0, "CaboL"); cabo_curva(c, Y, 2.2, 13, 0.09, 0.5, 0.3, 2.0, "CaboR")
    tit = metal("Titanio", lin("#9b9fa3"), 0.28, 0.5, 0.4, 5, 0.95); cob = metal("CobreBe", lin("#a86b3d"), 0.25, 0.4, 0.3, 8, 0.9)
    perfil = [(0.0, -2.0), (0.34, -2.0), (0.46, -1.8), (0.58, -1.5), (0.6, -1.2), (0.6, 1.2), (0.58, 1.5), (0.46, 1.8), (0.34, 2.0), (0.0, 2.0)]
    z0 = terreno(0, 0) + 0.62
    corpo = obj("Repetidor", revolve("Repetidor", perfil, tit, 96, closed=False), c, (0, Y, z0)); corpo.rotation_euler = (0, math.pi / 2, 0)
    for i, x in enumerate((-1.1, -0.35, 0.35, 1.1)):
        o = obj("Anel%d" % i, revolve("Anel%d" % i, [(0.615, x - 0.07), (0.615, x + 0.07), (0.572, x + 0.07), (0.572, x - 0.07)], cob, 96), c, (0, Y, z0)); o.rotation_euler = (0, math.pi / 2, 0)
    for sgn in (-1, 1):                                  # juncao flexivel
        o = obj("Junta%d" % sgn, revolve("Junta%d" % sgn, [(0.0, 0.0), (0.2, 0.0), (0.12, 0.45), (0.09, 0.45), (0.0, 0.45)], mat_cabo(), 40, closed=False), c, (sgn * 2.0, Y, z0)); o.rotation_euler = (0, sgn * math.pi / 2, 0)
        for k in range(10):
            a = 2 * math.pi * k / 10
            obj("Parafuso%d_%d" % (sgn, k), cyl("P", 0.028, 0.06, tit, 8), c, (sgn * 1.55, Y + 0.5 * math.cos(a), z0 + 0.5 * math.sin(a))).rotation_euler = (0, math.pi / 2, 0)
    # janela de corte: painel de vidro escuro com nucleo optico (sinal fraco -> forte)
    jan = obj("Janela", box("Janela", (1.5, 0.05, 0.42), pbr("JanelaV", lin("#05090d"), 0.08, 0.0), 0.02), c, (0, Y - 0.595, z0 + 0.1))
    fraco = emis("Fraco", (0.5, 0.9, 1.0), 2.0); forte = emis("Forte", (0.6, 0.98, 1.0), 2.0)
    obj("SinalFraco", box("SinalFraco", (0.6, 0.02, 0.025), fraco), c, (-0.45, Y - 0.625, z0 + 0.1))
    obj("SinalForte", box("SinalForte", (0.6, 0.02, 0.11), forte), c, (0.45, Y - 0.625, z0 + 0.1))
    for nm, mat, a, b in (("Fraco", fraco, 0.2, 2.2), ("Forte", forte, 0.4, 16.0)):
        s = mat.node_tree.nodes["S"].outputs[0]; key_val(s, [(T.CUT[4], a), (T.C5B - 0.2, a), (T.C5B + 0.5, b), (T.CUT[5], b)])
    cobl = emis("CobreEnergia", (1.0, 0.55, 0.2), 1.8)
    obj("LinhaCobre", box("LinhaCobre", (4.6, 0.025, 0.02), cobl), c, (0, Y - 0.605, z0 - 0.15))
    key_val(cobl.node_tree.nodes["S"].outputs[0], [(T.CUT[4], 1.4), (T.CUT[5], 2.4)])
    pm = pulso_mat(14.0)
    for j in range(4):
        pulso(c, "PFraco%d" % j, ((-4.0, Y, z0), (-1.0, Y, z0)), T.CUT[4] + 0.2 + j * 0.9, T.CUT[4] + 0.9 + j * 0.9, emis("PF%d" % j, (0.5, 0.9, 1.0), 4.0), 0.02, 5)
    for j in range(5):
        pulso(c, "PForte%d" % j, ((1.0, Y, z0), (6.0, Y, z0)), T.C5B + 0.3 + j * 0.5, T.C5B + 1.2 + j * 0.5, pm, 0.045, 7)
    rochas(c, Y, -10, 10, 14, mat_basalto())
    neve(c, Y, -9, 9, 360, 4, -0.2, 2.2, T.CUT[4], T.CUT[5])
    agua(c, (0, Y, 0.8), (30, 20, 5), 0.0045)
    area(c, "Rim5", (5, Y + 5, 3), (0, Y, 0.5), 220, (0.1, 0.4, 0.6), 4)


# ================================================================ Cena 6 - pulsos de luz
def build_c6():
    c = col(T.CENAS[5]); Y = T.Y6
    fundo_marinho(c, Y, -18, 120, 24, 0.9)
    m6 = pbr("PE6", lin("#585d63"), 0.38, 0.0)
    cab, pts = cabo_curva(c, Y, -14, 112, 0.14, 1.6, 0.12, 2.3, "Cabo6", m6)
    for k in range(7):                                   # luzes de contorno ao longo do cabo (ROV distante + brilho do proprio sinal)
        px = -6 + k * 9.0; py = Y + 1.6 * math.sin(px * 0.12 + 2.3)
        area(c, "Luz6_%d" % k, (px - 1.5, py - 3.2, 2.4), (px + 2.0, py, -0.2), 1500, (0.55, 0.8, 1.0), 2.0, 5.0)
        area(c, "Rim6_%d" % k, (px + 2.0, py + 3.0, 1.6), (px, py, 0), 900, (0.25, 0.6, 1.0), 1.0, 6.0)
    rochas(c, Y, -12, 100, 60, mat_basalto())
    cut = emis("CorteOptico", (0.5, 0.92, 1.0), 2.4)
    path = [(p[0], p[1], p[2] + 0.135) for p in pts]
    poly("Corte6", path, 0.012, cut, c)
    pm = pulso_mat(40.0)
    for j in range(46):
        x0 = -12 + (j % 23) * 2.9 + (j // 23) * 1.3; dist = 70.0
        k0 = T.CUT[5] - 0.2; ps = Vector((0, 0, 0))
        def pos(x):
            i = max(0, min(len(pts) - 2, int((x + 14) / 0.8))); p = pts[i]; return (x, p[1], p[2] + 0.14)
        # varios pontos para seguir a curva
        o = obj("P6_%d" % j, sphere("P6", 0.055, pm, 1), c, pos(x0)); o.scale = (6.0, 1, 1)
        n = 14
        for s in range(n + 1):
            x = x0 + dist * s / n; o.location = pos(x); o.keyframe_insert("location", frame=F(k0 + (T.DURATION - k0) * s / n))
        linear(o)
    neve(c, Y, -12, 40, 380, 7, -0.3, 3.5, T.CUT[5], T.DURATION)
    agua(c, (45, Y, 1.2), (150, 44, 8), 0.0045)
    area(c, "Rim6", (4, Y + 6, 3.5), (6, Y, 0), 1100, (0.1, 0.4, 0.65), 5)


def build_c7():
    empty("Cartela_composta_no_encode_py", (0, 0, 0), col(T.CENA7))


def build_rov():
    spot_rov(bpy.data.objects["Cam"], 2600)


def save():
    apply_visibility()
    for o in col(T.CENA7).objects: o.hide_render = True; o.hide_viewport = True
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "scene.blend"))
    print("scene.blend salvo; frames", bpy.context.scene.frame_end, "objetos", len(bpy.data.objects))


STEPS = (build_base, build_c1, build_c2, build_c3, build_c4, build_c5, build_c6, build_c7, build_camera, build_rov, save)
if __name__ == "__main__":
    for step in STEPS:
        print("etapa", step.__name__, flush=True); step()
    print("SCENE_OK")
