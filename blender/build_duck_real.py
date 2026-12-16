# -*- coding: utf-8 -*-
"""Streetwear Duck v3 "collectible figurine" - built live inside Blender 4.5.
Requires real_textures.py to have been run first (packed T_* images).
Faces -Y, Z up. Height ~2.2 units.
"""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils import noise as mnoise

rng = random.Random(23)

# ---------------------------------------------------------------------------
# basic helpers
# ---------------------------------------------------------------------------
def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col(r, g, b):
    return (lin(r), lin(g), lin(b), 1.0)


def fbm(p, freq=1.0, seed=0.0):
    q = Vector((p.x * freq + seed * 17.3, p.y * freq + seed * 9.1, p.z * freq + seed * 5.7))
    return (mnoise.noise(q) + 0.5 * mnoise.noise(q * 2.03) + 0.25 * mnoise.noise(q * 4.1)) / 1.75


def reset_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for store in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures, bpy.data.cameras, bpy.data.lights,
                  bpy.data.materials, bpy.data.actions):
        for b in list(store):
            try:
                store.remove(b)
            except Exception:
                pass
    for _ in range(3):
        try:
            bpy.data.orphans_purge(do_recursive=True)
        except Exception:
            pass
    bpy.context.scene.frame_set(0)


COLL = None
PREVIEW = None


def new_collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def mat(name, rgba, rough=0.5, metal=0.0, coat=0.0, sheen=0.0, sheen_rough=0.45, spec=0.5, emit=0.0,
        normal=None, n_strength=0.5, n_scale=(1, 1), alpha=1.0, blend=False, coat_rough=0.08,
        tex=None, tex_scale=(1, 1), tex_srgb=True, tex_to_normal=False):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Base Color"].default_value = rgba
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    # NOTE: no Sheen Weight on purpose - the glTF exporter maps it to a full-white
    # KHR_materials_sheen that washes out dark fabrics in three.js.
    for key, val in (("Coat Weight", coat), ("Coat Roughness", coat_rough),
                     ("Specular IOR Level", spec), ("Emission Strength", emit),
                     ("Alpha", alpha)):
        if key in b.inputs:
            b.inputs[key].default_value = val
    m.diffuse_color = (*rgba[:3], 1.0)

    def make_tex(img, scale, non_color):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale[0], scale[1], 1.0)
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = img
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
        return ti

    if tex is not None:
        img = bpy.data.images.get(tex)
        if img is not None:
            if not tex_srgb:
                img.colorspace_settings.name = "Non-Color"
            ti = make_tex(img, tex_scale, not tex_srgb)
            target = b.inputs["Normal"] if tex_to_normal else b.inputs["Base Color"]
            if tex_to_normal:
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = n_strength
                nt.links.new(ti.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], target)
            else:
                nt.links.new(ti.outputs["Color"], target)
    if normal is not None:
        img = bpy.data.images.get(normal)
        if img is not None:
            img.colorspace_settings.name = "Non-Color"
            ti = make_tex(img, n_scale, True)
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = n_strength
            nt.links.new(ti.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if blend:
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
        try:
            m.blend_method = "BLEND"
        except Exception:
            pass
    return m


def finish(bm, name, material, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), smooth=True, bind=None, coll=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    (coll or COLL).objects.link(o)
    o.location = Vector(loc)
    o.rotation_mode = "XYZ"
    o.rotation_euler = Euler(rot)
    o.scale = Vector(scale)
    if material:
        me.materials.append(material)
    if bind:
        o["bind"] = bind
    return o


def ellipsoid(name, material, center, radii, rot=(0, 0, 0), segs=32, rings=20, bind=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0, calc_uvs=True)
    return finish(bm, name, material, loc=center, rot=rot, scale=radii, bind=bind)


def ellipsoid_between(name, material, p1, p2, rx, ry, extra=0.0, bind=None, segs=32, rings=20):
    p1 = Vector(p1)
    p2 = Vector(p2)
    d = p2 - p1
    length = d.length
    q = d.normalized().to_track_quat("Z", "Y")
    center = (p1 + p2) / 2
    return ellipsoid(name, material, center, (rx, ry, length / 2 + extra), rot=q.to_euler(), segs=segs, rings=rings, bind=bind)


def rounded_box(name, material, center, size, bevel=0.03, seg=3, rot=(0, 0, 0), bind=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.45), segments=seg, profile=0.5, affect="EDGES")
    return finish(bm, name, material, loc=center, rot=rot, bind=bind, smooth=smooth)


def rod(name, material, p1, p2, radius, radius2=None, segs=16, bind=None):
    p1 = Vector(p1)
    p2 = Vector(p2)
    d = p2 - p1
    length = d.length
    q = d.normalized().to_track_quat("Z", "Y")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius,
                          radius2=radius if radius2 is None else radius2, depth=length, calc_uvs=True)
    return finish(bm, name, material, loc=(p1 + p2) / 2, rot=q.to_euler(), bind=bind)


def lock(name, material, p0, p1, p2, p3, r0, r1=0.006, wide_u=1.0, thin_v=0.65, twist=0.0, rings=10, sides=8,
         bind=None, power=0.85, bulge=0.0):
    """Curved tapered feather / hair lock along a cubic bezier."""
    p0, p1, p2, p3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = {}
    ring_verts = []
    u = None
    prev_tan = Vector((0, 0, 1))
    for i in range(rings + 1):
        t = i / rings
        c = (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3
        tan = 3 * (1 - t) ** 2 * (p1 - p0) + 6 * (1 - t) * t * (p2 - p1) + 3 * t * t * (p3 - p2)
        if tan.length < 1e-9:
            tan = prev_tan.copy()
        tan.normalize()
        if u is None:
            ref = Vector((0, 1, 0)) if abs(tan.z) >= 0.85 else Vector((0, 0, 1))
            u = tan.cross(ref).normalized()
        else:
            u = u - tan * u.dot(tan)
            if u.length < 1e-5:
                u = tan.cross(Vector((1, 0, 0)))
            u.normalize()
        v = tan.cross(u).normalized()
        if twist:
            ang = twist * t
            uu = u * math.cos(ang) + v * math.sin(ang)
            vv = -u * math.sin(ang) + v * math.cos(ang)
        else:
            uu, vv = u, v
        r = (r1 + (r0 - r1) * (1 - t) ** power) * (1.0 + bulge * math.sin(math.pi * t))
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            pos = c + (uu * math.cos(a) * wide_u + vv * math.sin(a) * thin_v) * r
            vert = bm.verts.new(pos)
            uvs[vert] = (k / sides, t)
            ring.append(vert)
        ring_verts.append(ring)
        prev_tan = tan
    for i in range(rings):
        for k in range(sides):
            f = bm.faces.new((ring_verts[i][k], ring_verts[i][(k + 1) % sides],
                              ring_verts[i + 1][(k + 1) % sides], ring_verts[i + 1][k]))
            for l in f.loops:
                l[uv_layer].uv = uvs[l.vert]
    # caps
    for ring, rev, vt in ((ring_verts[0], True, 0.0), (ring_verts[-1], False, 1.0)):
        c0 = sum((vert.co for vert in ring), Vector()) / len(ring)
        cv = bm.verts.new(c0)
        uvs[cv] = (0.5, vt)
        for k in range(len(ring)):
            vs = (ring[(k + 1) % len(ring)], ring[k], cv) if rev else (ring[k], ring[(k + 1) % len(ring)], cv)
            f = bm.faces.new(vs)
            for l in f.loops:
                l[uv_layer].uv = uvs[l.vert]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bm, name, material, bind=bind)


