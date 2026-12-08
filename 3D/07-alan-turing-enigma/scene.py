"""scene.py - Alan Turing / Enigma (Blender 5.1, Cycles OPTIX). Uma Collection por cena + Collection_Global. Le timeline.py.
Uso: blender -b --threads 12 -P gpu.py -P scene.py"""
import bpy, bmesh, math, os, sys, random, importlib
from mathutils import Vector, Matrix, noise as mn
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import timeline as T
importlib.reload(T)
from blocos import *
random.seed(23)
F = T.f
BG = lin("#07080B")
QUENTE = (1.0, 0.60, 0.30)      # tungstenio 2800 K
FRIA = (0.55, 0.70, 1.0)        # janela noturna
TEX = os.path.join(HERE, "assets", "tex")
PI = math.pi


# ================================================================ base
def build_base():
    sc = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
    sc.render.resolution_x, sc.render.resolution_y = T.RES; sc.render.fps = T.FPS
    sc.frame_start, sc.frame_end = 1, T.TOTAL_FRAMES
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    for k, v in (("device", "GPU"), ("samples", 48), ("use_adaptive_sampling", True), ("adaptive_threshold", 0.03), ("use_denoising", True),
                 ("denoiser", "OPTIX"), ("use_auto_tile", True), ("tile_size", 512), ("max_bounces", 8), ("diffuse_bounces", 3), ("glossy_bounces", 4),
                 ("transmission_bounces", 8), ("volume_bounces", 0), ("sample_clamp_indirect", 6.0), ("caustics_reflective", False), ("caustics_refractive", False)):
        try: setattr(cy, k, v)
        except Exception as e: print("cycles", k, e)
    sc.render.use_persistent_data = False
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    sc.render.motion_blur_position = "START"            # nao mistura quadros atraves do corte seco
    sc.view_settings.view_transform = "AgX"
    try: sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError as e: print("look", e)
    sc.render.image_settings.file_format = "PNG"
    w = bpy.data.worlds.new("Bletchley"); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputWorld"); mix = nt.nodes.new("ShaderNodeMixShader")
    fundo = nt.nodes.new("ShaderNodeBackground"); fundo.inputs["Color"].default_value = (*BG, 1)
    amb = nt.nodes.new("ShaderNodeBackground"); lp = nt.nodes.new("ShaderNodeLightPath")
    tc = nt.nodes.new("ShaderNodeTexCoord"); no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1.6; no.inputs["Detail"].default_value = 3
    rp = nt.nodes.new("ShaderNodeValToRGB"); e = rp.color_ramp.elements
    e[0].position = 0.34; e[0].color = (0.30, 0.15, 0.055, 1); e[1].position = 0.74; e[1].color = (0.22, 0.30, 0.45, 1)
    e2 = e.new(0.52); e2.color = (0.012, 0.012, 0.016, 1)
    L(tc.outputs["Generated"], no.inputs["Vector"]); L(no.outputs["Fac"], rp.inputs["Fac"]); L(rp.outputs[0], amb.inputs["Color"])
    L(lp.outputs["Is Camera Ray"], mix.inputs["Fac"]); L(amb.outputs[0], mix.inputs[1]); L(fundo.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs["Surface"])
    col("Collection_Global")
    for n in T.CENAS + [T.CENA7]: col(n)
    build_compositor()


def build_compositor():
    """Render -> Glare (Fog Glow, threshold 1.0, sutil) -> Alpha Over (logo do canal) -> saida."""
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new("Comp_ZoomFatos", "CompositorNodeTree"); sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers"); gl = ng.nodes.new("CompositorNodeGlare"); gl.name = "Glare"
    gl.inputs["Type"].default_value = "Fog Glow"; gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = 1.0; gl.inputs["Strength"].default_value = 0.35; gl.inputs["Size"].default_value = 0.5
    im = ng.nodes.new("CompositorNodeImage"); im.image = bpy.data.images.load(os.path.join(HERE, "build", "caps", "logo.png")); im.image.pack()
    sl = ng.nodes.new("CompositorNodeScale"); sl.name = "LogoScale"
    over = ng.nodes.new("CompositorNodeAlphaOver"); go = ng.nodes.new("NodeGroupOutput")
    L = ng.links.new
    L(rl.outputs["Image"], gl.inputs["Image"]); L(im.outputs["Image"], sl.inputs["Image"])
    L(gl.outputs["Image"], over.inputs["Background"]); L(sl.outputs["Image"], over.inputs["Foreground"]); L(over.outputs[0], go.inputs[0])
    sc.render.use_compositing = True


def build_camera():
    sc = bpy.context.scene; g = col("Collection_Global")
    tgt = link(bpy.data.objects.new("CamAlvo", None), g)
    cd = bpy.data.cameras.new("Cam"); cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36
    cd.dof.use_dof = True; cd.dof.aperture_blades = 9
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
                if int(round(kp.co[0])) in cuts and int(round(kp.co[0])) < T.TOTAL_FRAMES: kp.interpolation = "CONSTANT"
    sc.view_settings.exposure = -0.2
    cd.clip_start = 0.05; cd.clip_end = 80
    sc.frame_set(1)


# ================================================================ comuns
def area(c, name, loc, target, energy, color, size=2.0, glossy=True):
    l = bpy.data.lights.new(name, "AREA"); l.shape = "DISK"; l.energy = energy; l.color = color; l.size = size
    o = link(bpy.data.objects.new(name, l), c); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_glossy = glossy; o.visible_camera = False
    return o


def ponto(c, name, loc, energy, color, raio=0.05):
    l = bpy.data.lights.new(name, "POINT"); l.energy = energy; l.color = color; l.shadow_soft_size = raio
    o = link(bpy.data.objects.new(name, l), c); o.location = loc; return o


def emis(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1)
    s = nt.nodes.new("ShaderNodeValue"); s.name = "S"; s.outputs[0].default_value = strength
    L(s.outputs[0], em.inputs["Strength"]); L(em.outputs[0], out.inputs["Surface"]); return m


def vidro(name, color=(1, 1, 1), rough=0.02, ior=1.5):
    m = pbr(name, color, rough, 0.0); b = principled(m)
    b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = ior
    return m


def nz(nt, vec, scale, detail=4.0, stretch=None):
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail
    if stretch:
        mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch
        nt.links.new(vec, mp.inputs["Vector"]); vec = mp.outputs[0]
    nt.links.new(vec, n.inputs["Vector"]); return n.outputs["Fac"]


def faixa(nt, src, a0, a1, b0, b1):
    m = nt.nodes.new("ShaderNodeMapRange"); m.inputs["From Min"].default_value = a0; m.inputs["From Max"].default_value = a1
    m.inputs["To Min"].default_value = b0; m.inputs["To Max"].default_value = b1; nt.links.new(src, m.inputs["Value"]); return m.outputs[0]


def madeira(name, escuro, claro, rough=0.38, eixo=0, verniz=0.25):
    """Carvalho envelhecido: veios alongados no eixo, rugosidade variada, micro-riscos no bump."""
    m = pbr(name, claro, rough, 0.0); nt = m.node_tree; b = principled(m); L = nt.links.new
    tc = nt.nodes.new("ShaderNodeTexCoord"); v = tc.outputs["Object"]
    st = [14.0, 14.0, 14.0]; st[eixo] = 0.9
    veio = nz(nt, v, 1.0, 9, tuple(st)); mancha = nz(nt, v, 1.4, 5)
    soma = nt.nodes.new("ShaderNodeMath"); soma.operation = "ADD"; L(veio, soma.inputs[0]); L(faixa(nt, mancha, 0.3, 0.7, -0.14, 0.14), soma.inputs[1])
    rp = nt.nodes.new("ShaderNodeValToRGB"); e = rp.color_ramp.elements; e[0].position = 0.40; e[0].color = (*escuro, 1); e[1].position = 0.62; e[1].color = (*claro, 1)
    L(soma.outputs[0], rp.inputs["Fac"]); L(rp.outputs[0], b.inputs["Base Color"])
    L(faixa(nt, nz(nt, v, 3.0, 6), 0.3, 0.7, rough - 0.12, rough + 0.22), b.inputs["Roughness"])
    st2 = [220.0, 220.0, 220.0]; st2[eixo] = 6.0
    bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.25; bu.inputs["Distance"].default_value = 0.012
    L(nz(nt, v, 1.0, 3, tuple(st2)), bu.inputs["Height"])
    bu2 = nt.nodes.new("ShaderNodeBump"); bu2.inputs["Strength"].default_value = 0.35; bu2.inputs["Distance"].default_value = 0.01
    L(veio, bu2.inputs["Height"]); L(bu.outputs[0], bu2.inputs["Normal"]); L(bu2.outputs[0], b.inputs["Normal"])
    b.inputs["Coat Weight"].default_value = verniz; b.inputs["Coat Roughness"].default_value = 0.25
    return m


