# -*- coding: utf-8 -*-
"""Streetwear Duck v2 - modeled live inside Blender 4.5 via the Duck Bridge socket.
Character faces -Y, Z up. Height ~2.1 units.
"""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

random.seed(7)

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col(r, g, b):
    return (lin(r), lin(g), lin(b), 1.0)


def reset_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for store in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures, bpy.data.cameras,
                  bpy.data.lights, bpy.data.materials, bpy.data.actions, bpy.data.images):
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
    bpy.context.scene.frame_set(1)


COLL = None
PREVIEW = None


def new_collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def mat(name, rgba, rough=0.5, metal=0.0, coat=0.0, sheen=0.0, spec=0.5, emit=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        b = m.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is None:
            out = m.node_tree.nodes.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Base Color"].default_value = rgba
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for key, val in (("Coat Weight", coat), ("Sheen Weight", sheen), ("Specular IOR Level", spec),
                     ("Emission Strength", emit)):
        if key in b.inputs:
            b.inputs[key].default_value = val
    m.diffuse_color = rgba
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
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    return finish(bm, name, material, loc=center, rot=rot, scale=radii, bind=bind)


def ellipsoid_between(name, material, p1, p2, rx, ry, extra=0.0, bind=None, segs=28, rings=18):
    p1 = Vector(p1)
    p2 = Vector(p2)
    d = p2 - p1
    length = d.length
    q = d.normalized().to_track_quat("Z", "Y")
    center = (p1 + p2) / 2
    return ellipsoid(name, material, center, (rx, ry, length / 2 + extra), rot=q.to_euler(), segs=segs, rings=rings, bind=bind)


def rounded_box(name, material, center, size, bevel=0.03, seg=3, rot=(0, 0, 0), bind=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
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
                          radius2=radius if radius2 is None else radius2, depth=length)
    return finish(bm, name, material, loc=(p1 + p2) / 2, rot=q.to_euler(), bind=bind)


def torus(name, material, center, major, minor, rot=(0, 0, 0), scale=(1, 1, 1), mseg=44, nseg=16, bind=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=mseg,
                                     minor_segments=nseg, location=center, rotation=rot)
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


def loft(name, material, profile, sides=36, bind=None, smooth=True):
    """profile: list of (z, rx, ry) rings, bottom to top. Closed caps."""
    bm = bmesh.new()
    rings = []
    for z, rx, ry in profile:
        ring = [bm.verts.new((rx * math.cos(2 * math.pi * k / sides), ry * math.sin(2 * math.pi * k / sides), z))
                for k in range(sides)]
        rings.append(ring)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    # caps
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bm, name, material, bind=bind, smooth=smooth)


def horn(name, material, p0, p1, p2, r0, r1=0.012, rings=8, sides=10, bind=None, flat=1.0):
    """Curved tapered tuft following a quadratic bezier p0 -> p1 -> p2."""
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    bm = bmesh.new()
    ring_verts = []
    prev_c = None
    prev_tan = None
    for i in range(rings + 1):
        t = i / rings
        c = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
        tan = (2 * (1 - t) * (p1 - p0) + 2 * t * (p2 - p1)).normalized()
        if prev_tan is None:
            ref = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
            u = tan.cross(ref).normalized()
        else:
            u = prev_tan.rotation_difference(tan) @ u if False else u
            # parallel-ish transport: project previous u onto plane ⟂ tan
            u = (u - tan * u.dot(tan))
            if u.length < 1e-4:
                u = tan.cross(Vector((1, 0, 0))).normalized()
            u.normalize()
        v = tan.cross(u).normalized()
        r = r0 * (1 - t) + r1 * t
        verts = [bm.verts.new(c + (u * math.cos(a) + v * math.sin(a) * flat) * r)
                 for a in [2 * math.pi * k / sides for k in range(sides)]]
        ring_verts.append(verts)
        prev_c, prev_tan = c, tan
    for i in range(rings):
        for k in range(sides):
            bm.faces.new((ring_verts[i][k], ring_verts[i][(k + 1) % sides],
                          ring_verts[i + 1][(k + 1) % sides], ring_verts[i + 1][k]))
    bm.faces.new(list(reversed(ring_verts[0])))
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(bm, name, material, bind=bind, smooth=True)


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
    if bind:
        ob["bind"] = bind
    return ob