def loft(name, material, profile, sides=48, bind=None, uv_scale=(1.0, 1.0), rot=(0, 0, 0), loc=(0, 0, 0),
         cap=True, ribs=0, rib_amp=0.0):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = {}
    rings = []
    n = len(profile)
    for i, (z, rx, ry) in enumerate(profile):
        th_off = 0.0
        ring = []
        for k in range(sides):
            th = 2 * math.pi * k / sides
            m = 1.0 + (rib_amp * math.cos(ribs * th) if ribs else 0.0)
            vert = bm.verts.new((rx * m * math.cos(th), ry * m * math.sin(th), z))
            uvs[vert] = (k / sides * uv_scale[0], i / (n - 1) * uv_scale[1])
            ring.append(vert)
        rings.append(ring)
    for i in range(n - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(sides):
            f = bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
            for l in f.loops:
                l[uv_layer].uv = uvs[l.vert]
    if cap:
        for ring, rev, vt in ((rings[0], True, 0.0), (rings[-1], False, 1.0)):
            c = sum((vert.co for vert in ring), Vector()) / len(ring)
            cv = bm.verts.new(c)
            uvs[cv] = (0.5, vt)
            for k in range(sides):
                vs = (ring[k], ring[(k + 1) % sides], cv) if rev else (ring[(k + 1) % sides], ring[k], cv)
                f = bm.faces.new(vs)
                for l in f.loops:
                    l[uv_layer].uv = uvs[l.vert]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bm, name, material, loc=loc, rot=rot, bind=bind)


def ribbed_ring(name, material, center, major, minor, ribs=44, rib_amp=0.016, major_segs=220, minor_segs=12,
                flatten=0.8, rot=(0, 0, 0), scale=(1, 1, 1), bind=None, uv_scale=(1.0, 1.0)):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = {}
    rings = []
    for i in range(major_segs):
        phi = 2 * math.pi * i / major_segs
        mod = 1.0 + rib_amp * math.cos(ribs * phi)
        ring = []
        for j in range(minor_segs):
            th = 2 * math.pi * j / minor_segs
            r = minor * mod
            rr = major + r * math.cos(th)
            vert = bm.verts.new((rr * math.cos(phi), rr * math.sin(phi), r * math.sin(th)))
            uvs[vert] = (i / major_segs * uv_scale[0], j / minor_segs * uv_scale[1])
            ring.append(vert)
        rings.append(ring)
    for i in range(major_segs):
        a = rings[i]
        b = rings[(i + 1) % major_segs]
        for j in range(minor_segs):
            f = bm.faces.new((a[j], b[j], b[(j + 1) % minor_segs], a[(j + 1) % minor_segs]))
            for l in f.loops:
                l[uv_layer].uv = uvs[l.vert]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bm, name, material, loc=center, rot=rot, scale=(scale[0], scale[1], scale[2] * flatten), bind=bind)


def torus(name, material, center, major, minor, rot=(0, 0, 0), scale=(1, 1, 1), mseg=44, nseg=16, bind=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=mseg,
                                     minor_segments=nseg, location=center, rotation=rot, generate_uvs=True)
    o = bpy.context.active_object
    o.name = name
    o.data.name = name
    o.scale = Vector(scale)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    COLL.objects.link(o)
    o.data.materials.append(material)
    for p in o.data.polygons:
        p.use_smooth = True
    if bind:
        o["bind"] = bind
    return o