def pintura(name, color, rough=0.45, grao=90.0, forca=0.5, metal_=0.3):
    """Ferro fundido / chapa com pintura texturizada (crinkle)."""
    m = pbr(name, color, rough, metal_); nt = m.node_tree; b = principled(m); L = nt.links.new
    tc = nt.nodes.new("ShaderNodeTexCoord"); v = tc.outputs["Object"]
    bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = forca; bu.inputs["Distance"].default_value = 0.008
    L(nz(nt, v, grao, 2), bu.inputs["Height"]); L(bu.outputs[0], b.inputs["Normal"])
    L(faixa(nt, nz(nt, v, 2.5, 7), 0.3, 0.7, rough - 0.12, rough + 0.2), b.inputs["Roughness"])
    return m


def imagem(name, arquivo, rough=0.8, bump=0.18, grao=60.0, metal_=0.0, mascara=None):
    m = pbr(name, (0.5, 0.5, 0.5), rough, metal_); nt = m.node_tree; b = principled(m); L = nt.links.new
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(TEX, arquivo)); t.image.pack(); t.extension = "EXTEND"
    L(t.outputs["Color"], b.inputs["Base Color"])
    if mascara:
        tm = nt.nodes.new("ShaderNodeTexImage"); tm.image = bpy.data.images.load(os.path.join(TEX, mascara)); tm.image.pack(); tm.image.colorspace_settings.name = "Non-Color"
        L(tm.outputs["Color"], b.inputs["Metallic"])
        bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.6; bu.inputs["Distance"].default_value = 0.006
        L(tm.outputs["Color"], bu.inputs["Height"]); L(bu.outputs[0], b.inputs["Normal"])
    elif bump:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = bump; bu.inputs["Distance"].default_value = 0.01
        L(nz(nt, tc.outputs["Object"], grao, 6), bu.inputs["Height"]); L(bu.outputs[0], b.inputs["Normal"])
    return m


def folha(c, name, w, h, mat, loc, rz=0.0, curl=0.02, nx=40, ny=40, seed=0):
    """Plano subdividido com UV e leve ondulacao."""
    V = []; UV = []; Fc = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny; x, y = (u - 0.5) * w, (v - 0.5) * h
            borda = (abs(u - 0.5) * 2) ** 4 + (abs(v - 0.5) * 2) ** 4
            z = curl * (0.5 + 0.5 * mn.noise(Vector((x * 1.3 + seed, y * 1.3, 0.7)))) * (0.35 + borda)
            V.append((x, y, z)); UV.append((u, v))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i; Fc.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = mesh(name, V, Fc, mat)
    uv = me.uv_layers.new(name="UVMap")
    for poly_ in me.polygons:
        for li in poly_.loop_indices: uv.data[li].uv = UV[me.loops[li].vertex_index]
    o = obj(name, me, c, loc); o.rotation_euler[2] = rz; return o


FONTES = {}
def fonte(arq="arialbd.ttf"):
    if arq not in FONTES: FONTES[arq] = bpy.data.fonts.load(os.path.join(r"C:\Windows\Fonts", arq))
    return FONTES[arq]


def texto(c, name, s, size, loc, mat, rot=(0, 0, 0), arq="arialbd.ttf", extrude=0.0015):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = s; cu.size = size; cu.align_x = "CENTER"; cu.align_y = "CENTER"
    cu.font = fonte(arq); cu.extrude = extrude; cu.resolution_u = 4; cu.materials.append(mat)
    o = obj(name, cu, c, loc); o.rotation_euler = rot; return o


def toro(name, R, r, mat, seg=48, sec=10):
    V = []; Fc = []
    for i in range(seg):
        a = 2 * PI * i / seg
        for j in range(sec):
            b = 2 * PI * j / sec; V.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
    for i in range(seg):
        for j in range(sec):
            p, q = i * sec, ((i + 1) % seg) * sec; k = (j + 1) % sec
            Fc.append((p + j, q + j, q + k, p + k))
    return mesh(name, V, Fc, mat)


def dentada(name, R, r_furo, esp, n, dente, mat):
    """Roda dentada (eixo Z)."""
    bm = bmesh.new(); pts = []
    for i in range(n):
        a = 2 * PI * i / n; p = 2 * PI / n
        for fa, rr in ((0.00, R - dente), (0.18, R), (0.50, R), (0.68, R - dente)):
            pts.append((rr * math.cos(a + fa * p), rr * math.sin(a + fa * p)))
    m = len(pts); ang = [math.atan2(y, x) for x, y in pts]
    V = [(x, y, -esp / 2) for x, y in pts] + [(x, y, esp / 2) for x, y in pts]
    V += [(r_furo * math.cos(a), r_furo * math.sin(a), -esp / 2) for a in ang] + [(r_furo * math.cos(a), r_furo * math.sin(a), esp / 2) for a in ang]
    Fc = []
    for i in range(m):
        j = (i + 1) % m
        Fc.append((i, j, m + j, m + i))
        Fc.append((m + i, m + j, 3 * m + j, 3 * m + i))
        Fc.append((j, i, 2 * m + i, 2 * m + j))
        Fc.append((2 * m + j, 2 * m + i, 3 * m + i, 3 * m + j))
    return mesh(name, V, Fc, mat, smooth=False)


def cabo(c, name, pts, rad, mat):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = rad; cu.bevel_resolution = 4; cu.use_fill_caps = True; cu.resolution_u = 16
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp.bezier_points[i]; bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
    cu.materials.append(mat); return obj(name, cu, c)


def trancado(name, color):
    """Cabo revestido de tecido trancado."""
    m = pbr(name, color, 0.7, 0.0); nt = m.node_tree; b = principled(m); L = nt.links.new
    tc = nt.nodes.new("ShaderNodeTexCoord"); v = tc.outputs["Object"]
    ws = []
    for rz in (0.8, -0.8):
        mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (rz, rz * 0.7, rz); L(v, mp.inputs["Vector"])
        w = nt.nodes.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = 22; L(mp.outputs[0], w.inputs["Vector"]); ws.append(w.outputs["Fac"])
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MAXIMUM"; L(ws[0], mu.inputs[0]); L(ws[1], mu.inputs[1])
    bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = 0.8; bu.inputs["Distance"].default_value = 0.012
    L(mu.outputs[0], bu.inputs["Height"]); L(bu.outputs[0], b.inputs["Normal"]); return m


def poeira(c, Y, centro, raio, n, t0, t1, forca=0.6):
    """Particulas microscopicas no feixe de luz."""
    m = emis("Poeira%d" % int(Y), (1.0, 0.78, 0.5), forca); me = sphere("Mote%d" % int(Y), 0.0045, m, 1)
    cams = []
    for a, b, keys in T.SEGS:
        for k0, k1 in zip(keys, keys[1:]):
            if abs(k0[1][1] - Y) < 40: cams += [Vector(k0[1]).lerp(Vector(k1[1]), i / 8) for i in range(9)]
    for i in range(n):
        p = Vector(centro) + Vector((random.uniform(-raio, raio), random.uniform(-raio, raio), random.uniform(-raio * 0.6, raio)))
        if any((p - q).length < 2.2 for q in cams): continue
        o = obj("Poeira%d_%d" % (int(Y), i), me, c, p); s = random.uniform(0.4, 1.1); o.scale = (s, s, s)
        o.visible_shadow = False
        o.keyframe_insert("location", frame=F(t0)); o.location = p + Vector((random.uniform(-0.15, 0.15), random.uniform(-0.1, 0.1), random.uniform(-0.2, 0.1)))
        o.keyframe_insert("location", frame=F(t1)); linear(o)