# ----------------------------------------------------------------------------
# palette
# ----------------------------------------------------------------------------
def make_materials():
    M = {}
    M["white"] = mat("Duck_Feathers_White", col(244, 241, 234), rough=0.62, sheen=0.15)
    M["hair"] = mat("Duck_Hair_White", col(250, 248, 242), rough=0.5, sheen=0.1)
    M["hoodie"] = mat("Hoodie_Orange", col(228, 76, 12), rough=0.82, sheen=0.2)
    M["hoodie_dark"] = mat("Hoodie_Orange_Rib", col(192, 58, 8), rough=0.86, sheen=0.18)
    M["beanie"] = mat("Beanie_Orange", col(238, 118, 24), rough=0.78, sheen=0.15)
    M["beanie_cuff"] = mat("Beanie_Cuff_Orange", col(246, 142, 42), rough=0.8, sheen=0.15)
    M["beak"] = mat("Beak_Orange", col(252, 146, 30), rough=0.3, coat=0.3)
    M["beak_dark"] = mat("Beak_Lower_Orange", col(226, 104, 18), rough=0.36, coat=0.25)
    M["mouth"] = mat("Mouth_Dark", col(70, 32, 12), rough=0.6)
    M["cargo"] = mat("Cargo_Black", col(38, 38, 44), rough=0.86, sheen=0.1)
    M["cargo_dark"] = mat("Cargo_Black_Rib", col(27, 27, 32), rough=0.82)
    M["bandana"] = mat("Bandana_Black", col(24, 24, 28), rough=0.72, sheen=0.08)
    M["print"] = mat("Bandana_Print_White", col(236, 232, 224), rough=0.7)
    M["frame"] = mat("Glasses_Frame_Orange", col(246, 128, 22), rough=0.28, coat=0.35)
    M["lens"] = mat("Glasses_Lens_Dark", col(26, 19, 14), rough=0.08, coat=0.6, spec=0.9)
    M["shine"] = mat("Lens_Shine", col(255, 236, 205), rough=0.2, emit=0.4)
    M["shoe_orange"] = mat("Sneaker_Orange", col(240, 112, 24), rough=0.45, coat=0.15)
    M["shoe_white"] = mat("Sneaker_White", col(246, 243, 236), rough=0.5)
    M["sole"] = mat("Sneaker_Sole_Cream", col(236, 229, 214), rough=0.6)
    M["laces"] = mat("Sneaker_Laces_Black", col(28, 28, 32), rough=0.6)
    M["text"] = mat("Text_Navy", col(28, 38, 66), rough=0.75)
    return M