def add_text(name, text, size, extrude, material, loc, rot, bind=None):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    tob = bpy.context.active_object
    tob.data.body = text
    tob.data.size = size
    tob.data.extrude = extrude
    tob.data.align_x = "CENTER"
    tob.data.align_y = "CENTER"
    for fpath in (r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\ariblk.ttf"):
        try:
            tob.data.font = bpy.data.fonts.load(fpath)
            break
        except Exception:
            pass
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.active_object
    ob.name = name
    ob.data.name = name
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    COLL.objects.link(ob)
    ob.data.materials.append(material)
    for p in ob.data.polygons:
        p.use_smooth = False
    if bind:
        ob["bind"] = bind
    return ob


def folds(obj, amp, freq, seed=0.0, mask=None, update=True):
    """Displace mesh vertices along their (world) normal using fractal noise."""
    if update:
        bpy.context.view_layer.update()
    me = obj.data
    M = obj.matrix_world.copy()
    Minv = M.inverted()
    Nmat = M.to_3x3().inverted().transposed()
    for v in me.vertices:
        wco = M @ v.co
        k = 1.0 if mask is None else mask(wco)
        if k <= 0.0:
            continue
        wn = (Nmat @ v.normal).normalized()
        d = amp * k * fbm(wco, freq, seed)
        v.co += Minv.to_3x3() @ (wn * d)
    me.update()


# ---------------------------------------------------------------------------
# materials
# ---------------------------------------------------------------------------
def make_materials():
    M = {}
    W = col(246, 243, 237)
    M["white"] = mat("Feathers_White", W, rough=0.6, sheen=0.35, sheen_rough=0.5, normal="T_FeatherNormal", n_strength=0.45, n_scale=(4, 4))
    M["hair"] = mat("Hair_White", col(252, 250, 246), rough=0.48, sheen=0.25, normal="T_FeatherNormal", n_strength=0.35, n_scale=(3, 2))
    M["hoodie"] = mat("Hoodie_Knit_Orange", col(232, 82, 12), rough=0.84, sheen=0.22, normal="T_KnitNormal", n_strength=0.75, n_scale=(6, 6))
    M["hoodie_dark"] = mat("Hoodie_Rib_DarkOrange", col(200, 60, 8), rough=0.86, sheen=0.2, normal="T_KnitNormal", n_strength=0.8, n_scale=(7, 3))
    M["hoodie_seam"] = mat("Hoodie_Seam", col(186, 56, 8), rough=0.85)
    M["band"] = mat("Headband_Knit_Orange", col(240, 116, 20), rough=0.8, sheen=0.22, normal="T_KnitNormal", n_strength=0.8, n_scale=(6, 3))
    M["band_light"] = mat("Headband_Rib_Light", col(250, 140, 40), rough=0.82, sheen=0.22, normal="T_KnitNormal", n_strength=0.85, n_scale=(8, 2))
    M["beak"] = mat("Beak_Orange", col(255, 150, 30), rough=0.3, coat=0.35, coat_rough=0.15, normal="T_LeatherNormal", n_strength=0.18, n_scale=(3, 3))
    M["beak_dark"] = mat("Beak_Lower_Orange", col(228, 104, 16), rough=0.36, coat=0.25, normal="T_LeatherNormal", n_strength=0.15, n_scale=(3, 3))
    M["nostril"] = mat("Beak_Nostril", col(138, 56, 8), rough=0.55)
    M["mouth"] = mat("Mouth_Dark", col(66, 26, 10), rough=0.6)
    M["tongue"] = mat("Tongue", col(238, 118, 108), rough=0.45)
    M["cargo"] = mat("Cargo_Twill_Black", col(34, 34, 40), rough=0.9, sheen=0.06, normal="T_TwillNormal", n_strength=0.7, n_scale=(7, 7))
    M["cargo_dark"] = mat("Cargo_Twill_Dark", col(25, 25, 30), rough=0.88, sheen=0.05, normal="T_TwillNormal", n_strength=0.7, n_scale=(7, 7))
    M["cargo_seam"] = mat("Cargo_Seam", col(56, 56, 62), rough=0.85)
    M["bandana"] = mat("Bandana_Print", col(255, 255, 255), rough=0.72, sheen=0.15, tex="T_Bandana", tex_scale=(1, 1))
    M["bandana_ring"] = mat("Bandana_Print_Ring", col(255, 255, 255), rough=0.72, sheen=0.15, tex="T_Bandana", tex_scale=(1, 0.6))
    M["bandana_solid"] = mat("Bandana_Solid_Black", col(20, 20, 23), rough=0.75, sheen=0.1)
    M["lens"] = mat("Glasses_Lens_Amber", col(28, 13, 4), rough=0.06, coat=0.8, coat_rough=0.03, spec=0.9, alpha=0.8, blend=True)
    M["frame"] = mat("Glasses_Frame_Orange", col(246, 124, 20), rough=0.24, coat=0.4, coat_rough=0.08)
    M["eye_white"] = mat("Eye_White", col(250, 248, 242), rough=0.22)
    M["iris"] = mat("Eye_Iris_Amber", col(188, 104, 16), rough=0.28, coat=0.2)
    M["pupil"] = mat("Eye_Pupil", col(10, 8, 6), rough=0.18, coat=0.3)
    M["shine"] = mat("Lens_Shine", col(255, 240, 215), rough=0.2, emit=0.6)
    M["shoe_orange"] = mat("Sneaker_Orange_Leather", col(240, 110, 22), rough=0.42, coat=0.12, normal="T_LeatherNormal", n_strength=0.35, n_scale=(4, 4))
    M["shoe_white"] = mat("Sneaker_White_Leather", col(247, 244, 237), rough=0.45, coat=0.1, normal="T_LeatherNormal", n_strength=0.35, n_scale=(4, 4))
    M["sole"] = mat("Sneaker_Midsole_Cream", col(240, 234, 222), rough=0.55, normal="T_LeatherNormal", n_strength=0.12, n_scale=(4, 4))
    M["outsole"] = mat("Sneaker_Outsole_Orange", col(232, 92, 18), rough=0.55)
    M["laces"] = mat("Sneaker_Laces_Black", col(24, 24, 28), rough=0.6)
    M["swoosh"] = mat("Sneaker_Swoosh_Dark", col(26, 28, 38), rough=0.35, coat=0.3)
    M["text"] = mat("Text_Navy", col(26, 36, 68), rough=0.72)
    return M


# ---------------------------------------------------------------------------
# torso profile helpers
# ---------------------------------------------------------------------------
TORSO_PROFILE = [
    (0.795, 0.205, 0.165),
    (0.815, 0.262, 0.202),
    (0.86, 0.282, 0.218),
    (0.93, 0.290, 0.224),
    (1.00, 0.290, 0.223),
    (1.07, 0.283, 0.216),
    (1.14, 0.274, 0.208),
    (1.21, 0.260, 0.197),
    (1.27, 0.236, 0.18),
    (1.32, 0.20, 0.156),
    (1.355, 0.148, 0.122),
    (1.375, 0.095, 0.085),
]


def resample(profile, factor=3):
    out = []
    for i in range(len(profile) - 1):
        a, b = profile[i], profile[i + 1]
        for j in range(factor):
            t = j / factor
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a))))
    out.append(profile[-1])
    return out