def nevoa(c, center, size, dens=0.012):
    volume(c, "Nevoa_" + c.name, center, size, dens * 0.55, (0.75, 0.78, 0.85))


def mats():
    M = {}
    M["carvalho"] = madeira("Carvalho", lin("#2a1608"), lin("#7a4a22"), 0.36, 0, 0.3)
    M["mesa"] = madeira("Mesa", lin("#0d0704"), lin("#342012"), 0.46, 0, 0.18)
    M["preto"] = pintura("Crinkle", lin("#141414"), 0.42, 140, 0.45, 0.25)
    M["ferro"] = pintura("FerroFundido", lin("#191c1d"), 0.48, 55, 0.6, 0.55)
    M["baquelite"] = pbr("Baquelite", lin("#0e0b0a"), 0.22, 0.0)
    M["cromo"] = metal("Cromo", lin("#c9ccd0"), 0.10, 0.26, 0.08, 10, 1.0)
    M["aco"] = metal("AcoEscovado", lin("#8f9499"), 0.24, 0.46, 0.35, 8, 1.0)
    M["latao"] = metal("Latao", lin("#b08a46"), 0.22, 0.42, 0.22, 9, 1.0)
    M["cobre"] = metal("Cobre", lin("#b0673a"), 0.24, 0.40, 0.2, 12, 1.0)
    M["ouro"] = metal("Ouro", lin("#e0b050"), 0.16, 0.30, 0.05, 12, 1.0)
    M["marfim"] = pbr("Marfim", lin("#e6dfc8"), 0.45, 0.0)
    M["tinta"] = pbr("TintaPreta", lin("#0b0908"), 0.6, 0.0)
    M["verm"] = pintura("Vermelho", lin("#6e130d"), 0.38, 30, 0.2, 0.2)
    M["verde"] = pintura("VerdeIngles", lin("#14301f"), 0.35, 30, 0.2, 0.2)
    M["ocre"] = pintura("Ocre", lin("#8a6416"), 0.4, 30, 0.2, 0.2)
    M["negro"] = pintura("NegroDrum", lin("#0a0a0b"), 0.36, 30, 0.2, 0.2)
    return M


# ================================================================ Cena 1 - Enigma
def build_enigma(c, Y, M):
    def P(x, y, z): return (x, y + Y, z)
    obj("Base", box("Base", (3.4, 3.0, 0.72), M["carvalho"], 0.04), c, P(0, 0, 0.36))
    for nm, sx, sy, x, y in (("BordaF", 3.4, 0.14, 0, -1.43), ("BordaT", 3.4, 0.14, 0, 1.43), ("BordaE", 0.13, 2.72, -1.635, 0), ("BordaD", 0.13, 2.72, 1.635, 0)):
        obj(nm, box(nm, (sx, sy, 0.13), M["carvalho"], 0.025), c, P(x, y, 0.775))
    obj("Chapa", box("Chapa", (3.14, 2.72, 0.05), M["preto"], 0.008), c, P(0, 0, 0.735))
    TOPO = 0.76
    for sx in (-1, 1):
        for y in (-1.25, -0.12, 0.62, 1.25):
            obj("Paraf", cyl("Paraf", 0.035, 0.02, M["cromo"], 16, 0.006), c, P(sx * 1.48, y, TOPO + 0.008))
            obj("Fenda", box("Fenda", (0.05, 0.008, 0.006), M["tinta"]), c, P(sx * 1.48, y, TOPO + 0.019)).rotation_euler[2] = random.uniform(0, 3)
    for sx in (-1, 1):                                    # cantoneiras
        for sy in (-1, 1):
            obj("Cant", box("Cant", (0.16, 0.16, 0.74), M["latao"], 0.02), c, P(sx * 1.645, sy * 1.445, 0.37))
    # ---- teclado
    linhas = [("QWERTZUIO", -0.46, 0.0), ("ASDFGHJK", -0.77, 0.16), ("PYXCVBNML", -1.08, 0.0)]
    teclas = {}
    haste = cyl("Haste", 0.032, 0.2, M["cromo"], 12); aro = cyl("Aro", 0.134, 0.045, M["cromo"], 40, 0.012); disco = cyl("Disco", 0.112, 0.048, M["baquelite"], 40, 0.01)
    for letras, y, off in linhas:
        for i, ch in enumerate(letras):
            x = (i - (len(letras) - 1) / 2) * 0.325
            k = empty("Tecla_" + ch, P(x, y, TOPO + 0.17), c)
            for nm, me, dz in (("H", haste, -0.11), ("A", aro, 0.0), ("D", disco, 0.006)):
                o = obj(nm + ch, me, c, (0, 0, dz)); o.parent = k
            t = texto(c, "L" + ch, ch, 0.13, (0, 0, 0.033), M["marfim"]); t.parent = k
            teclas[ch] = k
    # ---- painel de lampadas
    lamps = {}
    soquete = cyl("Soq", 0.128, 0.03, M["baquelite"], 40, 0.008); anel = toro("AnelL", 0.104, 0.014, M["cromo"])
    lente = revolve("Vidro", [(0.096, 0.0), (0.085, 0.018), (0.055, 0.032), (0.0, 0.038)], None, 40, closed=False)
    for letras, y, off in linhas:
        for i, ch in enumerate(letras):
            x = (i - (len(letras) - 1) / 2) * 0.305; yy = y + 0.92
            obj("S" + ch, soquete, c, P(x, yy, TOPO + 0.012)); obj("An" + ch, anel, c, P(x, yy, TOPO + 0.032))
            m = pbr("Lamp" + ch, lin("#3a2c16"), 0.12, 0.0, (1.0, 0.46, 0.0), 0.0)
            principled(m).inputs["Coat Weight"].default_value = 1.0
            me = lente.copy(); me.materials.clear(); me.materials.append(m)
            obj("V" + ch, me, c, P(x, yy, TOPO + 0.025))
            tm = pbr("TL" + ch, lin("#b8a880"), 0.5, 0.0)
            texto(c, "TLt" + ch, ch, 0.1, P(x, yy, TOPO + 0.066), tm)
            lamps[ch] = (m, tm, P(x, yy, TOPO + 0.13))
    # ---- rotores (volantes dentados) e janelas
    obj("Tampa", box("Tampa", (2.2, 0.62, 0.07), M["preto"], 0.02), c, P(-0.05, 0.98, TOPO + 0.03))
    rot = []
    for j, x in enumerate((-0.62, 0.0, 0.62)):
        e = empty("Rotor%d" % j, P(x, 0.98, TOPO - 0.02), c)
        o = obj("Dent%d" % j, dentada("Dent%d" % j, 0.31, 0.06, 0.11, 26, 0.035, M["aco"]), c, (0, 0, 0)); o.rotation_euler = (0, PI / 2, 0); o.parent = e
        o = obj("Cub%d" % j, cyl("Cub%d" % j, 0.17, 0.14, M["latao"], 40, 0.015), c, (0, 0, 0)); o.rotation_euler = (0, PI / 2, 0); o.parent = e
        rot.append(e)
        obj("Jan%d" % j, box("Jan%d" % j, (0.2, 0.22, 0.05), M["latao"], 0.012), c, P(x - 0.22, 0.86, TOPO + 0.085))
        obj("JanF%d" % j, box("JanF%d" % j, (0.14, 0.16, 0.01), M["marfim"]), c, P(x - 0.22, 0.86, TOPO + 0.113))
        texto(c, "JanL%d" % j, "AOK"[j], 0.11, P(x - 0.22, 0.86, TOPO + 0.121), M["tinta"])
    # ---- tampa de madeira aberta
    e = empty("Aberta", P(0, 1.5, 0.74), c)
    o = obj("Aba", box("Aba", (3.4, 0.14, 2.1), M["carvalho"], 0.03), c, (0, 0.07, 1.05)); o.parent = e
    o = obj("AbaIn", box("AbaIn", (3.05, 0.03, 1.8), M["preto"], 0.01), c, (0, -0.01, 1.05)); o.parent = e
    o = obj("Placa", box("Placa", (1.0, 0.03, 0.26), M["latao"], 0.012), c, (0, -0.035, 1.35)); o.parent = e
    o = texto(c, "Nome", "ENIGMA", 0.15, (0, -0.055, 1.35), M["tinta"], (PI / 2, 0, 0), "timesbd.ttf"); o.parent = e
    e.rotation_euler[0] = math.radians(-17)
    # ---- painel de conexoes frontal + cabos trancados
    for r, z in enumerate((0.52, 0.25)):
        for i in range(11):
            x = (i - 5) * 0.27
            o = obj("Soquete", cyl("Soquete", 0.06, 0.03, M["latao"], 24, 0.006), c, P(x, -1.512, z)); o.rotation_euler[0] = PI / 2
            o = obj("Furo", cyl("Furo", 0.027, 0.034, M["tinta"], 16), c, P(x, -1.514, z)); o.rotation_euler[0] = PI / 2
    pano = trancado("Pano", lin("#241a12"))
    for a, b, za, zb in ((-4, 1, 0.52, 0.25), (-2, 4, 0.52, 0.52), (0, -5, 0.25, 0.52), (3, 5, 0.25, 0.25)):
        xa, xb = a * 0.27, b * 0.27
        cabo(c, "Cabo", [P(xa, -1.53, za), P(xa, -1.75, za - 0.12), P((xa + xb) / 2, -1.95, 0.05), P(xb, -1.75, zb - 0.12), P(xb, -1.53, zb)], 0.032, pano)
        for x, z in ((xa, za), (xb, zb)):
            o = obj("Plug", cyl("Plug", 0.05, 0.14, M["baquelite"], 20, 0.012), c, P(x, -1.58, z)); o.rotation_euler[0] = PI / 2
    return teclas, lamps, rot