# ----------------------------------------------------------------------------
# model
# ----------------------------------------------------------------------------
def build_sneaker(M, side):
    x = 0.17 * side
    s = "L" if side > 0 else "R"
    bone = f"foot.{s}"
    # sole
    rounded_box(f"Sneaker_{s}_Sole", M["sole"], (x, -0.055, 0.035), (0.205, 0.43, 0.07), bevel=0.032, seg=4, bind=bone)
    # thin orange midsole line
    rounded_box(f"Sneaker_{s}_MidsoleLine", M["shoe_orange"], (x, -0.055, 0.066), (0.198, 0.415, 0.022), bevel=0.01, seg=2, bind=bone)
    # upper
    ellipsoid(f"Sneaker_{s}_Upper", M["shoe_orange"], (x, -0.035, 0.118), (0.09, 0.19, 0.085), bind=bone)
    # toe cap
    ellipsoid(f"Sneaker_{s}_Toe", M["shoe_white"], (x, -0.175, 0.102), (0.088, 0.088, 0.065), bind=bone)
    # heel counter
    ellipsoid(f"Sneaker_{s}_Heel", M["shoe_white"], (x, 0.105, 0.125), (0.085, 0.075, 0.08), bind=bone)
    # side panel (white) + orange swoosh-ish streak
    for sx in (-1, 1):
        ellipsoid(f"Sneaker_{s}_Side{'A' if sx > 0 else 'B'}", M["shoe_white"],
                  (x + sx * 0.074, -0.03, 0.118), (0.022, 0.125, 0.05), bind=bone)
        ellipsoid(f"Sneaker_{s}_SideStripe{'A' if sx > 0 else 'B'}", M["shoe_orange"],
                  (x + sx * 0.086, -0.045, 0.112), (0.014, 0.095, 0.022), rot=(0.08, 0, 0), bind=bone)
    # collar & tongue
    ellipsoid(f"Sneaker_{s}_Collar", M["shoe_orange"], (x, 0.055, 0.185), (0.077, 0.088, 0.07), bind=bone)
    ellipsoid(f"Sneaker_{s}_Tongue", M["shoe_white"], (x, -0.085, 0.195), (0.045, 0.06, 0.05),
              rot=(0.5, 0, 0), bind=bone)
    # laces
    for i in range(4):
        yy = -0.155 + i * 0.036
        zz = 0.158 + i * 0.013
        rod(f"Sneaker_{s}_Lace{i}", M["laces"], (x - 0.052, yy, zz), (x + 0.052, yy - 0.012, zz), 0.0105, segs=10, bind=bone)


def build_leg(M, side):
    x = 0.17 * side
    s = "L" if side > 0 else "R"
    # thigh (baggy)
    ellipsoid(f"Pants_{s}_Thigh", M["cargo"], (x, 0.005, 0.57), (0.172, 0.18, 0.22), bind=f"thigh.{s}")
    # shin
    rod(f"Pants_{s}_Shin", M["cargo"], (x, 0.0, 0.185), (x, 0.005, 0.47), 0.15, radius2=0.168, segs=28, bind=f"shin.{s}")
    # knee bunch fold
    ellipsoid(f"Pants_{s}_KneeFold", M["cargo"], (x, 0.005, 0.455), (0.175, 0.18, 0.075), bind=f"shin.{s}")
    # ankle cuff
    rod(f"Pants_{s}_Cuff", M["cargo_dark"], (x, 0.0, 0.20), (x, 0.0, 0.26), 0.148, radius2=0.156, segs=28, bind=f"shin.{s}")
    # cargo pocket + flap on outer side
    ellipsoid(f"Pants_{s}_Pocket", M["cargo_dark"], (x + side * 0.175, 0.015, 0.485), (0.055, 0.10, 0.10), bind=f"thigh.{s}")
    rounded_box(f"Pants_{s}_PocketFlap", M["cargo_dark"], (x + side * 0.18, 0.015, 0.565), (0.055, 0.2, 0.06),
                bevel=0.025, seg=3, bind=f"thigh.{s}")
    # strap detail
    rounded_box(f"Pants_{s}_PocketBuckle", M["laces"], (x + side * 0.212, 0.015, 0.55), (0.02, 0.05, 0.035),
                bevel=0.008, seg=2, bind=f"thigh.{s}")


def build_pelvis(M):
    rounded_box("Pants_Pelvis", M["cargo"], (0, 0.0, 0.72), (0.40, 0.30, 0.24), bevel=0.09, seg=4, bind="hips")