def torso_radius(z):
    prof = TORSO_PROFILE
    if z <= prof[0][0]:
        return prof[0][1], prof[0][2]
    if z >= prof[-1][0]:
        return prof[-1][1], prof[-1][2]
    for i in range(len(prof) - 1):
        z0, rx0, ry0 = prof[i]
        z1, rx1, ry1 = prof[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return rx0 + (rx1 - rx0) * t, ry0 + (ry1 - ry0) * t
    return prof[-1][1], prof[-1][2]


def torso_front_y(x, z, offset=0.03):
    rx, ry = torso_radius(z)
    t = max(0.0, 1 - (x / rx) ** 2)
    return -ry * math.sqrt(t) - offset


# ---------------------------------------------------------------------------
# sneakers (high-top basketball shoes)
# ---------------------------------------------------------------------------
def build_sneaker(M, side):
    x = 0.15 * side
    s = "L" if side > 0 else "R"
    bone = f"foot.{s}"
    _before = set(o.name for o in COLL.objects)
    # outsole + midsole
    rounded_box(f"Sneaker_{s}_Outsole", M["outsole"], (x, -0.045, 0.014), (0.19, 0.355, 0.03), bevel=0.013, seg=3, bind=bone)
    rounded_box(f"Sneaker_{s}_Midsole", M["sole"], (x, -0.045, 0.052), (0.196, 0.36, 0.05), bevel=0.022, seg=4, bind=bone)
    rounded_box(f"Sneaker_{s}_MidsoleLine", M["shoe_orange"], (x, -0.045, 0.079), (0.19, 0.352, 0.016), bevel=0.007, seg=2, bind=bone)
    # upper body (orange leather)
    ellipsoid(f"Sneaker_{s}_Upper", M["shoe_orange"], (x, -0.025, 0.118), (0.09, 0.175, 0.098), bind=bone, segs=36, rings=22)
    # white toe box + perforations
    ellipsoid(f"Sneaker_{s}_Toe", M["shoe_white"], (x, -0.165, 0.098), (0.082, 0.09, 0.062), bind=bone, segs=32, rings=20)
    for i, (dx, dy) in enumerate([(-0.03, -0.012), (0.0, -0.02), (0.03, -0.012), (-0.015, 0.012), (0.015, 0.012)]):
        ellipsoid(f"Sneaker_{s}_Perf{i}", M["nostril"], (x + dx, -0.185 + dy, 0.152), (0.007, 0.007, 0.004), bind=bone, segs=10, rings=8)
    # orange mudguard wrapping toe
    for sx in (-1, 1):
        ellipsoid(f"Sneaker_{s}_Mudguard{'A' if sx > 0 else 'B'}", M["shoe_orange"],
                  (x + sx * 0.062, -0.135, 0.086), (0.033, 0.105, 0.045), rot=(0.12, 0, 0), bind=bone)
    ellipsoid(f"Sneaker_{s}_ToeBumper", M["shoe_orange"], (x, -0.222, 0.066), (0.072, 0.028, 0.03), bind=bone)
    # white side panels + dark swoosh + orange heel overlay
    for sx in (-1, 1):
        tag = "A" if sx > 0 else "B"
        ellipsoid(f"Sneaker_{s}_SidePanel{tag}", M["shoe_white"], (x + sx * 0.079, 0.012, 0.112), (0.017, 0.088, 0.042), rot=(0.05, 0, 0), bind=bone)
        lock(f"Sneaker_{s}_Swoosh{tag}", M["swoosh"],
             (x + sx * 0.097, 0.078, 0.138), (x + sx * 0.099, 0.03, 0.072),
             (x + sx * 0.098, -0.06, 0.078), (x + sx * 0.094, -0.168, 0.132),
             0.024, 0.004, wide_u=0.4, thin_v=1.0, rings=12, sides=10, bind=bone, power=1.1)
    ellipsoid(f"Sneaker_{s}_HeelCounter", M["shoe_orange"], (x, 0.105, 0.14), (0.086, 0.068, 0.085), bind=bone)
    # high-top ankle collar (orange) + padded rim
    ellipsoid(f"Sneaker_{s}_Collar", M["shoe_orange"], (x, 0.058, 0.205), (0.078, 0.085, 0.075), bind=bone)
    torus(f"Sneaker_{s}_CollarPad", M["sole"], (x, 0.058, 0.252), 0.062, 0.02, scale=(1.0, 1.08, 0.85), mseg=28, nseg=10, bind=bone)
    # tongue + label
    ellipsoid(f"Sneaker_{s}_Tongue", M["shoe_white"], (x, -0.062, 0.205), (0.048, 0.045, 0.068), rot=(0.32, 0, 0), bind=bone)
    ellipsoid(f"Sneaker_{s}_TongueLabel", M["shoe_orange"], (x, -0.084, 0.262), (0.024, 0.014, 0.02), rot=(0.32, 0, 0), bind=bone)
    # laces (criss-cross) + hanging ends
    for i in range(5):
        t = i / 4
        yy = -0.148 + t * 0.105
        zz = 0.138 + t * 0.078
        rod(f"Sneaker_{s}_Lace{i}A", M["laces"], (x - 0.046, yy, zz), (x + 0.046, yy - 0.024, zz + 0.014), 0.0095, segs=10, bind=bone)
        rod(f"Sneaker_{s}_Lace{i}B", M["laces"], (x + 0.046, yy, zz), (x - 0.046, yy - 0.024, zz + 0.014), 0.0095, segs=10, bind=bone)
    lock(f"Sneaker_{s}_LaceEndA", M["laces"], (x - 0.02, -0.045, 0.225), (x - 0.05, -0.075, 0.215), (x - 0.07, -0.09, 0.17), (x - 0.068, -0.1, 0.12), 0.008, 0.006, rings=8, sides=8, bind=bone)
    lock(f"Sneaker_{s}_LaceEndB", M["laces"], (x + 0.02, -0.045, 0.225), (x + 0.055, -0.07, 0.212), (x + 0.075, -0.085, 0.17), (x + 0.072, -0.098, 0.125), 0.008, 0.006, rings=8, sides=8, bind=bone)
    # ankle strap / wing detail
    ellipsoid(f"Sneaker_{s}_AnkleWing", M["shoe_orange"], (x + side * 0.072, 0.045, 0.2), (0.018, 0.035, 0.042), bind=bone)
    ellipsoid(f"Sneaker_{s}_AnkleDot", M["sole"], (x + side * 0.086, 0.045, 0.2), (0.008, 0.016, 0.016), bind=bone)
    # scale the whole shoe up 8% around its ground contact point
    for o in COLL.objects:
        if o.name in _before:
            continue
        k = 1.08
        o.location = Vector((x + (o.location.x - x) * k, -0.03 + (o.location.y + 0.03) * k, o.location.z * k))
        o.scale = o.scale * k


# ---------------------------------------------------------------------------
# cargo pants
# ---------------------------------------------------------------------------
def build_leg(M, side):
    x = 0.15 * side
    s = "L" if side > 0 else "R"
    # ---- thigh (baggy, from knee overlap up to hip) ----
    thigh_prof = [
        (0.455, 0.127, 0.119),
        (0.52, 0.139, 0.129),
        (0.59, 0.147, 0.135),
        (0.66, 0.151, 0.138),
        (0.73, 0.150, 0.136),
        (0.79, 0.143, 0.129),
        (0.83, 0.126, 0.113),
        (0.86, 0.10, 0.09),
    ]
    thigh = loft(f"Pants_{s}_Thigh", M["cargo"], resample(thigh_prof, 3), sides=56, loc=(x, 0.004, 0.0),
                 uv_scale=(1, 1), bind=f"thigh.{s}")
    folds(thigh, 0.013, 11.5, seed=3.1 + side, mask=lambda c: 0.35 + 0.65 * min(1.0, max(0.0, (0.82 - c.z) / 0.3)))
    # ---- shin (knee down to gathered ankle, cuffs sit above the high-tops) ----
    shin_prof = [
        (0.228, 0.104, 0.098),
        (0.244, 0.119, 0.111),
        (0.27, 0.127, 0.119),
        (0.30, 0.123, 0.115),
        (0.34, 0.119, 0.111),
        (0.385, 0.120, 0.112),
        (0.43, 0.125, 0.117),
        (0.48, 0.133, 0.125),
        (0.53, 0.137, 0.129),
    ]
    shin = loft(f"Pants_{s}_Shin", M["cargo"], resample(shin_prof, 3), sides=56, loc=(x, 0.0, 0.0),
                uv_scale=(1, 1), bind=f"shin.{s}")
    # folds with extra gathering near the cuff
    bpy.context.view_layer.update()
    me = shin.data
    for v in me.vertices:
        w = Vector((v.co.x + x, v.co.y, v.co.z))
        bunch = math.exp(-((v.co.z - 0.28) / 0.07) ** 2)
        gather = 0.012 * bunch * math.sin((v.co.z - 0.22) * 140 + 2.2 * math.atan2(v.co.y, v.co.x) + 1.2 * fbm(w, 8.0, 4.0 + side))
        n = v.normal
        v.co += n * (0.012 * fbm(w, 12.0, 5.0 + side) + gather)
    me.update()
    # gathered ankle cuff (dark ribbed)
    ribbed_ring(f"Pants_{s}_AnkleCuff", M["cargo_dark"], (x, 0.0, 0.238), 0.100, 0.027, ribs=24, rib_amp=0.06,
                major_segs=144, minor_segs=10, flatten=1.0, scale=(1.1, 1.04, 1.0), bind=f"shin.{s}")
    # knee fold ring (part of shin, hides the seam when bending)
    ellipsoid(f"Pants_{s}_KneeFold", M["cargo"], (x, 0.004, 0.50), (0.134, 0.126, 0.055), bind=f"shin.{s}", segs=36, rings=18)

    # side seam line
    seam_pts = [(x + side * 0.15, 0.0, 0.78), (x + side * 0.152, 0.0, 0.64), (x + side * 0.147, 0.0, 0.51)]
    for i in range(len(seam_pts) - 1):
        rod(f"Pants_{s}_Seam{i}", M["cargo_seam"], seam_pts[i], seam_pts[i + 1], 0.0045, segs=8, bind=f"thigh.{s}")
    rod(f"Pants_{s}_SeamShin", M["cargo_seam"], (x + side * 0.135, 0.0, 0.46), (x + side * 0.128, 0.0, 0.27), 0.0045, segs=8, bind=f"shin.{s}")

    # ---- cargo pocket on the duck's RIGHT thigh (viewer's left) ----
    if side < 0:
        # pocket sits on the front-left of the duck's right thigh (clearly visible from the front)
        ppx, ppy = x - 0.112, -0.085
        rounded_box("Pants_CargoPocket", M["cargo_dark"], (ppx, ppy, 0.60), (0.06, 0.15, 0.17), bevel=0.026, seg=4,
                    rot=(0.0, 0.0, 0.6), bind=f"thigh.{s}")
        rounded_box("Pants_CargoFlap", M["cargo_dark"], (ppx - 0.02, ppy - 0.012, 0.695), (0.072, 0.162, 0.058), bevel=0.02, seg=4,
                    rot=(0.0, 0.0, 0.6), bind=f"thigh.{s}")
        ellipsoid("Pants_CargoButton", M["cargo_seam"], (ppx - 0.058, ppy - 0.062, 0.682), (0.013, 0.013, 0.013), bind=f"thigh.{s}", segs=14, rings=10)
        # pocket seam line
        rod("Pants_CargoSeamA", M["cargo_seam"], (ppx - 0.075, ppy - 0.05, 0.67), (ppx - 0.075, ppy - 0.05, 0.53), 0.004, segs=8, bind=f"thigh.{s}")
        # front pocket welt
        lock("Pants_FrontPocketWelt", M["cargo_seam"], (x - 0.05, -0.128, 0.80), (x - 0.066, -0.136, 0.77),
             (x - 0.09, -0.128, 0.73), (x - 0.097, -0.113, 0.67), 0.007, 0.005, rings=8, sides=8, bind=f"thigh.{s}")
    else:
        # dangling cloth strap on the duck's LEFT hip
        lock("Pants_Strap", M["cargo_dark"], (x + 0.155, -0.02, 0.70), (x + 0.175, -0.035, 0.66),
             (x + 0.175, -0.045, 0.6), (x + 0.165, -0.04, 0.545), 0.03, 0.02, wide_u=0.34, thin_v=1.0, twist=0.2, rings=8, sides=8, bind=f"thigh.{s}")
        rounded_box("Pants_StrapBuckle", M["laces"], (x + 0.17, -0.043, 0.60), (0.024, 0.02, 0.03), bevel=0.007, seg=2,
                    rot=(0.05, 0.1, 0.1), bind=f"thigh.{s}")
        lock("Pants_FrontPocketWelt", M["cargo_seam"], (x + 0.05, -0.128, 0.80), (x + 0.066, -0.136, 0.77),
             (x + 0.09, -0.128, 0.73), (x + 0.097, -0.113, 0.67), 0.007, 0.005, rings=8, sides=8, bind=f"thigh.{s}")


def build_pelvis(M):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=36, v_segments=20, radius=1.0, calc_uvs=True)
    o = finish(bm, "Pants_Pelvis", M["cargo"], loc=(0, 0.0, 0.815), scale=(0.255, 0.185, 0.135), bind="hips")
    folds(o, 0.008, 12.0, seed=8.0)


