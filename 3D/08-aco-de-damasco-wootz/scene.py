"""scene.py - O Misterio do Aco de Damasco Original (Wootz) - Blender 5.1 Fotorrealista.
6 Cenas 3D em Collections separadas + Collection_Global + Cena_07_Encerramento.
Uso: blender -b --threads 12 -P gpu.py -P scene.py
"""
import importlib
import math
import os
import random
import sys
import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import timeline as T

importlib.reload(T)
random.seed(42)
F = T.f


def lin(h):
    """#RRGGBB (sRGB) -> linear RGB."""
    c = [int(h[i : i + 2], 16) / 255.0 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


BG = lin("#05070B")
CIANO = lin("#00F0FF")
CIANO_GELO = lin("#B8F8FF")
BRASA = lin("#FF5500")
OURO = lin("#FFD000")
ACO_ESCURO = lin("#181E26")
ACO_CLARO = lin("#B8C4D0")
BRONZE = lin("#9C6B30")
CERAMICA = lin("#1B1918")


# ---------------- utilidades ----------------
def col(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def link(o, c):
    c.objects.link(o)
    return o


def obj(name, data, c, loc=(0, 0, 0), rot=(0, 0, 0)):
    o = link(bpy.data.objects.new(name, data), c)
    o.location = loc
    o.rotation_euler = rot
    return o


def empty(name, loc, c):
    return obj(name, None, c, loc)


def child(o, parent):
    bpy.context.view_layer.update()
    o.parent = parent
    return o


def iter_fcurves(id_data):
    ad = getattr(id_data, "animation_data", None)
    if not ad or not ad.action:
        return []
    act = ad.action
    out = []
    if hasattr(act, "fcurves"):
        try:
            out.extend(act.fcurves)
        except Exception:
            pass
    if hasattr(act, "layers"):
        for layer in act.layers:
            for strip in getattr(layer, "strips", []):
                for cb in getattr(strip, "channelbags", []):
                    out.extend(cb.fcurves)
    return out


def kf(o, path, t, val):
    setattr(o, path, val)
    o.keyframe_insert(data_path=path, frame=F(t))


def vis(o, t0, t1):
    """Visivel exclusivamente em [t0, t1)."""
    f0 = F(t0)
    f1 = F(t1)
    if f0 > 1:
        o.hide_viewport = o.hide_render = True
        o.keyframe_insert("hide_viewport", frame=1)
        o.keyframe_insert("hide_render", frame=1)
        o.hide_viewport = o.hide_render = False
        o.keyframe_insert("hide_viewport", frame=f0)
        o.keyframe_insert("hide_render", frame=f0)
    else:
        o.hide_viewport = o.hide_render = False
        o.keyframe_insert("hide_viewport", frame=1)
        o.keyframe_insert("hide_render", frame=1)
    if f1 < T.TOTAL_FRAMES:
        o.hide_viewport = o.hide_render = True
        o.keyframe_insert("hide_viewport", frame=f1 + 1)
        o.keyframe_insert("hide_render", frame=f1 + 1)
    for fc in iter_fcurves(o):
        if fc.data_path in ("hide_viewport", "hide_render"):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    return o


def finish_mesh(bm, name, mat=None, smooth=True, bevel=0.0):
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", profile=0.5
        )
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
        try:
            me.set_sharp_from_angle(angle=math.radians(38))
        except Exception:
            pass
    if mat:
        me.materials.append(mat)
    return me


def box_mesh(name, size, mat, bevel=0.0, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return finish_mesh(bm, name, mat, smooth=smooth, bevel=bevel)


def cyl_mesh(name, r1, r2, h, mat, seg=32, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h
    )
    return finish_mesh(bm, name, mat, smooth=True, bevel=bevel)


def sphere_mesh(name, r, mat, sub=3):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    return finish_mesh(bm, name, mat, smooth=True)


def revolve_mesh(name, profile, mat, seg=64, closed=True):
    """profile: [(r, z)]."""
    n = len(profile)
    verts = []
    faces = []
    for i in range(seg):
        a = 2.0 * math.pi * i / seg
        verts += [(r * math.cos(a), r * math.sin(a), z) for r, z in profile]
    for i in range(seg):
        j = (i + 1) % seg
        for k in range(n if closed else n - 1):
            m = (k + 1) % n
            faces.append((i * n + k, j * n + k, j * n + m, i * n + m))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.shade_smooth()
    try:
        me.set_sharp_from_angle(angle=math.radians(38))
    except Exception:
        pass
    if mat:
        me.materials.append(mat)
    return me


# ---------------- materiais PBR ----------------
MAT = {}


def pbr(name, color, rough=0.35, metal=0.0, emis=None, es=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Base Color"].default_value = (*color, 1.0)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = coat
    if emis:
        bs.inputs["Emission Color"].default_value = (*emis, 1.0)
        bs.inputs["Emission Strength"].default_value = es
    return m


def wootz_material(name="Wootz_Steel"):
    """Shader PBR de Aco de Damasco Wootz: Metallic 0.95 + Wave Texture organica distorcida por Noise."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links.new
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Metallic"].default_value = 0.95
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = 0.14
        bs.inputs["Coat Roughness"].default_value = 0.12

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.8, 1.8, 1.8)

    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "DIAGONAL"
    wv.wave_profile = "SIN"
    wv.inputs["Scale"].default_value = 9.5
    wv.inputs["Distortion"].default_value = 14.5
    wv.inputs["Detail"].default_value = 6.0
    wv.inputs["Detail Scale"].default_value = 2.4
    wv.inputs["Detail Roughness"].default_value = 0.55

    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 22.0
    ns.inputs["Detail"].default_value = 6.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position = 0.22
    e[0].color = (*lin("#1B222C"), 1.0)
    e[1].position = 0.80
    e[1].color = (*lin("#7C8EA3"), 1.0)

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.2
    mr.inputs["From Max"].default_value = 0.85
    mr.inputs["To Min"].default_value = 0.16
    mr.inputs["To Max"].default_value = 0.34

    bu = nt.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value = 0.09
    bu.inputs["Distance"].default_value = 0.006

    L(tc.outputs["Object"], mp.inputs["Vector"])
    L(mp.outputs["Vector"], wv.inputs["Vector"])
    L(mp.outputs["Vector"], ns.inputs["Vector"])
    L(wv.outputs["Fac"], ramp.inputs["Fac"])
    L(wv.outputs["Fac"], mr.inputs["Value"])
    L(wv.outputs["Fac"], bu.inputs["Height"])
    L(ramp.outputs["Color"], bs.inputs["Base Color"])
    L(mr.outputs[0], bs.inputs["Roughness"])
    L(bu.outputs[0], bs.inputs["Normal"])
    return m


def crucible_material(name="Refractory_Crucible"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links.new
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Metallic"].default_value = 0.05

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 9.0
    ns.inputs["Detail"].default_value = 8.0
    vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 7.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position = 0.25
    e[0].color = (*lin("#121010"), 1.0)
    e[1].position = 0.80
    e[1].color = (*lin("#2E2723"), 1.0)

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.72
    mr.inputs["To Max"].default_value = 0.94

    bu = nt.nodes.new("ShaderNodeBump")
    bu.inputs["Strength"].default_value = 0.45
    bu.inputs["Distance"].default_value = 0.03

    L(tc.outputs["Object"], ns.inputs["Vector"])
    L(tc.outputs["Object"], vo.inputs["Vector"])
    L(ns.outputs["Fac"], ramp.inputs["Fac"])
    L(ns.outputs["Fac"], mr.inputs["Value"])
    L(vo.outputs["Distance"], bu.inputs["Height"])
    L(ramp.outputs["Color"], bs.inputs["Base Color"])
    L(mr.outputs[0], bs.inputs["Roughness"])
    L(bu.outputs[0], bs.inputs["Normal"])
    return m


def molten_material(name, base_strength=16.0):
    """Metal liquido incandescente com Noise 4D e crosta escura. No 'S' controla a emissao."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (*lin("#1C1412"), 1.0)
    bs.inputs["Metallic"].default_value = 0.65
    bs.inputs["Roughness"].default_value = 0.38

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.noise_dimensions = "4D"
    ns.inputs["Scale"].default_value = 4.2
    ns.inputs["Detail"].default_value = 6.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position = 0.30
    e[0].color = (*lin("#2A0800"), 1.0)
    e[1].position = 0.72
    e[1].color = (*OURO, 1.0)

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.32
    mr.inputs["From Max"].default_value = 0.70
    mr.inputs["To Min"].default_value = 0.08
    mr.inputs["To Max"].default_value = 1.0

    sv = nt.nodes.new("ShaderNodeValue")
    sv.name = "S"
    sv.outputs[0].default_value = base_strength
    mu = nt.nodes.new("ShaderNodeMath")
    mu.operation = "MULTIPLY"

    L(tc.outputs["Object"], ns.inputs["Vector"])
    L(ns.outputs["Fac"], ramp.inputs["Fac"])
    L(ns.outputs["Fac"], mr.inputs["Value"])
    L(ramp.outputs["Color"], bs.inputs["Emission Color"])
    L(mr.outputs[0], mu.inputs[0])
    L(sv.outputs[0], mu.inputs[1])
    L(mu.outputs[0], bs.inputs["Emission Strength"])
    L(bs.outputs[0], out.inputs["Surface"])
    return m, ns


def xray_shell_material(name, edge_color=CIANO, edge_strength=2.2):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*edge_color, 1.0)
    em.inputs["Strength"].default_value = edge_strength

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.4
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.04
    mr.inputs["To Max"].default_value = 0.75

    L(lw.outputs["Facing"], pw.inputs[0])
    L(pw.outputs[0], mr.inputs["Value"])
    L(mr.outputs[0], mix.inputs["Fac"])
    L(tr.outputs[0], mix.inputs[1])
    L(em.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    return m


def glow_anim_material(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    sv = nt.nodes.new("ShaderNodeValue")
    sv.name = "S"
    sv.outputs[0].default_value = strength
    L(sv.outputs[0], em.inputs["Strength"])
    L(em.outputs[0], out.inputs["Surface"])
    return m


def key_s(mat, pairs):
    v = mat.node_tree.nodes["S"].outputs[0]
    for t, s in pairs:
        v.default_value = s
        v.keyframe_insert("default_value", frame=F(t))


def materials():
    MAT["wootz"] = wootz_material("Wootz_Steel")
    MAT["edge"] = pbr("Wootz_Edge", lin("#D8E2EC"), rough=0.07, metal=0.98)
    MAT["bronze"] = pbr("Bronze_Guard", BRONZE, rough=0.28, metal=0.92)
    MAT["grip"] = pbr("Leather_Grip", lin("#120E0C"), rough=0.65, metal=0.05)
    MAT["anvil"] = pbr("Anvil_Steel", lin("#10141A"), rough=0.45, metal=0.88)
    MAT["stress"] = glow_anim_material("Stress_Cyan", CIANO, 0.0)
    MAT["nano"] = glow_anim_material("Nano_Cyan", CIANO, 4.2)
    MAT["nano_ice"] = pbr("Nano_Ice", CIANO_GELO, rough=0.18, metal=0.2, emis=CIANO_GELO, es=2.6)
    MAT["crucible"] = crucible_material("Crucible")
    MAT["ore"] = pbr("Wootz_Ore", lin("#242220"), rough=0.78, metal=0.55)
    MAT["gold_p"] = pbr("Trace_Gold", OURO, rough=0.2, metal=0.3, emis=OURO, es=8.0)
    MAT["cyan_p"] = pbr("Trace_Cyan", CIANO, rough=0.2, metal=0.3, emis=CIANO, es=5.5)
    MAT["ember"] = glow_anim_material("Ember_Glow", BRASA, 4.2)
    MAT["dust"] = pbr("Dust_Mote", lin("#607A94"), rough=0.9, metal=0.0, emis=lin("#407090"), es=0.6)
    MAT["xray_mod"] = xray_shell_material("XRay_Modern", lin("#D4DCE6"), 1.3)
    MAT["xray_wootz"] = xray_shell_material("XRay_Wootz", CIANO, 1.5)
    MAT["xray_c3"] = xray_shell_material("XRay_C3", lin("#0E2838"), 0.45)
    MAT["mod_a"] = pbr("Mod_Layer_A", lin("#8A96A3"), rough=0.28, metal=0.75, emis=lin("#CBD4DE"), es=0.8)
    MAT["mod_b"] = pbr("Mod_Layer_B", lin("#252B33"), rough=0.38, metal=0.80)


# ---------------- luzes e volumetria ----------------
def area(c, name, loc, energy, size, color, tgt, glossy=True):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    ld.shape = "DISK"
    o = link(bpy.data.objects.new(name, ld), c)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_glossy = glossy
    return o


def point(c, name, loc, energy, color, radius=0.2, shadow=True):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    ld.use_shadow = shadow
    o = link(bpy.data.objects.new(name, ld), c)
    o.location = loc
    return o


def key_energy(o, pairs):
    for t, e in pairs:
        o.data.energy = e
        o.data.keyframe_insert("energy", frame=F(t))


def three_point(c, X, key=420, fill=85, rim_c=520, rim_w=260, z=0.0):
    p = f"L{int(X)}"
    area(c, p + "Key", (X - 4.2, -4.8, 3.8 + z), key, 2.8, (0.94, 0.96, 1.0), (X, 0, z))
    area(c, p + "Fill", (X + 5.2, -4.2, 0.2 + z), fill, 5.5, (0.55, 0.72, 1.0), (X, 0, z), glossy=False).data.use_shadow = False
    area(c, p + "RimCool", (X + 3.2, 3.8, 2.2 + z), rim_c, 1.8, (0.25, 0.80, 1.0), (X, 0, z))
    area(c, p + "RimWarm", (X - 3.8, 3.2, -0.4 + z), rim_w, 1.6, (1.0, 0.50, 0.22), (X, 0, z))


def volume_box(c, name, center, size, density, color=(0.5, 0.65, 0.85), emis=0.0, glow=(0.0, 0.0, 0.0)):
    m = bpy.data.materials.new(name + "_Vol")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.name = "V"
    v.inputs["Density"].default_value = density
    v.inputs["Color"].default_value = (*color, 1.0)
    v.inputs["Anisotropy"].default_value = 0.35
    if emis > 0.0:
        v.inputs["Emission Color"].default_value = (*glow, 1.0)
        v.inputs["Emission Strength"].default_value = emis
    nt.links.new(v.outputs[0], out.inputs["Volume"])
    o = obj(name, box_mesh(name, size, m, smooth=False), c, center)
    return o, v


def floating_motes(c, X, n, mat, t0, t1, spread=(2.2, 2.0, 2.4), z_center=0.0, rise=0.25):
    me = sphere_mesh(f"Mote_{int(X)}", 1.0, mat, sub=1)
    for i in range(n):
        p = Vector(
            (
                X + random.uniform(-spread[0], spread[0]),
                random.uniform(-spread[1], spread[1]),
                z_center + random.uniform(-spread[2], spread[2]),
            )
        )
        o = obj(f"Mote_{int(X)}_{i}", me, c, p)
        s = random.uniform(0.005, 0.015)
        o.scale = (s, s, s)
        kf(o, "location", t0, p)
        kf(
            o,
            "location",
            t1,
            p + Vector((random.uniform(-0.22, 0.22), random.uniform(-0.15, 0.15), random.uniform(0.05, rise))),
        )
        vis(o, t0, t1)


# ---------------- Base + World + Compositor 5.1 ----------------
def build_base():
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)

    sc.render.resolution_x, sc.render.resolution_y = T.RES
    sc.render.fps = T.FPS
    sc.frame_start, sc.frame_end = 1, T.TOTAL_FRAMES
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"

    ee = sc.eevee
    for k, v in (
        ("use_raytracing", True),
        ("use_fast_gi", True),
        ("use_shadows", True),
        ("volumetric_tile_size", "8"),
        ("volumetric_samples", 48),
        ("volumetric_start", 0.3),
        ("volumetric_end", 25.0),
        ("use_volumetric_shadows", False),
        ("shadow_pool_size", "512"),
    ):
        try:
            setattr(ee, k, v)
        except Exception as e:
            print("eevee", k, e)

    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.motion_blur_position = "START"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = -0.25
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    sc.render.image_settings.file_format = "PNG"

    # World: camera ve #05070B limpo; metais veem faixas softbox frias/quentes reais
    w = bpy.data.worlds.new("Forja_Studio")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputWorld")
    mix = nt.nodes.new("ShaderNodeMixShader")
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (*BG, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    bg_refl = nt.nodes.new("ShaderNodeBackground")
    bg_refl.inputs["Strength"].default_value = 2.6
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "Z"
    wv.inputs["Scale"].default_value = 2.4
    wv.inputs["Distortion"].default_value = 1.5
    rp = nt.nodes.new("ShaderNodeValToRGB")
    e = rp.color_ramp.elements
    e[0].position = 0.15
    e[0].color = (*lin("#070B12"), 1.0)
    e[1].position = 0.72
    e[1].color = (*lin("#6B9AC4"), 1.0)
    e_warm = rp.color_ramp.elements.new(0.92)
    e_warm.color = (*lin("#FFB070"), 1.0)

    L(tc.outputs["Generated"], wv.inputs["Vector"])
    L(wv.outputs["Fac"], rp.inputs["Fac"])
    L(rp.outputs["Color"], bg_refl.inputs["Color"])
    L(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    L(bg_refl.outputs[0], mix.inputs[1])
    L(bg_cam.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs["Surface"])

    col("Collection_Global")
    for n in T.CENAS:
        col(n)
    col("Cena_07_Encerramento")
    build_compositor()


def build_compositor():
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new("Comp_ZoomFatos", "CompositorNodeTree")
    sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    gl.name = "Glare"
    gl.inputs["Type"].default_value = "Fog Glow"
    gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = 0.9
    gl.inputs["Strength"].default_value = 0.55
    gl.inputs["Size"].default_value = 0.55

    im = ng.nodes.new("CompositorNodeImage")
    logo_path = os.path.join(HERE, "build", "caps", "logo.png")
    im.image = bpy.data.images.load(logo_path)
    im.image.pack()
    sl = ng.nodes.new("CompositorNodeScale")
    sl.name = "LogoScale"

    over = ng.nodes.new("CompositorNodeAlphaOver")
    go = ng.nodes.new("NodeGroupOutput")
    L = ng.links.new
    L(rl.outputs["Image"], gl.inputs["Image"])
    L(gl.outputs["Image"], over.inputs["Background"])
    L(im.outputs["Image"], sl.inputs["Image"])
    L(sl.outputs["Image"], over.inputs["Foreground"])
    L(over.outputs[0], go.inputs[0])
    sc.render.use_compositing = True


# ---------------- Cena 1: Lamina Curva ----------------
def build_c1():
    c = col(T.CENAS[0])
    X = T.XS[0]
    a, b = T.CUT[0], T.CUT[1]

    pivot = empty("C1_EspadaPivot", (X, 0.0, 0.0), c)
    # Lamina cimitarra vertical com secao losangular real
    bm = bmesh.new()
    segs = 64
    rings = []
    for i in range(segs + 1):
        s = i / segs
        z = -1.35 + s * 3.15
        x_curve = 0.34 * (s ** 1.9)
        half_w = 0.20 * (1.0 - 0.55 * (s ** 2.6)) if s < 0.92 else 0.20 * 0.45 * max(0.03, (1.0 - s) / 0.08)
        half_t = 0.042 * (1.0 - 0.78 * s) + 0.005
        # 4 pontos do losango: dorso (+x_curve - half_w), face frontal (+y), fio (-x?), face traseira (-y)
        p_back = bm.verts.new((x_curve - half_w * 0.45, 0.0, z))
        p_front = bm.verts.new((x_curve, half_t, z))
        p_edge = bm.verts.new((x_curve + half_w * 0.75, 0.0, z))
        p_rear = bm.verts.new((x_curve, -half_t, z))
        rings.append((p_back, p_front, p_edge, p_rear))
    for i in range(segs):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(4):
            bm.faces.new((r0[k], r0[(k + 1) % 4], r1[(k + 1) % 4], r1[k]))
    bm.faces.new(reversed(rings[0]))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    blade_me = finish_mesh(bm, "C1_BladeM", MAT["wootz"], smooth=True, bevel=0.002)
    blade = obj("C1_Blade", blade_me, c, (0, 0, 0), (0, math.radians(-8), 0))
    child(blade, pivot)

    # Guarda de bronze + cabo + pomo
    guard = obj("C1_Guard", box_mesh("C1_GuardM", (0.68, 0.14, 0.09), MAT["bronze"], bevel=0.02), c, (0.04, 0, -1.36))
    child(guard, blade)
    grip = obj("C1_Grip", cyl_mesh("C1_GripM", 0.055, 0.048, 0.58, MAT["grip"], seg=24, bevel=0.01), c, (0.0, 0, -1.68))
    child(grip, blade)
    pommel = obj("C1_Pommel", sphere_mesh("C1_PommelM", 0.078, MAT["bronze"], sub=3), c, (0.0, 0, -1.98))
    child(pommel, blade)

    kf(pivot, "rotation_euler", a, (0.0, 0.0, math.radians(-26)))
    kf(pivot, "rotation_euler", b, (0.0, 0.0, math.radians(28)))

    # Feixe de luz especular deslizando ao longo do fio
    sweep = area(c, "C1_SweepLight", (X - 1.6, -2.4, -0.8), 260, 0.7, (0.85, 0.94, 1.0), (X, 0, -0.4))
    kf(sweep, "location", a, (X - 1.6, -2.4, -0.8))
    kf(sweep, "location", b, (X + 1.4, -2.2, 1.8))

    three_point(c, X, key=340, fill=75, rim_c=420, rim_w=240, z=0.3)
    volume_box(c, "C1_Vol", (X, 0, 0.3), (7, 7, 7), 0.004, (0.45, 0.65, 0.90))
    floating_motes(c, X, 65, MAT["dust"], a, b, spread=(1.8, 1.5, 2.0), z_center=0.2)
    for o in (blade, guard, grip, pommel):
        vis(o, a, b)


# ---------------- Cena 2: Flexibilidade + Linhas de Tensao ----------------
def build_c2():
    c = col(T.CENAS[1])
    X = T.XS[1]
    a, b = T.CUT[1], T.CUT[2]

    # Dois suportes de bigorna nas pontas
    for side in (-1, 1):
        sup = obj(
            f"C2_Support_{side}",
            box_mesh(f"C2_SupM_{side}", (0.32, 0.42, 0.85), MAT["anvil"], bevel=0.02),
            c,
            (X + side * 1.25, 0.0, -0.62),
        )
        vis(sup, a, b)

    # Lamina horizontal com Shape Key exato de deflexao elastica
    bm = bmesh.new()
    nx, nz = 64, 8
    L_span = 3.0
    grid = []
    for ix in range(nx + 1):
        u = ix / nx
        x = -L_span / 2 + u * L_span
        col_v = []
        # Secao losangular fina vista de frente/3-4
        w = 0.24 * (1.0 - 0.15 * abs(x) / 1.5)
        th = 0.036
        pts = [(x, 0.0, th), (x, w * 0.5, 0.0), (x, 0.0, -th), (x, -w * 0.5, 0.0)]
        for px, py, pz in pts:
            col_v.append(bm.verts.new((px, py, pz)))
        grid.append(col_v)
    for ix in range(nx):
        r0, r1 = grid[ix], grid[ix + 1]
        for k in range(4):
            bm.faces.new((r0[k], r0[(k + 1) % 4], r1[(k + 1) % 4], r1[k]))
    bm.faces.new(reversed(grid[0]))
    bm.faces.new(grid[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = finish_mesh(bm, "C2_FlexBladeM", MAT["wootz"], smooth=True)
    blade = obj("C2_FlexBlade", me, c, (X, 0.0, -0.10), (math.radians(-18), 0.0, 0.0))

    sk0 = blade.shape_key_add(name="Basis")
    sk1 = blade.shape_key_add(name="Bend")
    for v in sk1.data:
        px = v.co.x
        # Deflexao elastica suave max no centro (-0.42)
        factor = max(0.0, math.cos(math.pi * px / (L_span * 1.05)))
        v.co.z -= 0.44 * factor

    # Linhas sutis de tensao ciano neon acompanhando a curvatura
    stress_objs = []
    for k, y_off in enumerate((-0.07, -0.02, 0.03, 0.08)):
        cu = bpy.data.curves.new(f"C2_Stress_{k}", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 0.0055
        cu.bevel_resolution = 2
        sp = cu.splines.new("POLY")
        pts_n = 36
        sp.points.add(pts_n)
        for i in range(pts_n + 1):
            px = -1.35 + 2.70 * (i / pts_n)
            sp.points[i].co = (px, y_off, 0.038 if k % 2 == 0 else -0.038, 1.0)
        cu.materials.append(MAT["stress"])
        # Converter em mesh para usar o mesmo shape key exato
        so = obj(f"C2_Stress_{k}", cu, c, (X, 0.0, -0.10), (math.radians(-18), 0.0, 0.0))
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        sm = bpy.data.meshes.new_from_object(so.evaluated_get(deps))
        sm.materials.append(MAT["stress"])
        bpy.data.objects.remove(so, do_unlink=True)
        smo = obj(f"C2_StressMesh_{k}", sm, c, (X, 0.0, -0.10), (math.radians(-18), 0.0, 0.0))
        smo.shape_key_add(name="Basis")
        sb = smo.shape_key_add(name="Bend")
        for v in sb.data:
            factor = max(0.0, math.cos(math.pi * v.co.x / (L_span * 1.05)))
            v.co.z -= 0.44 * factor
        stress_objs.append(smo)

    # Barra superior de pressao
    press = obj("C2_Press", cyl_mesh("C2_PressM", 0.06, 0.06, 1.1, MAT["anvil"], seg=24, bevel=0.01), c, (X, 0.0, 0.55))

    # Animacao: repouso -> enverga -> retorno elastico perfeito
    t_f0 = T.C2_FLEX
    t_pk = T.C2_PEAK
    t_ret = min(b - 0.35, t_pk + 1.45)
    for target in [blade] + stress_objs:
        kb = target.data.shape_keys.key_blocks["Bend"]
        for t, val in ((a, 0.0), (t_f0, 0.0), (t_pk, 1.0), (t_ret, -0.08), (b, 0.0)):
            kb.value = val
            kb.keyframe_insert("value", frame=F(t))
        vis(target, a, b)

    kf(press, "location", a, (X, 0.0, 0.55))
    kf(press, "location", t_f0, (X, 0.0, 0.18))
    kf(press, "location", t_pk, (X, 0.0, -0.34))
    kf(press, "location", t_ret, (X, 0.0, 0.25))
    kf(press, "location", b, (X, 0.0, 0.55))
    vis(press, a, b)

    key_s(MAT["stress"], ((a, 0.0), (t_f0, 0.3), (t_pk, 9.5), (t_ret, 0.6), (b, 0.0)))

    three_point(c, X, key=340, fill=75, rim_c=420, rim_w=210, z=0.0)
    volume_box(c, "C2_Vol", (X, 0, 0.0), (7, 6, 6), 0.004, (0.45, 0.68, 0.92))
    floating_motes(c, X, 50, MAT["dust"], a, b, spread=(1.8, 1.5, 1.8))


# ---------------- Cena 3: Superficie Macro -> Nanotubos de Carbono ----------------
def build_c3():
    c = col(T.CENAS[2])
    X = T.XS[2]
    a, mid, b = T.CUT[2], T.C3_DIVE, T.CUT[3]

    # Set 3A (Z = 0): Placa macro de aco Wootz com micro-fissura luminosa
    slab_l = obj("C3_SlabL", box_mesh("C3_SlabLM", (1.8, 1.8, 0.35), MAT["wootz"], bevel=0.015), c, (X - 0.94, 0.0, 0.0))
    slab_r = obj("C3_SlabR", box_mesh("C3_SlabRM", (1.8, 1.8, 0.35), MAT["wootz"], bevel=0.015), c, (X + 0.94, 0.0, 0.0))
    seam = obj("C3_SeamGlow", box_mesh("C3_SeamM", (0.14, 1.75, 0.28), MAT["nano"], bevel=0.005), c, (X, 0.0, -0.02))
    for o in (slab_l, slab_r, seam):
        vis(o, a, mid + 0.05)

    # Set 3B (Z = -5.0): Camara microscopica de nanotubos de carbono 3D
    zc = -5.0
    # Matriz metalica escura translucida envolvendo
    shell = obj("C3_Matrix", cyl_mesh("C3_MatrixM", 3.4, 3.4, 5.5, MAT["xray_c3"], seg=32), c, (X, 0.0, zc), (math.radians(90), 0, 0))
    vis(shell, mid - 0.05, b)

    # 16 Nanotubos principais + aneis moleculares + pulsos luminosos viajando
    for i in range(16):
        ang = random.uniform(-0.85, 0.85)
        ang2 = random.uniform(-0.55, 0.55)
        ox = X + random.uniform(-1.05, 1.05)
        oy = random.uniform(-0.85, 0.85)
        oz = zc + random.uniform(-1.35, 1.35)
        p0 = Vector((ox, oy, oz))
        dir_v = Vector((math.sin(ang), math.sin(ang2) * 0.4, math.cos(ang))).normalized()

        cu = bpy.data.curves.new(f"C3_Nano_{i}", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = random.uniform(0.011, 0.020)
        cu.bevel_resolution = 4
        sp = cu.splines.new("NURBS")
        sp.points.add(4)
        for k in range(5):
            u = (k - 2) * 0.75
            wob = Vector((math.sin(i + k) * 0.14, math.cos(i * 2 + k) * 0.12, math.sin(k * 1.3) * 0.10))
            pt = p0 + dir_v * u + wob
            sp.points[k].co = (pt.x, pt.y, pt.z, 1.0)
        sp.use_endpoint_u = True
        cu.materials.append(MAT["nano"] if i % 2 == 0 else MAT["nano_ice"])
        no = obj(f"C3_Nano_{i}", cu, c)
        vis(no, mid - 0.05, b)

        # Pulso luminoso correndo ao longo do tubo
        pulse = obj(f"C3_Pulse_{i}", sphere_mesh(f"C3_PulseM_{i}", 0.032, MAT["nano_ice"], sub=2), c)
        p_start = p0 - dir_v * 1.2
        p_end = p0 + dir_v * 1.2
        kf(pulse, "location", mid, p_start)
        kf(pulse, "location", b, p_end)
        vis(pulse, mid - 0.05, b)

    # Redes cristalinas (anel/esfera molecular)
    for j in range(18):
        pos = (X + random.uniform(-0.9, 0.9), random.uniform(-0.7, 0.7), zc + random.uniform(-1.1, 1.1))
        nd = obj(f"C3_Node_{j}", sphere_mesh(f"C3_NodeM_{j}", random.uniform(0.022, 0.040), MAT["cyan_p"], sub=2), c, pos)
        vis(nd, mid - 0.05, b)

    key_s(MAT["nano"], ((a, 3.2), (mid, 4.2), (T.C3_DEEP, 5.5), (b, 4.5)))

    three_point(c, X, key=260, fill=55, rim_c=320, rim_w=90, z=0.0)
    point(c, "C3_CoreLight", (X, -1.2, zc), 18.0, CIANO, 0.5, shadow=False)
    volume_box(c, "C3_VolA", (X, 0, 0), (6, 6, 4), 0.004, (0.3, 0.75, 1.0))
    volume_box(c, "C3_VolB", (X, 0, zc), (6, 6, 6), 0.006, (0.15, 0.65, 0.90))
    floating_motes(c, X, 60, MAT["cyan_p"], mid, b, spread=(1.3, 1.0, 1.5), z_center=zc, rise=0.18)


# ---------------- Cena 4: Cadinho Incandescente + Minerio Wootz ----------------
def build_crucible_assembly(c, X, name_prefix, molten_mat, t0, t1):
    # Perfil de cadinho espesso (parede dupla solida)
    profile = [
        (0.05, -0.95),
        (0.68, -0.95),
        (0.95, -0.45),
        (1.06, 0.55),
        (1.02, 0.72),
        (0.86, 0.72),
        (0.82, 0.45),
        (0.72, -0.45),
        (0.45, -0.72),
        (0.05, -0.72),
    ]
    cru = obj(f"{name_prefix}_Crucible", revolve_mesh(f"{name_prefix}_CruM", profile, MAT["crucible"], seg=56), c, (X, 0.0, 0.0))
    vis(cru, t0, t1)

    # Poca de metal liquido com onda/ebulicao via Shape Key
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=28, y_segments=28, size=0.86)
    # Recortar em disco
    for v in list(bm.verts):
        if v.co.xy.length > 0.85:
            v.co.xy = v.co.xy.normalized() * 0.85
    pool_me = finish_mesh(bm, f"{name_prefix}_PoolM", molten_mat, smooth=True)
    pool = obj(f"{name_prefix}_Pool", pool_me, c, (X, 0.0, 0.34))
    pool.shape_key_add(name="Basis")
    sk_b = pool.shape_key_add(name="Boil")
    for v in sk_b.data:
        r = v.co.xy.length
        v.co.z += 0.045 * math.sin(r * 10.0) * math.cos(v.co.x * 7.0)
    vis(pool, t0, t1)

    # Leito de brasas organicas sob o cadinho
    for i in range(32):
        ang = 2.0 * math.pi * i / 32.0 + random.uniform(-0.15, 0.15)
        rr = random.uniform(0.68, 1.22)
        emb = obj(
            f"{name_prefix}_Ember_{i}",
            sphere_mesh(f"{name_prefix}_EmbM_{i}", random.uniform(0.05, 0.10), MAT["ember"], sub=2),
            c,
            (X + rr * math.cos(ang), rr * math.sin(ang), random.uniform(-0.98, -0.84)),
        )
        emb.scale = (random.uniform(1.0, 1.4), random.uniform(0.8, 1.2), 0.55)
        vis(emb, t0, t1)

    return cru, pool, sk_b


def build_c4():
    c = col(T.CENAS[3])
    X = T.XS[3]
    a, b = T.CUT[3], T.CUT[4]
    molten, ns4 = molten_material("Molten_C4", base_strength=16.0)
    MAT["molten_c4"] = molten

    _, pool, sk_b = build_crucible_assembly(c, X, "C4", molten, a, b)

    # Animar Noise 4D + boil do metal liquido
    for t, w, bv in ((a, 0.0, 0.0), ((a + b) * 0.5, 2.5, 1.0), (b, 5.0, 0.2)):
        ns4.inputs["W"].default_value = w
        ns4.inputs["W"].keyframe_insert("default_value", frame=F(t))
        kb = pool.data.shape_keys.key_blocks["Boil"]
        kb.value = bv
        kb.keyframe_insert("value", frame=F(t))

    # 3 Lingotes de minerio Wootz submergindo no metal liquido
    for i, (ox, oy, rotz) in enumerate(((-0.28, 0.10, 0.3), (0.26, -0.08, -0.5), (0.02, 0.22, 1.1))):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.20)
        for v in bm.verts:
            v.co.x *= 1.35 + 0.25 * math.sin(v.co.y * 8.0 + i)
            v.co.z *= 0.72
        ing = obj(f"C4_Ingot_{i}", finish_mesh(bm, f"C4_IngM_{i}", MAT["ore"], smooth=False), c)
        kf(ing, "location", a, (X + ox, oy, 0.95 + i * 0.15))
        kf(ing, "location", T.C4_SINK, (X + ox * 0.7, oy * 0.7, 0.34))
        kf(ing, "location", b, (X + ox * 0.5, oy * 0.5, -0.05))
        kf(ing, "rotation_euler", a, (0.2 * i, 0.4, rotz))
        kf(ing, "rotation_euler", b, (0.8 + 0.3 * i, 1.2, rotz + 0.9))
        vis(ing, a, b)

    # Particulas luminosas douradas e ciano em espiral de conveccao + faiscas subindo
    for i in range(70):
        mat_p = MAT["gold_p"] if i % 3 != 0 else MAT["cyan_p"]
        p_obj = obj(f"C4_Trace_{i}", sphere_mesh(f"C4_TrM_{i}", random.uniform(0.012, 0.028), mat_p, sub=1), c)
        ang0 = random.uniform(0, 2 * math.pi)
        r0 = random.uniform(0.15, 0.72)
        z0 = random.uniform(0.36, 0.62)
        for step_k in range(4):
            u = step_k / 3.0
            ang = ang0 + u * 3.8
            rr = r0 * (1.0 - 0.25 * u)
            zz = z0 + 0.35 * math.sin(u * math.pi) + (0.65 * u if i % 4 == 0 else 0.0)
            kf(p_obj, "location", a + (b - a) * u, (X + rr * math.cos(ang), rr * math.sin(ang), zz))
        vis(p_obj, a, b)

    p_glow = point(c, "C4_PoolLight", (X, 0.0, 0.95), 260.0, (1.0, 0.48, 0.14), 0.35)
    key_energy(p_glow, ((a, 240), (T.C4_SINK, 340), (b, 300)))
    three_point(c, X, key=260, fill=65, rim_c=340, rim_w=280, z=0.3)
    volume_box(c, "C4_Vol", (X, 0, 0.6), (6, 6, 5), 0.006, (0.9, 0.55, 0.35))


# ---------------- Cena 5: Resfriamento e Perda da Tecnica ----------------
def build_c5():
    c = col(T.CENAS[4])
    X = T.XS[4]
    a, b = T.CUT[4], T.CUT[5]
    cool_mat, ns5 = molten_material("Molten_C5_Cool", base_strength=13.0)

    build_crucible_assembly(c, X, "C5", cool_mat, a, b)

    # Queda gradual da emissao do metal e das brasas ate cinza frio
    key_s(cool_mat, ((a, 10.0), (T.C5_ESGOTAM, 3.2), (b - 0.6, 0.15), (b, 0.02)))
    key_s(MAT["ember"], ((a, 4.2), (T.C5_ESGOTAM, 1.4), (b, 0.03)))
    for t, w in ((a, 5.0), (T.C5_ESGOTAM, 5.8), (b, 6.0)):
        ns5.inputs["W"].default_value = w
        ns5.inputs["W"].keyframe_insert("default_value", frame=F(t))

    # Filamentos internos ciano apagando suavemente
    cool_cyan = glow_anim_material("C5_FadeCyan", CIANO, 5.5)
    key_s(cool_cyan, ((a, 5.5), (T.C5_ESGOTAM, 1.5), (b - 0.4, 0.0)))
    for i in range(12):
        ang = 2 * math.pi * i / 12
        rr = random.uniform(0.18, 0.62)
        fil = obj(
            f"C5_Fil_{i}",
            cyl_mesh(f"C5_FilM_{i}", 0.012, 0.008, 0.45, cool_cyan, seg=12),
            c,
            (X + rr * math.cos(ang), rr * math.sin(ang), 0.42),
            (random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), ang),
        )
        vis(fil, a, b)

    # Fumaca volumetrica subindo lentamente
    smoke_obj, smoke_v = volume_box(c, "C5_Smoke", (X, 0.0, 0.9), (3.2, 3.2, 2.8), 0.012, (0.35, 0.40, 0.48))
    kf(smoke_obj, "location", a, (X, 0.0, 0.65))
    kf(smoke_obj, "location", b, (X, 0.0, 1.95))

    p_cool = point(c, "C5_PoolLight", (X, 0.0, 0.95), 220.0, (1.0, 0.42, 0.12), 0.35)
    key_energy(p_cool, ((a, 220.0), (T.C5_ESGOTAM, 75.0), (b, 8.0)))
    three_point(c, X, key=240, fill=75, rim_c=360, rim_w=140, z=0.3)


# ---------------- Cena 6: Raio-X Comparativo (Moderno vs Wootz) ----------------
def build_c6():
    c = col(T.CENAS[5])
    X = T.XS[5]
    a, b = T.CUT[5], T.CUT[6]

    # Divisor sutil vertical no centro
    div = obj("C6_Divider", box_mesh("C6_DivM", (0.014, 0.05, 2.55), MAT["mod_a"], smooth=False), c, (X, 0.0, 0.0))
    vis(div, a, b)

    # Bloco Esquerdo (Moderno): casca Raio-X + 16 camadas retas paralelas
    lx = X - 0.72
    shell_l = obj("C6_ModernShell", box_mesh("C6_ModShM", (1.08, 0.38, 2.25), MAT["xray_mod"], bevel=0.03), c, (lx, 0.0, 0.0))
    vis(shell_l, a, b)
    for k in range(16):
        z_l = -1.02 + k * (2.04 / 15.0)
        layer = obj(
            f"C6_ModLayer_{k}",
            box_mesh(f"C6_ModLM_{k}", (0.96, 0.28, 0.055), MAT["mod_a"] if k % 2 == 0 else MAT["mod_b"], bevel=0.004),
            c,
            (lx, 0.0, z_l),
        )
        vis(layer, a, b)

    # Bloco Direito (Wootz Original): casca Raio-X ciano + rede cristalina organica de nanotubos
    rx = X + 0.72
    shell_r = obj("C6_WootzShell", box_mesh("C6_WooShM", (1.08, 0.38, 2.25), MAT["xray_wootz"], bevel=0.03), c, (rx, 0.0, 0.0))
    vis(shell_r, a, b)

    # 18 Filamentos organicos entrelaçados dentro do bloco Wootz
    for i in range(18):
        cu = bpy.data.curves.new(f"C6_WootzNet_{i}", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = random.uniform(0.007, 0.013)
        cu.bevel_resolution = 3
        sp = cu.splines.new("NURBS")
        sp.points.add(5)
        x_base = rx + random.uniform(-0.38, 0.38)
        y_base = random.uniform(-0.10, 0.10)
        for k in range(6):
            u = k / 5.0
            zz = -0.98 + u * 1.96
            xx = max(rx - 0.45, min(rx + 0.45, x_base + 0.22 * math.sin(u * 4.5 + i)))
            yy = max(-0.13, min(0.13, y_base + 0.08 * math.cos(u * 5.0 + i * 0.7)))
            sp.points[k].co = (xx, yy, zz, 1.0)
        sp.use_endpoint_u = True
        cu.materials.append(MAT["nano"] if i % 2 == 0 else MAT["nano_ice"])
        wn = obj(f"C6_WootzNet_{i}", cu, c)
        vis(wn, a, b)

    # Nos cristalinos internos pulsando no bloco Wootz
    for j in range(20):
        pos = (rx + random.uniform(-0.40, 0.40), random.uniform(-0.11, 0.11), random.uniform(-0.92, 0.92))
        nd = obj(f"C6_Node_{j}", sphere_mesh(f"C6_NodeM_{j}", random.uniform(0.018, 0.035), MAT["cyan_p"], sub=1), c, pos)
        vis(nd, a, b)

    three_point(c, X, key=300, fill=75, rim_c=420, rim_w=160, z=0.0)
    volume_box(c, "C6_Vol", (X, 0, 0), (6, 6, 5), 0.004, (0.35, 0.75, 1.0))


# ---------------- Camera ----------------
def build_camera():
    sc = bpy.context.scene
    g = col("Collection_Global")
    tgt = obj("CamAlvo", None, g)
    cd = bpy.data.cameras.new("Cam")
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = 36.0
    cd.dof.use_dof = True
    cam = obj("Cam", cd, g)
    sc.camera = cam

    k = cam.constraints.new("TRACK_TO")
    k.target = tgt
    k.track_axis = "TRACK_NEGATIVE_Z"
    k.up_axis = "UP_Y"

    cuts = set()
    for a, b, keys in T.SEGS:
        f0 = 1 if a == 0.0 else F(a) + 1
        f1 = T.TOTAL_FRAMES if b >= T.DURATION - 1e-4 else F(b)
        for idx, (t, p, tg, lens, fstop) in enumerate(keys):
            fr = f0 if idx == 0 else (f1 if idx == len(keys) - 1 else F(t))
            cam.location = p
            tgt.location = tg
            cd.lens = lens
            cd.dof.focus_distance = (Vector(p) - Vector(tg)).length
            cd.dof.aperture_fstop = fstop
            cam.keyframe_insert("location", frame=fr)
            tgt.keyframe_insert("location", frame=fr)
            cd.keyframe_insert("lens", frame=fr)
            cd.dof.keyframe_insert("focus_distance", frame=fr)
            cd.dof.keyframe_insert("aperture_fstop", frame=fr)
        cuts.add(f1)

    for ob in (cam, tgt, cd):
        for fc in iter_fcurves(ob):
            for kp in fc.keyframe_points:
                if int(round(kp.co[0])) in cuts:
                    kp.interpolation = "CONSTANT"

    cd.clip_start = 0.05
    cd.clip_end = 50.0
    sc.frame_set(1)


def save():
    bpy.context.scene.frame_set(1)
    out_blend = os.path.join(HERE, "scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    print("scene.blend salvo; frames=", bpy.context.scene.frame_end, "objetos=", len(bpy.data.objects))


STEPS = (build_base, materials, build_c1, build_c2, build_c3, build_c4, build_c5, build_c6, build_camera, save)
if __name__ == "__main__":
    for step in STEPS:
        print("etapa", step.__name__, flush=True)
        step()
    print("SCENE_OK")