HOODIE_PROFILE = [
    (0.685, 0.20, 0.185),
    (0.705, 0.30, 0.27),
    (0.74, 0.335, 0.30),
    (0.80, 0.352, 0.318),
    (0.88, 0.358, 0.325),
    (0.96, 0.352, 0.318),
    (1.04, 0.338, 0.30),
    (1.11, 0.312, 0.272),
    (1.17, 0.272, 0.235),
    (1.215, 0.215, 0.19),
    (1.245, 0.155, 0.145),
    (1.26, 0.11, 0.105),
]


def torso_radius(z):
    prof = HOODIE_PROFILE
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


def build_hoodie(M):
    # tailored torso
    loft("Hoodie_Torso", M["hoodie"], HOODIE_PROFILE, sides=44, bind="spine")

    # ribbed hem
    torus("Hoodie_Hem", M["hoodie_dark"], (0, 0.0, 0.708), 0.292, 0.062, scale=(1.13, 1.02, 0.9), bind="spine")
    # kangaroo pocket
    rounded_box("Hoodie_Pocket", M["hoodie_dark"], (0, -0.30, 0.855), (0.34, 0.075, 0.165), bevel=0.05, seg=5,
                rot=(-0.06, 0, 0), bind="spine")
    # pocket welt openings (darker slanted rods)
    for sx in (-1, 1):
        rod(f"Hoodie_PocketWelt_{'L' if sx > 0 else 'R'}", M["hoodie_dark"],
            (sx * 0.135, -0.325, 0.925), (sx * 0.175, -0.315, 0.80), 0.014, segs=10, bind="spine")

    # "1934" on chest
    add_text("Hoodie_Text_1934", "1934", 0.096, 0.01, M["text"], (-0.165, torso_front_y(-0.165, 1.05, 0.026), 1.05),
             (math.pi / 2, 0.0, -0.24), bind="spine")

    # hood behind neck
    ellipsoid("Hoodie_Hood", M["hoodie_dark"], (0, 0.155, 1.195), (0.255, 0.17, 0.135), rot=(0.35, 0, 0), bind="chest")
    torus("Hoodie_HoodRim", M["hoodie"], (0, 0.005, 1.225), 0.165, 0.058, rot=(0.12, 0, 0), scale=(1.2, 1.12, 0.9),
          bind="chest")

    # sleeves
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        shoulder = Vector((side * 0.31, 0.0, 1.095))
        elbow = Vector((side * 0.455, -0.035, 0.89))
        wrist = Vector((side * 0.385, -0.195, 0.79))
        ellipsoid_between(f"Sleeve_{s}_Upper", M["hoodie"], shoulder, elbow, 0.102, 0.102, extra=0.05, bind=f"upper_arm.{s}")
        ellipsoid_between(f"Sleeve_{s}_Fore", M["hoodie"], elbow, wrist, 0.09, 0.09, extra=0.04, bind=f"forearm.{s}")
        # cuff
        d = (wrist - elbow).normalized()
        rod(f"Sleeve_{s}_Cuff", M["hoodie_dark"], wrist - d * 0.055, wrist + d * 0.015, 0.086, radius2=0.08, segs=20,
            bind=f"forearm.{s}")
        # hand (white mitten)
        hand_c = wrist + d * 0.075 + Vector((0, -0.01, -0.02))
        ellipsoid(f"Hand_{s}", M["white"], hand_c, (0.074, 0.092, 0.068), rot=(0.5, side * -0.2, 0), bind=f"hand.{s}")
        ellipsoid(f"Hand_{s}_Thumb", M["white"], hand_c + Vector((-side * 0.05, -0.035, 0.022)), (0.034, 0.05, 0.036),
                  rot=(0.4, 0, 0), bind=f"hand.{s}")