# ---------------------------------------------------------------------------
# hoodie
# ---------------------------------------------------------------------------
def build_hoodie(M):
    # ---- knit torso with folds ----
    torso = loft("Hoodie_Torso", M["hoodie"], resample(TORSO_PROFILE, 3), sides=72, uv_scale=(1, 1), bind="spine",
                 cap=True)
    bpy.context.view_layer.update()

    def torso_fold(co, n):
        w = co.copy()
        phi = math.atan2(co.y, co.x)
        low = max(0.0, min(1.0, (1.22 - co.z) / 0.34))
        drape = 0.0075 * low * math.sin(7.0 * phi + 2.6 * fbm(w, 3.2, 1.0) + 1.3)
        drape2 = 0.0035 * low * math.sin(13.0 * phi + 4.0 * fbm(w * 1.4, 2.6, 2.0))
        return 0.0115 * (0.45 + 0.55 * low) * fbm(w, 8.5, 1.5) + drape + drape2

    for v in torso.data.vertices:
        v.co += v.normal * torso_fold(v.co, v.normal)
    torso.data.update()

    # ---- ribbed hem ----
    ribbed_ring("Hoodie_Hem", M["hoodie_dark"], (0, 0.0, 0.80), 0.262, 0.036, ribs=64, rib_amp=0.055,
                major_segs=320, minor_segs=12, flatten=1.0, scale=(1.11, 1.0, 1.0), bind="spine")

    # ---- kangaroo pocket (hands tucked in) ----
    pk = rounded_box("Hoodie_Pocket", M["hoodie"], (0, -0.208, 0.925), (0.27, 0.075, 0.165), bevel=0.045, seg=5,
                     rot=(-0.10, 0, 0), bind="spine")
    folds(pk, 0.007, 11.0, seed=6.0)
    for sx in (-1, 1):
        rod(f"Hoodie_PocketWelt{sx}", M["hoodie_seam"], (sx * 0.118, -0.252, 0.995), (sx * 0.152, -0.24, 0.875), 0.0085, segs=10, bind="spine")

    # ---- "1934" print on the chest (duck's right / viewer's left) ----
    tx, tz = -0.165, 1.16
    add_text("Hoodie_Text_1934", "1934", 0.125, 0.008, M["text"], (tx, torso_front_y(tx, tz, 0.02), tz),
             (math.pi / 2, 0.0, -0.28), bind="spine")

    # ---- hood bunched behind the neck ----
    hood = ribbed_ring("Hoodie_HoodRoll", M["hoodie_dark"], (0, 0.035, 1.375), 0.128, 0.058, ribs=36, rib_amp=0.045,
                       major_segs=180, minor_segs=10, flatten=0.95, rot=(0.16, 0, 0), scale=(1.22, 1.08, 1.0), bind="chest")
    hb = ellipsoid("Hoodie_HoodBack", M["hoodie"], (0, 0.155, 1.315), (0.19, 0.115, 0.11), rot=(0.5, 0, 0), bind="chest")
    folds(hb, 0.009, 12.0, seed=7.0)

    # ---- baggy sleeves with folds, ribbed cuffs, hands tucked in the pocket ----
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        shoulder = Vector((side * 0.245, 0.0, 1.275))
        elbow = Vector((side * 0.335, -0.025, 1.03))
        wrist = Vector((side * 0.225, -0.165, 0.95))
        up = ellipsoid_between(f"Sleeve_{s}_Upper", M["hoodie"], shoulder, elbow, 0.106, 0.112, extra=0.075,
                               bind=f"upper_arm.{s}", segs=40, rings=24)
        folds(up, 0.012, 11.0, seed=4.0 + side)
        fore = ellipsoid_between(f"Sleeve_{s}_Fore", M["hoodie"], elbow, wrist, 0.096, 0.098, extra=0.05,
                                 bind=f"forearm.{s}", segs=36, rings=22)
        folds(fore, 0.011, 12.0, seed=9.0 + side)
        d = (wrist - elbow).normalized()
        q = d.to_track_quat("Z", "Y")
        ribbed_ring(f"Sleeve_{s}_Cuff", M["hoodie_dark"], wrist + d * 0.01, 0.06, 0.024, ribs=22, rib_amp=0.06,
                    major_segs=110, minor_segs=10, flatten=1.0, rot=q.to_euler(), scale=(1.0, 1.0, 1.0), bind=f"forearm.{s}")
        # hand peeking into the pocket
        hand_c = Vector((side * 0.168, -0.222, 0.95))
        ellipsoid(f"Hand_{s}", M["white"], hand_c, (0.048, 0.048, 0.042), rot=(0.4, 0, side * 0.3), bind=f"hand.{s}", segs=28, rings=16)
        ellipsoid(f"Hand_{s}_Thumb", M["white"], hand_c + Vector((-side * 0.03, -0.03, 0.016)), (0.022, 0.032, 0.024),
                  rot=(0.4, 0, 0), bind=f"hand.{s}")

    # ---- seam details on shoulders / armholes ----
    for sx in (-1, 1):
        lock(f"Hoodie_RaglanSeam{sx}", M["hoodie_seam"],
             (sx * 0.195, -0.145, 1.33), (sx * 0.225, -0.13, 1.31), (sx * 0.25, -0.06, 1.3), (sx * 0.262, 0.0, 1.298),
             0.006, 0.006, rings=8, sides=8, bind="spine")