def pressionar(c, teclas, lamps, rot, tecla, letra, t, passo, dura):
    k = teclas[tecla]; z = k.location.z
    for tt_, dz in ((t - 0.14, 0), (t, -0.095), (t + dura, -0.095), (t + dura + 0.16, 0)):
        k.location.z = z + dz; k.keyframe_insert("location", frame=F(tt_))
    k.location.z = z
    r = rot[2]
    for tt_, a in ((t - 0.08, passo - 1), (t + 0.03, passo)):
        r.rotation_euler[0] = a * 2 * PI / 26; r.keyframe_insert("rotation_euler", frame=F(tt_))
    m, tm, pos = lamps[letra]; b = principled(m); bt = principled(tm)
    bt.inputs["Emission Color"].default_value = (1.0, 0.55, 0.0, 1)
    luz = ponto(c, "LuzLamp" + letra, pos, 0.0, (1.0, 0.50, 0.02), 0.05)
    for tt_, v in ((t, 0.0), (t + 0.16, 1.0), (t + dura, 1.0), (t + dura + 0.25, 0.0)):
        b.inputs["Emission Strength"].default_value = 1.15 * v; b.inputs["Emission Strength"].keyframe_insert("default_value", frame=F(tt_))
        bt.inputs["Emission Strength"].default_value = 1.5 * v; bt.inputs["Emission Strength"].keyframe_insert("default_value", frame=F(tt_))
        luz.data.energy = 4.0 * v; luz.data.keyframe_insert("energy", frame=F(tt_))


def build_c1(M):
    c = col(T.CENAS[0]); Y = T.Y1
    obj("Mesa1", box("Mesa1", (18, 14, 0.3), M["mesa"]), c, (0, Y, -0.15))
    teclas, lamps, rot = build_enigma(c, Y, M)
    pressionar(c, teclas, lamps, rot, "A", "F", T.PRESS1, 1, 1.0)
    pressionar(c, teclas, lamps, rot, "T", "G", T.PRESS2, 2, T.CUT[1] - T.PRESS2)
    area(c, "Abajur1", (-3.2, Y - 1.4, 4.0), (0, Y, 0.5), 330, QUENTE, 1.2)
    area(c, "Janela1", (4.5, Y + 3.0, 2.8), (0, Y, 0.8), 230, FRIA, 2.0)
    area(c, "Fill1", (2.5, Y - 5.0, 2.0), (0, Y, 0.6), 80, (0.9, 0.85, 0.8), 3.0, False)
    nevoa(c, (0, Y, 2.5), (16, 16, 7), 0.012)
    poeira(c, Y, (-1.2, Y, 1.9), 1.9, 260, T.CUT[0], T.CUT[1])


# ================================================================ Cena 2 - rotores
def build_c2(M):
    c = col(T.CENAS[1]); Y = T.Y2
    rots = []
    for j, x in enumerate((-0.92, 0.0, 0.92)):
        e = empty("R2_%d" % j, (x, Y, 0), c)
        def p(o):
            o.parent = e; return o
        def cz(nm, r, h, mat, dx, bevel=0.012, seg=96):
            o = obj(nm, cyl(nm, r, h, mat, seg, bevel), c, (dx, 0, 0)); o.rotation_euler = (0, PI / 2, 0); return p(o)
        cz("Nucleo", 0.88, 0.56, M["baquelite"], 0.0, 0.03)
        cz("AnelNum", 1.0, 0.30, M["latao"], -0.07, 0.016)
        cz("Friso", 1.015, 0.025, M["cromo"], 0.095, 0.006)
        d = obj("Coroa", dentada("Coroa%d" % j, 1.16, 0.8, 0.11, 52, 0.06, M["aco"]), c, (0.17, 0, 0)); d.rotation_euler = (0, PI / 2, 0); p(d)
        cz("Tampa", 0.62, 0.03, M["aco"], 0.292)
        cz("Cubo", 0.24, 0.10, M["latao"], 0.33)
        for i in range(26):
            a = 2 * PI * i / 26
            p(texto(c, "N%d_%d" % (j, i), "%02d" % (i + 1), 0.135, (-0.07, -1.004 * math.cos(a), 1.004 * math.sin(a)), M["tinta"], (PI / 2 - a, 0, 0), "timesbd.ttf", 0.004))
            for dx, raio, rp_, h in ((0.31, 0.52, 0.034, 0.05), (-0.30, 0.68, 0.038, 0.07)):     # contatos eletricos
                o = obj("Pino", cyl("Pino", rp_, h, M["latao"], 16, 0.008), c, (dx, -raio * math.cos(a), raio * math.sin(a))); o.rotation_euler = (0, PI / 2, 0); p(o)
            o = obj("Risco", box("Risco", (0.05, 0.006, 0.03), M["tinta"]), c, (0.06, -1.001 * math.cos(a), 1.001 * math.sin(a))); o.rotation_euler = (-a, 0, 0); p(o)
        rots.append(e)
    obj("Eixo", cyl("Eixo", 0.15, 4.2, M["cromo"], 48, 0.02), c, (0, Y, 0)).rotation_euler = (0, PI / 2, 0)
    for k, x in enumerate((-0.46, 0.46)):                      # molas entre os rotores
        for a0 in (0.5, 2.6, 4.7):
            pts = [(x - 0.12 + 0.24 * i / 96 + 0.0, Y + 0.55 * math.cos(a0) + 0.05 * math.cos(i * 0.9), 0.55 * math.sin(a0) + 0.05 * math.sin(i * 0.9)) for i in range(97)]
            poly("Mola", pts, 0.011, M["aco"], c)
    for sx in (-1, 1):
        obj("Suporte", box("Suporte", (0.22, 1.2, 2.0), M["ferro"], 0.08), c, (sx * 1.85, Y, -0.8))
        o = obj("Porca", cyl("Porca", 0.27, 0.16, M["latao"], 6, 0.02), c, (sx * 2.04, Y, 0)); o.rotation_euler = (0, PI / 2, 0)
    obj("Chassi", box("Chassi", (4.4, 2.4, 0.25), M["ferro"], 0.05), c, (0, Y, -1.85))
    for i in range(9):
        for sy in (-1.05, 1.05):
            obj("Rebite", sphere("Rebite", 0.045, M["aco"], 2), c, (-1.9 + i * 0.475, Y + sy, -1.72))
    obj("Piso2", box("Piso2", (20, 14, 0.2), M["mesa"]), c, (0, Y, -2.1))
    # odometro: direito rapido, meio e esquerdo escalonados
    def girar(e, periodo, t0, t1):
        passo = 2 * PI / 26; n = 0; t = t0
        e.rotation_euler[0] = random.randint(0, 25) * passo; a = e.rotation_euler[0]
        e.keyframe_insert("rotation_euler", frame=F(t0))
        while t < t1:
            per = periodo * (0.55 if t >= T.C2B else 1.0); tr = min(0.16, per * 0.8)
            e.rotation_euler[0] = a; e.keyframe_insert("rotation_euler", frame=F(t + per - tr))
            a += passo; e.rotation_euler[0] = a; e.keyframe_insert("rotation_euler", frame=F(t + per))
            t += per
        linear(e)
    girar(rots[2], 0.26, T.CUT[1], T.CUT[2]); girar(rots[1], 0.9, T.CUT[1] + 0.2, T.CUT[2]); girar(rots[0], 2.1, T.CUT[1] + 0.5, T.CUT[2])
    area(c, "Abajur2", (-3.5, Y - 2.5, 3.0), (0, Y, 0), 230, QUENTE, 1.4)
    area(c, "Janela2", (3.2, Y + 2.2, 2.0), (0, Y, 0), 140, FRIA, 1.6)
    area(c, "Faixa2", (0.5, Y - 3.0, 3.8), (0, Y, 0.3), 170, (1.0, 0.8, 0.6), 2.5)
    area(c, "Fill2", (3.0, Y - 4.0, -0.5), (0, Y, 0), 30, (0.8, 0.82, 0.9), 3.0, False)
    nevoa(c, (0, Y, 0.5), (14, 12, 7), 0.012)
    poeira(c, Y, (-0.8, Y - 0.5, 1.0), 1.6, 160, T.CUT[1], T.CUT[2])