def build_neck_bandana(M):
    rod("Neck", M["white"], (0, 0.0, 1.20), (0, 0.0, 1.40), 0.105, radius2=0.098, segs=28, bind="neck")
    # bandana ring around neck
    torus("Bandana_Ring", M["bandana"], (0, -0.005, 1.248), 0.148, 0.052, rot=(0.10, 0, 0), scale=(1.2, 1.14, 0.95),
          bind="chest")
    # front triangle cloth following the chest curve
    def bpt(u, v):
        half_w = 0.168 * (1 - v) + 0.008
        x = u * half_w
        z = 1.235 - v * 0.215
        y = torso_front_y(x, z, 0.024 + 0.012 * math.sin(v * math.pi))
        return Vector((x, y, z))

    nu, nv = 12, 14
    bm = bmesh.new()
    grid = []
    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu + 1):
            u = -1 + 2 * i / nu
            row.append(bm.verts.new(bpt(u, v)))
        grid.append(row)
    for j in range(nv):
        for i in range(nu):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cloth = finish(bm, "Bandana_Front", M["bandana"], bind="chest")
    sol = cloth.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.016
    sol.offset = 0.0

    # white paisley ornaments on the cloth
    def orn(name, u, v, size, rot_z=0.0, elong=1.6):
        p = bpt(u, v) + Vector((0, -0.022, 0))
        ellipsoid(name, M["print"], p, (size * 0.62, 0.012, size * elong), rot=(0, rot_z, 0), segs=16, rings=10, bind="chest")

    orn("Bandana_Orn_Center", 0.0, 0.40, 0.032, 0.0, 1.9)
    orn("Bandana_Orn_L1", -0.52, 0.26, 0.024, -0.5, 1.7)
    orn("Bandana_Orn_R1", 0.52, 0.26, 0.024, 0.5, 1.7)
    orn("Bandana_Orn_L2", -0.62, 0.62, 0.017, -0.6, 1.6)
    orn("Bandana_Orn_R2", 0.62, 0.62, 0.017, 0.6, 1.6)
    orn("Bandana_Orn_Top", 0.0, 0.14, 0.018, 0.0, 1.4)
    for i, (u, v) in enumerate([(-0.32, 0.45), (0.32, 0.45), (-0.3, 0.78), (0.3, 0.78), (-0.12, 0.62), (0.12, 0.62)]):
        p = bpt(u, v) + Vector((0, -0.022, 0))
        ellipsoid(f"Bandana_Dot_{i}", M["print"], p, (0.009, 0.008, 0.011), segs=12, rings=8, bind="chest")
    # knot bump at back
    ellipsoid("Bandana_Knot", M["bandana"], (0, 0.185, 1.24), (0.06, 0.05, 0.05), bind="chest")