# ---------------------------------------------------------------------------
# neck, feather ruff & bandana
# ---------------------------------------------------------------------------
def build_neck_bandana(M):
    neck = loft("Neck", M["white"],
                [(1.33, 0.088, 0.084), (1.40, 0.078, 0.074), (1.48, 0.072, 0.068), (1.56, 0.076, 0.072), (1.60, 0.082, 0.078)],
                sides=32, bind="neck")
    # short downy fluff on the back half of the upper neck only
    for i in range(9):
        ang = 0.45 + i / 8 * (math.pi - 0.9) + rng.uniform(-0.06, 0.06)
        cx, cy = math.cos(ang), math.sin(ang)
        base = Vector((cx * 0.064, cy * 0.06, 1.535 + rng.uniform(-0.012, 0.012)))
        out = Vector((cx, cy, 0))
        L = rng.uniform(0.04, 0.065)
        p1 = base + out * 0.018 + Vector((0, 0, 0.008))
        p2 = base + out * L * 0.7 + Vector((0, 0, -0.008))
        p3 = base + out * L + Vector((0, 0, -0.028 - rng.uniform(0, 0.015)))
        lock(f"Neck_Feather_{i:02d}", M["white"], base, p1, p2, p3, 0.03, 0.006, wide_u=0.8, thin_v=1.0,
             rings=6, sides=8, bind="neck")

    # ---- bandana ring ----
    torus("Bandana_Ring", M["bandana_ring"], (0, 0.004, 1.385), 0.122, 0.05, rot=(0.13, 0, 0), scale=(1.22, 1.16, 0.95),
          mseg=64, nseg=16, bind="chest")

    # ---- front triangle cloth ----
    def bpt(u, v):
        half_w = 0.2 * (1 - v) ** 0.92 + 0.012
        x = u * half_w
        z = 1.392 - v * 0.31
        # top edge tied around the neck ring, then draping onto the chest surface
        y_top = 0.004 - 0.136 * math.cos(u * 1.2)
        y_body = torso_front_y(x, z, 0.024 + 0.012 * math.sin(v * math.pi))
        k = min(1.0, v / 0.26)
        k = k * k * (3 - 2 * k)
        y = y_top * (1 - k) + y_body * k - 0.018 * math.sin(math.pi * k) * (1 - 0.3 * abs(u))
        return Vector((x, y, z))

    nu, nv = 22, 26
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    grid = []
    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu + 1):
            u = -1 + 2 * i / nu
            p = bpt(u, v)
            # soft cloth folds (two diagonal ripples radiating from the knot)
            ripple = 0.006 * math.sin((u * 2.3 + v * 3.4) * math.pi * 1.5) * (v ** 0.6) * (1 - v * 0.35)
            p.y -= ripple + 0.004 * fbm(p, 14.0, 3.3) * (0.3 + v)
            row.append(bm.verts.new(p))
        grid.append(row)
    uvmap = {}
    for j in range(nv + 1):
        for i in range(nu + 1):
            p = bpt(-1 + 2 * i / nu, j / nv)
            uvmap[grid[j][i]] = (0.5 + p.x * 2.2, 0.5 + (p.z - 1.243) * 2.2)
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for l in f.loops:
                l[uv_layer].uv = uvmap[l.vert]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cloth = finish(bm, "Bandana_Front", M["bandana"], bind="chest")
    sol = cloth.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.012
    sol.offset = 0.0

    # knot + two cloth tails at the back-left
    ellipsoid("Bandana_Knot", M["bandana_solid"], (0.085, 0.155, 1.385), (0.04, 0.035, 0.035), bind="chest")
    lock("Bandana_TailA", M["bandana_ring"], (0.09, 0.165, 1.375), (0.13, 0.20, 1.34), (0.155, 0.21, 1.27), (0.16, 0.19, 1.20),
         0.04, 0.022, wide_u=0.35, thin_v=1.0, twist=0.4, rings=8, sides=8, bind="chest")
    lock("Bandana_TailB", M["bandana_ring"], (0.08, 0.168, 1.37), (0.10, 0.205, 1.33), (0.11, 0.215, 1.27), (0.10, 0.20, 1.215),
         0.036, 0.02, wide_u=0.35, thin_v=1.0, twist=-0.3, rings=8, sides=8, bind="chest")