# ================================================================ Cena 3 - prancheta
def build_c3(M):
    c = col(T.CENAS[2]); Y = T.Y3
    obj("Prancheta", box("Prancheta", (16, 14, 0.3), M["mesa"]), c, (0, Y, -0.17))
    folha(c, "Folha3", 2.0, 2.65, imagem("P3", "folha3.png"), (2.05, Y + 0.65, 0.006), math.radians(14), 0.03, seed=3)
    folha(c, "Folha2", 2.3, 2.95, imagem("P2", "folha2.png"), (-1.95, Y - 0.2, 0.012), math.radians(-11), 0.035, seed=2)
    folha(c, "Folha1", 2.65, 3.24, imagem("P1", "folha1.png", 0.76), (0.05, Y + 0.12, 0.045), math.radians(3), 0.022, 60, 70, seed=1)
    r = folha(c, "Regua", 3.4, 0.28, imagem("Reg", "regua.png", 0.28, 0.1, 40, 0.95), (0.35, Y - 1.2, 0.128), math.radians(9), 0.0, 4, 2)
    obj("ReguaC", box("ReguaC", (3.4, 0.28, 0.04), M["latao"], 0.006), c, (0.35, Y - 1.2, 0.105)).rotation_euler[2] = math.radians(9)
    # lapis sextavado
    lap = empty("Lapis", (1.28, Y - 0.2, 0.135), c); lap.rotation_euler[2] = math.radians(63)
    for nm, me, x in (("Corpo", cyl("Corpo", 0.062, 1.9, M["verde"], 6, 0.008), 0.0), ("Virola", cyl("Virola", 0.067, 0.14, M["latao"], 32, 0.006), -1.0),
                      ("Borracha", cyl("Borracha", 0.06, 0.12, pbr("Borr", lin("#8a4a44"), 0.8), 32, 0.02), -1.12)):
        o = obj(nm, me, c, (x, 0, 0)); o.rotation_euler = (0, PI / 2, 0); o.parent = lap
    for nm, r0, r1, h, x, m in (("PontaM", 0.062, 0.018, 0.24, 1.07, pbr("Cedro", lin("#b07a48"), 0.7)), ("Grafite", 0.018, 0.0015, 0.075, 1.2275, pbr("Graf", lin("#25272a"), 0.3, 0.7))):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=r0, radius2=r1, depth=h)
        me = bpy.data.meshes.new(nm); bm.to_mesh(me); bm.free(); me.materials.append(m)
        o = obj(nm, me, c, (x, 0, 0)); o.rotation_euler = (0, PI / 2, 0); o.parent = lap
    # compasso de latao
    topo = Vector((-1.15, Y + 1.35, 0.17))
    for ponta in (Vector((-0.55, Y + 0.55, 0.06)), Vector((-0.2, Y + 1.05, 0.06))):
        poly("Perna", [tuple(topo), tuple(topo.lerp(ponta, 0.8))], 0.03, M["latao"], c); poly("Agulha", [tuple(topo.lerp(ponta, 0.8)), tuple(ponta)], 0.01, M["aco"], c)
    obj("Pivo", sphere("Pivo", 0.07, M["latao"], 3), c, tuple(topo))
    # tinteiro
    obj("Tinteiro", revolve("Tinteiro", [(0.0, 0.0), (0.34, 0.0), (0.36, 0.06), (0.34, 0.3), (0.14, 0.38), (0.13, 0.46), (0.09, 0.46), (0.09, 0.36), (0.3, 0.27), (0.31, 0.07), (0.0, 0.05)], vidro("VidroT", (0.75, 0.85, 0.9), 0.04), 48, closed=False), c, (1.75, Y - 0.9, 0.02))
    obj("Nanquim", cyl("Nanquim", 0.28, 0.16, pbr("Nq", lin("#04050a"), 0.05), 48), c, (1.75, Y - 0.9, 0.16))
    # luminaria de bancada
    base = (2.6, Y + 1.9, 0.0)
    obj("LumBase", cyl("LumBase", 0.55, 0.1, M["latao"], 64, 0.03), c, (base[0], base[1], 0.06))
    cabo(c, "LumBraco", [(base[0], base[1], 0.1), (base[0] + 0.15, base[1] + 0.1, 1.3), (2.0, Y + 1.5, 2.35), (1.25, Y + 1.0, 2.45)], 0.055, M["latao"])
    cup = obj("Cupula", revolve("Cupula", [(0.68, -0.45), (0.5, -0.1), (0.22, 0.14), (0.0, 0.18), (0.0, 0.14), (0.2, 0.1), (0.47, -0.12), (0.65, -0.45)], M["verde"], 64, closed=False), c, (1.15, Y + 0.92, 2.42))
    cup.rotation_euler = (math.radians(-22), math.radians(28), 0)
    obj("Bulbo", sphere("Bulbo", 0.13, emis("Filamento", QUENTE, 14.0), 3), c, (1.09, Y + 0.87, 2.18))
    l = bpy.data.lights.new("SpotLum", "SPOT"); l.energy = 520; l.color = QUENTE; l.spot_size = math.radians(105); l.spot_blend = 0.85; l.shadow_soft_size = 0.18
    o = link(bpy.data.objects.new("SpotLum", l), c); o.location = (1.0, Y + 0.8, 2.05)
    o.rotation_euler = (Vector((-0.3, Y - 0.15, 0.0)) - o.location).to_track_quat("-Z", "Y").to_euler()
    area(c, "Rasante3", (-4.0, Y + 0.5, 1.0), (0, Y, 0), 60, QUENTE, 0.8)
    area(c, "Janela3", (-3.0, Y + 4.0, 2.8), (0, Y, 0), 120, FRIA, 2.0)
    nevoa(c, (0, Y, 2.0), (14, 12, 6), 0.012)
    poeira(c, Y, (0.4, Y + 0.2, 1.4), 1.4, 170, T.CUT[2], T.CUT[3])