def build_head(M):
    hc = Vector((0, -0.005, 1.60))
    ellipsoid("Head_Mesh", M["white"], hc, (0.288, 0.272, 0.27), segs=40, rings=26, bind="head")
    # fluffy cheeks
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        ellipsoid(f"Head_Cheek_{s}", M["white"], (side * 0.19, -0.09, 1.525), (0.135, 0.135, 0.115), segs=28, rings=18, bind="head")
        # soft cheek feather tufts (curve down and out)
        horn(f"Head_CheekTuft_{s}0", M["white"], (side * 0.235, -0.065, 1.548), (side * 0.33, -0.052, 1.53),
             (side * 0.385, -0.032, 1.468), 0.048, 0.008, rings=6, sides=10, bind="head")
        horn(f"Head_CheekTuft_{s}1", M["white"], (side * 0.22, -0.07, 1.498), (side * 0.30, -0.058, 1.47),
             (side * 0.345, -0.04, 1.408), 0.042, 0.008, rings=6, sides=10, bind="head")

    # ---- beanie ----
    ellipsoid("Beanie_Cap", M["beanie"], (0, 0.02, 1.765), (0.295, 0.286, 0.245), segs=40, rings=24, bind="head")
    torus("Beanie_Cuff", M["beanie_cuff"], (0, 0.012, 1.752), 0.258, 0.06, scale=(1.03, 1.0, 0.82), bind="head")

    # ---- hair: windswept white quiff bursting from the top of the beanie ----
    crown = Vector((0.0, 0.035, 1.955))
    tufts = []
    n = 15
    for i in range(n):
        ang = 2 * math.pi * i / n + 0.15
        rad_x = 0.15 + 0.022 * math.sin(i * 1.9)
        rad_y = 0.135 + 0.02 * math.cos(i * 1.3)
        base = crown + Vector((math.cos(ang) * rad_x, math.sin(ang) * rad_y, -0.035 + 0.025 * math.sin(i * 2.1)))
        sweep = Vector((0.62 + 0.22 * math.cos(ang), 0.16 + 0.1 * math.sin(ang), 0.98 + 0.14 * math.sin(i * 1.7)))
        sweep.normalize()
        L = 0.25 + 0.075 * math.sin(i * 2.4 + 0.6) + 0.03 * math.cos(ang)
        mid = base + Vector((0.22 * sweep.x * L, 0.22 * sweep.y * L, 0.62 * L))
        tip = base + sweep * L
        r0 = 0.07 + 0.018 * math.sin(i * 1.1 + 0.4)
        tufts.append((base, mid, tip, r0))
    # front quiff sweeping to the duck's left (viewer right)
    tufts += [
        (Vector((0.02, -0.12, 1.935)), Vector((0.07, -0.19, 2.02)), Vector((0.20, -0.20, 2.115)), 0.066),
        (Vector((-0.07, -0.11, 1.93)), Vector((0.0, -0.19, 2.01)), Vector((0.11, -0.235, 2.095)), 0.06),
        (Vector((0.13, -0.07, 1.925)), Vector((0.20, -0.115, 2.0)), Vector((0.335, -0.095, 2.065)), 0.058),
        (Vector((-0.14, -0.05, 1.93)), Vector((-0.055, -0.085, 2.015)), Vector((0.10, -0.105, 2.095)), 0.058),
        (Vector((0.0, 0.17, 1.93)), Vector((0.08, 0.255, 2.0)), Vector((0.245, 0.335, 2.045)), 0.064),
    ]
    for i, (b, m, t, r) in enumerate(tufts):
        horn(f"Hair_Tuft_{i:02d}", M["hair"], b, m, t, r, 0.009, rings=8, sides=10, bind="head")
    # sideburns under the beanie
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        horn(f"Hair_Sideburn_{s}", M["hair"], (side * 0.262, -0.02, 1.70), (side * 0.30, -0.015, 1.665),
             (side * 0.318, 0.0, 1.615), 0.038, 0.008, rings=6, sides=10, bind="head")

    # ---- beak ----
    ellipsoid("Beak_Upper", M["beak"], (0, -0.335, 1.515), (0.185, 0.22, 0.068), segs=40, rings=24, bind="head")
    ellipsoid("Beak_Bridge", M["beak"], (0, -0.25, 1.55), (0.095, 0.115, 0.055), bind="head")
    # upper bill highlight ridge
    ellipsoid("Beak_TopRidge", M["beak"], (0, -0.395, 1.556), (0.06, 0.115, 0.022), bind="head")
    ellipsoid("Mouth_Inside", M["mouth"], (0, -0.33, 1.46), (0.145, 0.165, 0.028), bind="jaw")
    ellipsoid("Beak_Lower", M["beak_dark"], (0, -0.315, 1.432), (0.15, 0.19, 0.048), rot=(0.05, 0, 0), bind="jaw")

    # ---- sunglasses ----
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        cx, cy, cz = side * 0.122, -0.268, 1.618
        yaw = side * 0.2
        torus(f"Glasses_Rim_{s}", M["frame"], (cx, cy, cz), 0.083, 0.02, rot=(math.pi / 2, 0, yaw),
              scale=(1.0, 1.0, 0.92), mseg=40, nseg=14, bind="head")
        ellipsoid(f"Glasses_Lens_{s}", M["lens"], (cx + side * 0.002, cy + 0.008, cz), (0.078, 0.013, 0.074),
                  rot=(0, 0, yaw), segs=32, rings=16, bind="head")
        # lens glint
        ellipsoid(f"Glasses_Glint_{s}", M["shine"], (cx - 0.028, cy - 0.02, cz + 0.028), (0.02, 0.007, 0.011),
                  rot=(0, 0.6, yaw), segs=14, rings=8, bind="head")
        # temple arms
        rod(f"Glasses_Temple_{s}", M["frame"], (cx + side * 0.078, cy + 0.03, cz + 0.01),
            (side * 0.283, 0.035, 1.655), 0.013, segs=12, bind="head")
    rod("Glasses_Bridge", M["frame"], (-0.045, -0.285, 1.632), (0.045, -0.285, 1.632), 0.014, segs=12, bind="head")