# ---------------------------------------------------------------------------
# head: skull, face feathers, hair, headband, eyes, glasses, bill
# ---------------------------------------------------------------------------
def build_head(M):
    hc = Vector((0.0, -0.01, 1.72))
    skull = ellipsoid("Head_Skull", M["white"], hc, (0.225, 0.212, 0.205), segs=48, rings=30, bind="head")
    folds(skull, 0.006, 14.0, seed=2.0)

    # ---- fluffy cheeks + feather tufts ----
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        ck = ellipsoid(f"Head_Cheek_{s}", M["white"], (side * 0.148, -0.075, 1.66), (0.118, 0.115, 0.10), segs=32, rings=20, bind="head")
        folds(ck, 0.007, 18.0, seed=3.0 + side)
        # soft cheek feathers hugging the face and curving downward
        n_f = 12
        for i in range(n_f):
            t = i / (n_f - 1)
            base = Vector((side * (0.168 + 0.05 * math.sin(t * 2.6 + 0.4)), -0.095 + 0.05 * math.sin(t * 1.4) + 0.035 * t, 1.70 - 0.10 * t))
            out = Vector((side * (0.56 + 0.2 * math.sin(t * 2.2)), -0.34 + 0.42 * t + rng.uniform(-0.08, 0.08), -0.52 - 0.3 * t)).normalized()
            L = rng.uniform(0.048, 0.078) * (0.9 + 0.25 * math.sin(t * math.pi))
            p1 = base + out * 0.016 + Vector((0, 0, 0.01))
            p2 = base + out * L * 0.6 + Vector((0, 0, 0.004))
            p3 = base + out * L + Vector((0, -0.005, -0.022 - 0.01 * t + rng.uniform(-0.008, 0.008)))
            lock(f"Head_Feather_{s}{i:02d}", M["white"], base, p1, p2, p3, rng.uniform(0.036, 0.045), 0.006,
                 wide_u=0.65, thin_v=1.0, twist=rng.uniform(-0.4, 0.4), rings=7, sides=8, bind="head")
        # small sideburn tufts behind the cheek
        for i in range(3):
            base = Vector((side * 0.19, 0.03 + i * 0.022, 1.70 - i * 0.035))
            lock(f"Head_SideTuft_{s}{i}", M["white"], base, base + Vector((side * 0.05, 0.02, 0.02)),
                 base + Vector((side * 0.085, 0.035, -0.03)), base + Vector((side * 0.095, 0.04, -0.085 - i * 0.01)),
                 0.03, 0.004, wide_u=0.55, thin_v=1.0, rings=6, sides=8, bind="head")

    # ---- eyes (behind the tinted lenses) ----
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        ex, ey, ez = side * 0.098, -0.178, 1.742
        ellipsoid(f"Eye_{s}_White", M["eye_white"], (ex, ey, ez), (0.052, 0.04, 0.052), bind="head", segs=28, rings=18)
        ellipsoid(f"Eye_{s}_Iris", M["iris"], (ex - side * 0.004, ey - 0.034, ez - 0.002), (0.03, 0.014, 0.03), bind="head", segs=24, rings=14)
        ellipsoid(f"Eye_{s}_Pupil", M["pupil"], (ex - side * 0.004, ey - 0.044, ez - 0.002), (0.016, 0.008, 0.016), bind="head", segs=20, rings=12)
        ellipsoid(f"Eye_{s}_Highlight", M["shine"], (ex - side * 0.004 - 0.008, ey - 0.05, ez + 0.009), (0.006, 0.004, 0.006), bind="head", segs=12, rings=8)

    # ---- orange knit headband (rolled cuff) ----
    band = ribbed_ring("Headband_Roll", M["band"], (0.0, 0.018, 1.835), 0.192, 0.07, ribs=52, rib_amp=0.06,
                       major_segs=260, minor_segs=14, flatten=1.0, rot=(0.20, 0.0, 0.035), scale=(1.07, 1.03, 0.88), bind="head")
    # rolled lower edge (lighter rib)
    ribbed_ring("Headband_Edge", M["band_light"], (0.0, 0.018, 1.79), 0.206, 0.03, ribs=52, rib_amp=0.075,
                major_segs=260, minor_segs=10, flatten=1.0, rot=(0.20, 0.0, 0.035), scale=(1.075, 1.035, 0.85), bind="head")
    # knot + short tails at the back-left
    ellipsoid("Headband_Knot", M["band"], (0.125, 0.19, 1.85), (0.05, 0.045, 0.055), rot=(0.2, 0, 0.5), bind="head")
    lock("Headband_TailA", M["band_light"], (0.13, 0.195, 1.84), (0.19, 0.24, 1.82), (0.235, 0.26, 1.78), (0.26, 0.25, 1.72),
         0.045, 0.018, wide_u=0.42, thin_v=1.0, twist=0.3, rings=8, sides=8, bind="head")
    lock("Headband_TailB", M["band_light"], (0.12, 0.20, 1.82), (0.16, 0.245, 1.79), (0.185, 0.255, 1.74), (0.19, 0.245, 1.69),
         0.038, 0.016, wide_u=0.42, thin_v=1.0, twist=0.2, rings=8, sides=8, bind="head")

    # ---- wild white quiff / hair locks ----
    cx, cy, cz = 0.0, 0.03, 1.905
    hair_count = 0

    def add_lock(p0, c1, c2, p3, r0, r1=0.005, wu=1.0, tv=0.62, tw=0.0):
        nonlocal hair_count
        lock(f"Hair_{hair_count:02d}", M["hair"], p0, c1, c2, p3, r0, r1, wide_u=wu, thin_v=tv, twist=tw, rings=10, sides=8, bind="head")
        hair_count += 1

    # outer crown layer
    n1 = 18
    for i in range(n1):
        ang = 2 * math.pi * i / n1 + rng.uniform(-0.12, 0.12)
        rad = 0.125 + rng.uniform(-0.02, 0.02)
        base = Vector((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.95 - 0.01, cz - 0.04 + rng.uniform(-0.012, 0.02)))
        sweep = Vector((0.55 + 0.2 * math.cos(ang) + rng.uniform(-0.15, 0.25),
                        0.08 + 0.12 * math.sin(ang) + rng.uniform(-0.12, 0.2),
                        0.92 + rng.uniform(-0.1, 0.12))).normalized()
        L = rng.uniform(0.20, 0.33)
        c1 = base + Vector((0.03 * math.cos(ang), 0.03 * math.sin(ang), 0.52 * L))
        c2 = base + sweep * L * 0.68 + Vector((0, 0, 0.20 * L))
        tip = base + sweep * L + Vector((rng.uniform(-0.02, 0.06), rng.uniform(-0.03, 0.04), rng.uniform(-0.05, 0.02)))
        add_lock(base, c1, c2, tip, rng.uniform(0.048, 0.062), tw=rng.uniform(-1.2, 1.2))
    # top / front longer swept locks
    n2 = 14
    for i in range(n2):
        ang = 2 * math.pi * i / n2 + 0.35 + rng.uniform(-0.2, 0.2)
        rad = 0.055 + rng.uniform(0, 0.035)
        base = Vector((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad - 0.015, cz + 0.015 + rng.uniform(-0.01, 0.015)))
        sweep = Vector((0.68 + rng.uniform(-0.2, 0.3), rng.uniform(-0.1, 0.22), 0.9 + rng.uniform(-0.12, 0.15))).normalized()
        L = rng.uniform(0.24, 0.37)
        c1 = base + Vector((-0.035, 0.0, 0.5 * L))
        c2 = base + sweep * 0.62 * L + Vector((0, 0, 0.22 * L))
        tip = base + sweep * L + Vector((0.05, rng.uniform(-0.03, 0.03), -0.035))
        add_lock(base, c1, c2, tip, rng.uniform(0.044, 0.058), tw=rng.uniform(-1.5, 1.5))
    # front fringe over the band (sweeping to the duck's left / viewer's right)
    fringe = [
        (-0.125, -0.135, 1.865, 0.10, -0.19, 2.03, 0.055),
        (-0.08, -0.155, 1.87, 0.15, -0.21, 2.075, 0.055),
        (-0.03, -0.17, 1.865, 0.20, -0.215, 2.10, 0.058),
        (0.025, -0.17, 1.85, 0.26, -0.20, 2.085, 0.056),
        (0.085, -0.155, 1.845, 0.31, -0.17, 2.06, 0.052),
        (0.135, -0.13, 1.84, 0.35, -0.12, 2.02, 0.05),
    ]
    for i, (bx, by, bz, tx, ty, tz, r0) in enumerate(fringe):
        base = Vector((bx, by, bz))
        tip = Vector((tx, ty, tz))
        c1 = base + Vector((-0.03, -0.035, 0.055))
        c2 = (base + tip) * 0.5 + Vector((0.0, -0.035, 0.045))
        add_lock(base, c1, c2, tip, r0, wu=1.0, tv=0.55, tw=rng.uniform(-0.8, 0.8))
    # back / nape tufts under the band
    n3 = 9
    for i in range(n3):
        t = i / (n3 - 1)
        ang = 0.35 + t * 2.4  # around the back
        px = math.cos(ang) * 0.17
        py = 0.055 + math.sin(ang) * 0.155
        base = Vector((px, py, 1.77 + rng.uniform(-0.015, 0.02)))
        out = Vector((px * 2.2, py * 1.6, -0.35)).normalized()
        L = rng.uniform(0.085, 0.135)
        c1 = base + out * 0.2 * L + Vector((0, 0, -0.01))
        c2 = base + out * 0.65 * L + Vector((0, 0, -0.015))
        tip = base + out * L + Vector((0.02, 0, -0.045))
        add_lock(base, c1, c2, tip, rng.uniform(0.036, 0.046), tw=rng.uniform(-0.6, 0.6), wu=0.85, tv=0.75)

    # ---- bill ----
    upper = ellipsoid("Bill_Upper", M["beak"], (0, -0.255, 1.678), (0.138, 0.185, 0.055), segs=44, rings=26, bind="head")
    ellipsoid("Bill_Bridge", M["beak"], (0, -0.178, 1.705), (0.078, 0.10, 0.046), segs=32, rings=20, bind="head")
    ellipsoid("Bill_TopRidge", M["beak"], (0, -0.30, 1.718), (0.055, 0.105, 0.02), segs=28, rings=16, bind="head")
    for side in (1, -1):
        ellipsoid(f"Bill_Nostril{'L' if side > 0 else 'R'}", M["nostril"], (side * 0.03, -0.215, 1.74), (0.011, 0.016, 0.007),
                  rot=(0.3, 0, side * 0.3), segs=14, rings=10, bind="head")
    # smile crease line (dark) between the bills
    ellipsoid("Mouth_Inside", M["mouth"], (0, -0.25, 1.634), (0.115, 0.15, 0.028), bind="jaw", segs=32, rings=16)
    ellipsoid("Tongue", M["tongue"], (0, -0.27, 1.63), (0.052, 0.085, 0.018), rot=(0.05, 0, 0), bind="jaw", segs=24, rings=12)
    ellipsoid("Bill_Lower", M["beak_dark"], (0, -0.238, 1.605), (0.116, 0.162, 0.042), rot=(0.07, 0, 0), segs=40, rings=24, bind="jaw")

    # ---- sunglasses ----
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        cxr, cyr, czr = side * 0.108, -0.238, 1.742
        yaw = side * 0.22
        # rim torus in the XZ plane facing -Y, rotated slightly around Z
        torus(f"Glasses_Rim_{s}", M["frame"], (cxr, cyr, czr), 0.079, 0.0175, rot=(math.pi / 2, 0, yaw),
              scale=(1.0, 1.0, 0.93), mseg=48, nseg=14, bind="head")
        # lens (amber tinted)
        ellipsoid(f"Glasses_Lens_{s}", M["lens"], (cxr + side * 0.002, cyr + 0.006, czr), (0.075, 0.012, 0.07),
                  rot=(0, 0, yaw), segs=36, rings=18, bind="head")
        # hinge blocks + temples reaching over the ears
        rounded_box(f"Glasses_Hinge_{s}", M["frame"], (cxr + side * 0.084, cyr + 0.03, czr + 0.012), (0.026, 0.03, 0.026),
                    bevel=0.008, seg=2, rot=(0, 0, yaw), bind="head")
        rod(f"Glasses_Temple_{s}", M["frame"], (cxr + side * 0.088, cyr + 0.035, czr + 0.012),
            (side * 0.224, 0.035, 1.79), 0.011, segs=12, bind="head")
        ellipsoid(f"Glasses_Tip_{s}", M["frame"], (side * 0.225, 0.05, 1.785), (0.02, 0.032, 0.016), bind="head", segs=14, rings=10)
    # bridge
    lock("Glasses_Bridge", M["frame"], (-0.036, -0.268, 1.752), (-0.012, -0.276, 1.768), (0.012, -0.276, 1.768),
         (0.036, -0.268, 1.752), 0.011, 0.011, rings=8, sides=10, bind="head")