# ================================================================ tambores da Bombe
def tambor_mesh(M, corpo_cor):
    """Tambor com face voltada para -Y: corpo de aco, anel pintado, letras em marfim, cubo de latao."""
    bm = bmesh.new(); mats_ = [M["aco"], M[corpo_cor], M["marfim"], M["latao"], M["tinta"]]
    def junta(me, idx, mat4):
        tmp = bmesh.new(); tmp.from_mesh(me); tmp.transform(mat4)
        for f in tmp.faces: f.material_index = idx
        m2 = bpy.data.meshes.new("tmp"); tmp.to_mesh(m2); tmp.free(); bm.from_mesh(m2); bpy.data.meshes.remove(m2)
    R = Matrix.Rotation(PI / 2, 4, "X")
    def T_(y): return Matrix.Translation((0, y, 0))
    junta(cyl("a", 0.262, 0.30, M["aco"], 64, 0.012), 0, T_(0.0) @ R)
    junta(toro("b", 0.205, 0.045, M["aco"], 64, 10), 1, T_(-0.147) @ R @ Matrix.Diagonal((1, 1, 0.3, 1)))
    junta(cyl("c", 0.158, 0.03, M["aco"], 64, 0.006), 4, T_(-0.158) @ R)
    junta(cyl("d", 0.085, 0.07, M["latao"], 40, 0.012), 3, T_(-0.19) @ R)
    junta(cyl("e", 0.032, 0.05, M["aco"], 6, 0.005), 0, T_(-0.235) @ R)
    for i in range(3):
        a = 2 * PI * i / 3 + 0.4
        junta(cyl("f", 0.017, 0.02, M["aco"], 12), 0, Matrix.Translation((0.12 * math.cos(a), -0.178, 0.12 * math.sin(a))) @ R)
    c = col("Collection_Global")
    for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        a = 2 * PI * i / 26
        t = texto(c, "tmpT", ch, 0.047, (0, 0, 0), M["marfim"], arq="arialbd.ttf", extrude=0.002)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        junta(me, 2, Matrix.Translation((0.205 * math.sin(a), -0.166, 0.205 * math.cos(a))) @ Matrix.Rotation(a, 4, "Y") @ R)
        bpy.data.objects.remove(t, do_unlink=True)
    me = bpy.data.meshes.new("Tambor_" + corpo_cor); bm.to_mesh(me); bm.free()
    for m in mats_: me.materials.append(m)
    me.shade_smooth()
    try: me.set_sharp_from_angle(angle=math.radians(35))
    except Exception: pass
    return me


def parede(c, M, Y, y0, cols, rows, z0, drums):
    """Painel da Bombe: matriz de tambores sobre chapa de ferro com rebites. Retorna [(obj, linha)]."""
    dx, dz = 0.62, 0.62; out = []
    W = cols * dx + 0.5; zs = [z0 + r * dz + (r // 3) * 0.3 for r in range(rows)]
    H = zs[-1] - zs[0] + 1.1; zc = (zs[0] + zs[-1]) / 2
    obj("Painel", box("Painel", (W, 0.25, H), M["ferro"], 0.04), c, (0, Y + y0 + 0.3, zc))
    for sx in (-1, 1):
        obj("Coluna", box("Coluna", (0.34, 0.5, H + 0.4), M["ferro"], 0.07), c, (sx * (W / 2 + 0.14), Y + y0 + 0.2, zc))
        for k in range(int(H / 0.45)):
            obj("RebC", sphere("RebC", 0.04, M["aco"], 2), c, (sx * (W / 2 + 0.14), Y + y0 - 0.06, zs[0] - 0.4 + k * 0.45))
    for r in range(3, rows, 3):
        z = (zs[r] + zs[r - 1]) / 2
        obj("Trave", box("Trave", (W, 0.14, 0.13), M["ferro"], 0.03), c, (0, Y + y0 + 0.14, z))
        for k in range(cols + 1):
            obj("RebT", sphere("RebT", 0.028, M["latao"], 2), c, ((k - cols / 2) * dx, Y + y0 + 0.06, z))
    for r, z in enumerate(zs):
        for i in range(cols):
            x = (i - (cols - 1) / 2) * dx
            o = obj("Tambor%d_%d" % (r, i), drums[r % 3], c, (x, Y + y0, z))
            o.rotation_euler[1] = random.uniform(0, 2 * PI)
            o.scale = (1, 1, 1) if random.random() > 0.2 else (0.985, 1.0, 0.985)
            out.append((o, r))
    return out, zs, W


def rele(c, M, x, y, z, s=1.0, nome="Rele"):
    obj(nome + "B", box(nome + "B", (0.34 * s, 0.26 * s, 0.07 * s), M["baquelite"], 0.012 * s), c, (x, y, z))
    obj(nome + "N", cyl(nome + "N", 0.045 * s, 0.34 * s, M["aco"], 20), c, (x - 0.06 * s, y, z + 0.2 * s))
    anel_ = toro(nome + "E", 0.07 * s, 0.011 * s, M["cobre"], 28, 8)
    for k in range(12):
        obj(nome + "E", anel_, c, (x - 0.06 * s, y, z + (0.08 + k * 0.02) * s))
    for dz in (0.065, 0.32):
        obj(nome + "F", cyl(nome + "F", 0.092 * s, 0.022 * s, M["baquelite"], 28, 0.005), c, (x - 0.06 * s, y, z + dz * s))
    obj(nome + "J", box(nome + "J", (0.05 * s, 0.1 * s, 0.4 * s), M["latao"], 0.008 * s), c, (x + 0.09 * s, y, z + 0.22 * s))
    for k, dz in enumerate((0.4, 0.45)):
        obj(nome + "L", box(nome + "L", (0.2 * s, 0.05 * s, 0.012 * s), M["latao"], 0.003 * s), c, (x + 0.0 * s, y, z + dz * s))
    for k in range(3):
        obj(nome + "T", cyl(nome + "T", 0.016 * s, 0.05 * s, M["ouro"], 12), c, (x + (-0.1 + 0.1 * k) * s, y - 0.1 * s, z + 0.06 * s))


def faiscas(c, pos, t0, t1, n, seed):
    """Pequenas descargas nos contatos: filamentos curtos que duram 2 quadros, com clarao pontual."""
    rr = random.Random(seed); m = emis("Faisca%d" % seed, (0.75, 0.82, 1.0), 40.0)
    luz = ponto(c, "LuzFaisca%d" % seed, (pos[0], pos[1] - 0.1, pos[2]), 0.0, (0.7, 0.8, 1.0), 0.03)
    luz.data.energy = 0; luz.data.keyframe_insert("energy", frame=F(t0))
    t = t0 + rr.uniform(0.1, 0.8)
    for k in range(n):
        if t > t1 - 0.1: break
        for r in range(rr.randint(3, 5)):
            p = Vector(pos); pts = [tuple(p)]
            d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 0.2), rr.uniform(-0.6, 1))).normalized()
            for s in range(4):
                p = p + d * 0.045 + Vector((rr.uniform(-.025, .025), rr.uniform(-.025, .025), rr.uniform(-.025, .025))); pts.append(tuple(p))
            o = poly("Arco%d_%d_%d" % (seed, k, r), pts, 0.004, m, c); vis(o, t, t + 0.07)
        for tt_, e in ((t - 1 / 30, 0), (t, 7), (t + 2 / 30, 0)):
            luz.data.energy = e; luz.data.keyframe_insert("energy", frame=F(tt_))
        t += rr.uniform(0.35, 0.9)