# ----------------------------------------------------------------------------
# preview (camera, lights, world) in its own collection
# ----------------------------------------------------------------------------
def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def setup_preview():
    global PREVIEW
    PREVIEW = new_collection("Preview")
    sc = bpy.context.scene
    # world: warm orange backdrop (like the reference art)
    world = bpy.data.worlds.get("DuckWorld") or bpy.data.worlds.new("DuckWorld")
    sc.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    bg.inputs["Color"].default_value = col(236, 104, 26)
    bg.inputs["Strength"].default_value = 1.0

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    PREVIEW.objects.link(cam)
    cam_data.lens = 62
    cam.location = Vector((0.95, -5.2, 1.12))
    look_at(cam, (0.0, 0.0, 1.02))
    sc.camera = cam

    def area(name, loc, energy, size, color, target=(0, 0, 1.1)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        PREVIEW.objects.link(lo)
        lo.location = loc
        look_at(lo, target)
        return lo

    area("Key", (-2.6, -3.6, 3.6), 340, 3.0, (1.0, 0.96, 0.9))
    area("Fill", (3.2, -2.6, 1.6), 95, 2.6, (0.85, 0.92, 1.0))
    area("Rim", (1.2, 3.2, 3.0), 230, 2.4, (1.0, 0.88, 0.72))
    area("Top", (0.0, 0.0, 4.2), 70, 3.0, (1.0, 1.0, 1.0))

    # seamless studio backdrop: pure emission orange floor matches the world color exactly
    gm = bpy.data.materials.new("Preview_Ground")
    gm.use_nodes = True
    nt = gm.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    g_out = nt.nodes.new("ShaderNodeOutputMaterial")
    g_em = nt.nodes.new("ShaderNodeEmission")
    orange = col(236, 104, 26)
    g_em.inputs["Color"].default_value = orange
    g_em.inputs["Strength"].default_value = 1.0
    nt.links.new(g_em.outputs[0], g_out.inputs[0])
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
    except Exception:
        pass
    return cam


def render_preview(name, cam_loc=None, target=(0, 0, 1.02), lens=None):
    sc = bpy.context.scene
    cam = sc.camera
    old_loc, old_rot, old_lens = cam.location.copy(), cam.rotation_euler.copy(), cam.data.lens
    if cam_loc is not None:
        cam.location = Vector(cam_loc)
        look_at(cam, target)
    if lens is not None:
        cam.data.lens = lens
    import os
    import tempfile

    out_dir = os.path.join(tempfile.gettempdir(), "duck_renders")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{name}.png")
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    cam.location, cam.rotation_euler, cam.data.lens = old_loc, old_rot, old_lens
    return path


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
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
    # origin: duck feet at z=0
    if with_preview:
        setup_preview()
    verts = sum(len(o.data.vertices) for o in COLL.objects if o.type == "MESH")
    faces = sum(len(o.data.polygons) for o in COLL.objects if o.type == "MESH")
    return {"objects": len(COLL.objects), "verts": verts, "faces": faces}


RESULT = build_all(with_preview=True)