# ---------------------------------------------------------------------------
# preview setup (camera, lights, world) in its own collection
# ---------------------------------------------------------------------------
def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def setup_preview():
    global PREVIEW
    PREVIEW = new_collection("Preview")
    sc = bpy.context.scene
    world = bpy.data.worlds.get("DuckWorld") or bpy.data.worlds.new("DuckWorld")
    sc.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    orange = col(236, 104, 26)
    bg.inputs["Color"].default_value = orange
    bg.inputs["Strength"].default_value = 1.0

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    PREVIEW.objects.link(cam)
    cam_data.lens = 62
    cam.location = Vector((1.15, -5.8, 1.18))
    look_at(cam, (0.0, 0.0, 1.08))
    sc.camera = cam

    def area(name, loc, energy, size, color, target=(0, 0, 1.15)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        PREVIEW.objects.link(lo)
        lo.location = loc
        look_at(lo, target)
        return lo

    area("Key", (-2.8, -3.8, 3.8), 380, 3.0, (1.0, 0.96, 0.9))
    area("Fill", (3.4, -2.8, 1.7), 110, 2.6, (0.85, 0.92, 1.0))
    area("Rim", (1.3, 3.3, 3.2), 260, 2.4, (1.0, 0.88, 0.72))
    area("Top", (0.0, 0.0, 4.4), 75, 3.0, (1.0, 1.0, 1.0))

    gm = bpy.data.materials.get("Preview_Ground") or bpy.data.materials.new("Preview_Ground")
    if not gm.get("duck_ground"):
        gm.use_nodes = True
        nt = gm.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        g_out = nt.nodes.new("ShaderNodeOutputMaterial")
        g_em = nt.nodes.new("ShaderNodeEmission")
        g_em.inputs["Color"].default_value = orange
        g_em.inputs["Strength"].default_value = 1.0
        nt.links.new(g_em.outputs[0], g_out.inputs[0])
        gm["duck_ground"] = 1
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=40.0)
    finish(bm, "PreviewGround", gm, loc=(0, 0, 0.0), coll=PREVIEW)

    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x = 900
    sc.render.resolution_y = 1100
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    try:
        sc.eevee.taa_render_samples = 32
        sc.eevee.use_raytracing = True
    except Exception:
        pass
    return cam


def render_preview(name, cam_loc=None, target=(0, 0, 1.08), lens=None):
    import os
    import tempfile

    sc = bpy.context.scene
    cam = sc.camera
    old_loc, old_rot, old_lens = cam.location.copy(), cam.rotation_euler.copy(), cam.data.lens
    if cam_loc is not None:
        cam.location = Vector(cam_loc)
        look_at(cam, target)
    if lens is not None:
        cam.data.lens = lens
    out_dir = os.path.join(tempfile.gettempdir(), "duck_renders")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{name}.png")
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    cam.location, cam.rotation_euler, cam.data.lens = old_loc, old_rot, old_lens
    return path


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def build_all(with_preview=True):
    global COLL
    reset_scene()
    COLL = new_collection("Duck")
    M = make_materials()
    build_pelvis(M)
    for side in (1, -1):
        build_sneaker(M, side)
        build_leg(M, side)
    build_hoodie(M)
    build_neck_bandana(M)
    build_head(M)
    if with_preview:
        setup_preview()
    verts = sum(len(o.data.vertices) for o in COLL.objects if o.type == "MESH")
    faces = sum(len(o.data.polygons) for o in COLL.objects if o.type == "MESH")
    missing = [o.name for o in COLL.objects if o.type == "MESH" and not o.get("bind")]
    return {"objects": len(COLL.objects), "verts": verts, "faces": faces, "missing_bind": missing[:10]}


RESULT = build_all(with_preview=True)