def girar_const(o, t0, t1, rev_s):
    a = o.rotation_euler[1]
    o.rotation_euler[1] = a; o.keyframe_insert("rotation_euler", frame=F(t0))
    o.rotation_euler[1] = a + 2 * PI * rev_s * (t1 - t0); o.keyframe_insert("rotation_euler", frame=F(t1)); linear(o)


def build_c4(M, drums):
    c = col(T.CENAS[3]); Y = T.Y4
    out, zs, W = parede(c, M, Y, 0.0, 7, 9, 0.8, drums)
    for o, r in out: girar_const(o, T.CUT[3], T.CUT[4], (1.9, 0.75, 0.3)[r % 3])
    obj("Piso4", box("Piso4", (24, 16, 0.2), pintura("Chao", lin("#0c0d0e"), 0.35, 20, 0.3, 0.2)), c, (0, Y, -0.25))
    obj("Rodape", box("Rodape", (W + 1.0, 0.9, 0.55), M["ferro"], 0.08), c, (0, Y + 0.2, 0.1))
    obj("Topo", box("Topo", (W + 0.8, 0.8, 0.45), M["ferro"], 0.08), c, (0, Y + 0.2, zs[-1] + 0.72))
    obj("PlacaB", box("PlacaB", (1.2, 0.04, 0.24), M["latao"], 0.012), c, (0, Y - 0.22, zs[-1] + 0.72))
    texto(c, "NomeB", "BOMBE", 0.15, (0, Y - 0.245, zs[-1] + 0.72), M["tinta"], (PI / 2, 0, 0), "timesbd.ttf")
    # cabos trancados laterais e reles
    panos = [trancado("Pano%d" % i, lin(h)) for i, h in enumerate(("#2a1d12", "#4a1410", "#121a24", "#32301f"))]
    for k in range(16):
        sx = 1 if k % 2 else -1; x = sx * (W / 2 + 0.05 + random.uniform(0, 0.45))
        za = random.uniform(2.5, 6.8); zb = random.uniform(0.2, za - 1.2)
        cabo(c, "Fio%d" % k, [(x, Y - 0.05, za), (x + sx * 0.35, Y - random.uniform(0.35, 0.8), (za + zb) / 2 - 0.4), (x + sx * 0.1, Y - 0.1, zb)], 0.032, panos[k % 4])
    for k in range(7):
        z = 0.9 + k * 0.85
        obj("Prat", box("Prat", (0.9, 0.5, 0.05), M["ferro"], 0.01), c, (W / 2 + 0.85, Y + 0.45, z - 0.05))
        for i in range(2): rele(c, M, W / 2 + 0.65 + i * 0.4, Y + 0.35, z, 0.9)
    for k, z in enumerate((1.75, 3.45, 4.3, 5.15)):
        faiscas(c, (W / 2 + 0.65 + (k % 2) * 0.4, Y + 0.3, z + 0.4), T.CUT[3], T.CUT[4], 14, 40 + k)
    area(c, "Abajur4", (-5.0, Y - 4.0, 6.5), (0, Y, 3), 620, QUENTE, 1.6)
    area(c, "Janela4", (5.5, Y - 1.5, 7.5), (0, Y, 3), 380, FRIA, 2.0)
    area(c, "Baixo4", (1.5, Y - 3.5, 0.3), (0, Y, 2), 80, QUENTE, 0.8)
    area(c, "Fill4", (0.0, Y - 9.0, 3.0), (0, Y, 3), 70, (0.85, 0.85, 0.9), 4.0, False)
    nevoa(c, (0, Y - 1.0, 4.0), (18, 18, 10), 0.012)
    poeira(c, Y, (-2.0, Y - 2.0, 4.0), 2.2, 220, T.CUT[3], T.CUT[4])


# ================================================================ Cena 5 - a pista
def lupa(c, M, loc, R=0.78):
    e = empty("Lupa", loc, c)
    def p(o): o.parent = e; return o
    Rc = 1.9; rl = R - 0.05; sag = Rc - math.sqrt(Rc * Rc - rl * rl); n = 18
    prof = [(rl * i / n, math.sqrt(Rc * Rc - (rl * i / n) ** 2) - Rc + sag + 0.006) for i in range(n + 1)]
    prof += [(r, -z) for r, z in reversed(prof)]
    lm = revolve("Lente", prof, vidro("VidroLupa", (1, 1, 1), 0.0, 1.5), 96, closed=False)
    bm = bmesh.new(); bm.from_mesh(lm); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(lm); bm.free(); p(obj("Lente", lm, c))
    p(obj("AroL", toro("AroL", R, 0.062, M["latao"], 96, 16), c))
    p(obj("AroL2", toro("AroL2", R + 0.055, 0.018, M["latao"], 96, 8), c))
    ang = math.radians(-38); d = Vector((math.cos(ang), math.sin(ang), 0))
    o = p(obj("Gola", cyl("Gola", 0.085, 0.24, M["latao"], 32, 0.015), c, tuple(d * (R + 0.15)))); o.rotation_euler = (0, PI / 2, ang)
    o = p(obj("Cabo_lupa", cyl("Cabo_lupa", 0.095, 1.0, madeira("MadLupa", lin("#1a0c05"), lin("#4a2812"), 0.25, 2, 0.6), 32, 0.05), c, tuple(d * (R + 0.75)))); o.rotation_euler = (0, PI / 2, ang)
    return e


def build_c5(M, drums):
    c = col(T.CENAS[4]); Y = T.Y5
    obj("Mesa5", box("Mesa5", (14, 4.6, 0.3), M["mesa"]), c, (0, Y - 0.3, -0.15))
    folha(c, "Fita", 6.0, 0.72, imagem("Fi", "fita.png", 0.72), (0.0, Y, 0.012), math.radians(2), 0.035, 150, 16, seed=9)
    folha(c, "Fita2", 4.0, 0.48, imagem("Fi2", "fita.png", 0.72), (1.3, Y + 0.95, 0.006), math.radians(-14), 0.07, 100, 12, seed=4)
    lp = lupa(c, M, (-0.50, Y - 0.52, 0.40), 0.70); lp.rotation_euler = (math.radians(22), 0, 0)
    for t, x in ((T.CUT[4], -0.92), (T.CUT[4] + 2.2, -0.55), (T.C5B, -0.40), (T.CUT[5], -0.32)):
        lp.location.x = x; lp.keyframe_insert("location", frame=F(t))
    out, zs, W = parede(c, M, Y, 3.2, 7, 4, 0.1, drums)
    for o, r in out:
        v = (2.2, 1.1, 0.55)[r % 3]; a0 = o.rotation_euler[1]
        o.keyframe_insert("rotation_euler", frame=F(T.CUT[4]))
        t = T.CUT[4]; freio = T.PARA - 0.35; a = a0 + 2 * PI * v * (freio - T.CUT[4])
        o.rotation_euler[1] = a; o.keyframe_insert("rotation_euler", frame=F(freio))
        fim = round((a + 2 * PI * v * 0.16) / (2 * PI / 26)) * (2 * PI / 26)
        o.rotation_euler[1] = fim + 0.05; o.keyframe_insert("rotation_euler", frame=F(T.PARA))
        o.rotation_euler[1] = fim; o.keyframe_insert("rotation_euler", frame=F(T.PARA + 0.1)); linear(o)
    # lampada indicadora ambar
    zl = zs[-1] + 0.72; yl = Y + 3.0
    obj("Caixa", box("Caixa", (1.1, 0.35, 0.5), M["ferro"], 0.05), c, (0.2, yl + 0.18, zl))
    o = obj("Bisel", cyl("Bisel", 0.19, 0.09, M["latao"], 48, 0.025), c, (0.2, yl - 0.02, zl)); o.rotation_euler[0] = PI / 2
    am = pbr("Ambar", lin("#5a2f08"), 0.1, 0.0, (1.0, 0.44, 0.0), 0.0); b = principled(am)
    obj("Joia", sphere("Joia", 0.135, am, 4), c, (0.2, yl - 0.07, zl))
    luz = ponto(c, "LuzParada", (0.2, yl - 0.35, zl), 0.0, (1.0, 0.48, 0.0), 0.08)
    for t, v in ((T.PARA, 0.0), (T.PARA + 0.1, 1.0)):
        b.inputs["Emission Strength"].default_value = 0.8 * v; b.inputs["Emission Strength"].keyframe_insert("default_value", frame=F(t))
        luz.data.energy = 12.0 * v; luz.data.keyframe_insert("energy", frame=F(t))
    area(c, "Abajur5", (-3.0, Y - 0.6, 3.0), (0, Y, 0), 150, QUENTE, 1.1)
    area(c, "Rasante5", (3.2, Y - 1.0, 0.9), (0, Y, 0), 30, QUENTE, 0.6)
    area(c, "Janela5", (4.0, Y + 1.0, 3.5), (0, Y + 2.5, 1.0), 200, FRIA, 1.8)
    area(c, "Painel5", (-3.5, Y + 0.5, 3.5), (0, Y + 3.2, 1.2), 240, QUENTE, 1.2)
    for o in c.objects:
        if o.type == "LIGHT" and o.data.type == "AREA": o.visible_glossy = False
    area(c, "Suave5", (-1.5, Y + 2.0, 4.0), (0, Y, 0), 25, (1.0, 0.82, 0.62), 3.5)
    nevoa(c, (0, Y + 0.5, 2.0), (14, 12, 6), 0.012)
    poeira(c, Y, (-0.8, Y + 0.6, 1.6), 1.5, 150, T.CUT[4], T.CUT[5])


# ================================================================ Cena 6 - do rele ao chip
def build_c6(M):
    c = col(T.CENAS[5]); Y = T.Y6
    obj("Mesa6", box("Mesa6", (16, 14, 0.3), M["mesa"]), c, (0, Y, -0.3))
    obj("Chassi6", box("Chassi6", (4.2, 1.9, 0.2), M["ferro"], 0.04), c, (0, Y - 2.8, -0.05))
    for j, (y, s) in enumerate(((-3.35, 1.25), (-2.75, 1.35), (-2.1, 1.2))):
        for i in range(6):
            x = -1.65 + i * 0.66 + (0.18 if j % 2 else 0)
            rele(c, M, x, Y + y, 0.1, s)
    panos = [trancado("P6a", lin("#4a1410")), trancado("P6b", lin("#2a1d12")), trancado("P6c", lin("#121a24"))]
    for k in range(14):
        x0 = -1.8 + k * 0.28; x1 = x0 + random.uniform(-0.7, 0.7)
        cabo(c, "F6_%d" % k, [(x0, Y - 3.45, 0.2), ((x0 + x1) / 2, Y - 2.7, random.uniform(0.35, 0.6)), (x1, Y - 1.95, 0.2)], 0.024, panos[k % 3])
    # placa de circuito com trilhas de ouro
    pcb = pbr("PCB", lin("#06110d"), 0.28, 0.1)
    obj("Placa6", box("Placa6", (5.2, 3.9, 0.08), pcb, 0.01), c, (0, Y + 0.8, -0.04))
    rr = random.Random(61)
    for lado in range(4):
        R = Matrix.Rotation(lado * PI / 2, 4, "Z")
        for i in range(19):
            o0 = -0.99 + i * 0.11; d1 = rr.uniform(0.14, 0.35); d2 = rr.uniform(0.5, 1.0)
            esp = (i - 9) * 0.045
            pts = [(1.34, o0, 0.006), (1.34 + d1, o0, 0.006), (1.34 + d1 + abs(esp), o0 + esp, 0.006), (1.34 + d1 + abs(esp) + d2, o0 + esp, 0.006)]
            pts = [tuple(R @ Vector(p) + Vector((0, Y + 0.8, 0))) for p in pts]
            poly("Trilha", pts, 0.012, M["ouro"] if i % 4 else M["cobre"], c)
            obj("Via", toro("Via", 0.024, 0.009, M["ouro"], 16, 6), c, pts[-1])
    cer = pbr("Ceramica", lin("#17181b"), 0.38, 0.2)
    obj("Capsula", box("Capsula", (2.4, 2.4, 0.18), cer, 0.03), c, (0, Y + 0.8, 0.12))
    for lado in range(4):
        R = Matrix.Rotation(lado * PI / 2, 4, "Z")
        for i in range(19):
            p = R @ Vector((1.27, -0.99 + i * 0.11, 0.07))
            o = obj("Pino6", box("Pino6", (0.16, 0.055, 0.025), M["ouro"], 0.006), c, tuple(p + Vector((0, Y + 0.8, 0)))); o.rotation_euler[2] = lado * PI / 2
    obj("MolduraDie", box("MolduraDie", (1.84, 1.84, 0.03), M["ouro"], 0.008), c, (0, Y + 0.8, 0.222))
    obj("Cavidade", box("Cavidade", (1.74, 1.74, 0.032), cer, 0.004), c, (0, Y + 0.8, 0.224))
    obj("Silicio", box("Silicio", (1.34, 1.34, 0.05), pbr("Si", lin("#2a3140"), 0.06, 1.0), 0.004), c, (0, Y + 0.8, 0.262))
    folha(c, "Die", 1.31, 1.31, imagem("DieM", "die_cor.png", 0.14, 0.0, 1, 0.0, "die_metal.png"), (0, Y + 0.8, 0.2885), 0.0, 0.0, 2, 2)
    for lado in range(4):
        R = Matrix.Rotation(lado * PI / 2, 4, "Z")
        for i in range(24):
            o0 = -0.6 + i * 0.052
            pts = [tuple(R @ Vector(p) + Vector((0, Y + 0.8, 0))) for p in ((0.63, o0, 0.29), (0.73, o0 * 1.06, 0.375), (0.83, o0 * 1.14, 0.345), (0.89, o0 * 1.2, 0.243))]
            cabo(c, "Bond", pts, 0.0036, M["ouro"])
    for k in range(26):                                   # capacitores e resistores ao redor
        a = rr.uniform(0, 2 * PI); d = rr.uniform(1.85, 2.35)
        obj("SMD", box("SMD", (0.16, 0.08, 0.07), cer if k % 2 else M["latao"], 0.008), c, (d * math.cos(a), Y + 0.8 + d * math.sin(a) * 0.75, 0.035))
    area(c, "Abajur6", (-3.6, Y - 2.2, 3.4), (0, Y - 0.6, 0.2), 230, QUENTE, 1.3)
    area(c, "Janela6", (3.6, Y + 3.0, 2.4), (0, Y + 0.6, 0.2), 200, FRIA, 1.8)
    area(c, "Espelho6", (-0.8, Y + 3.6, 2.6), (0, Y + 0.8, 0.3), 160, (1.0, 0.72, 0.42), 1.6)
    area(c, "Fill6", (2.0, Y - 4.0, 3.0), (0, Y, 0), 40, (0.85, 0.85, 0.9), 3.0, False)
    nevoa(c, (0, Y - 1.0, 2.0), (14, 14, 6), 0.012)
    poeira(c, Y, (-0.8, Y - 1.2, 1.5), 1.3, 120, T.CUT[5], T.DURATION)


def save():
    apply_visibility()
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "scene.blend"))
    print("scene.blend salvo; frames", bpy.context.scene.frame_end, "objetos", len(bpy.data.objects))


if __name__ == "__main__":
    build_base(); M = mats()
    drums = [tambor_mesh(M, "verm"), tambor_mesh(M, "negro"), tambor_mesh(M, "ocre")]
    print("c1", flush=True); build_c1(M)
    print("c2", flush=True); build_c2(M)
    print("c3", flush=True); build_c3(M)
    print("c4", flush=True); build_c4(M, drums)
    print("c5", flush=True); build_c5(M, drums)
    print("c6", flush=True); build_c6(M)
    empty("Cartela_composta_no_encode_py", (0, 0, 0), col(T.CENA7))
    build_camera(); save()
    print("SCENE_OK")
