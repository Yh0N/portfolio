# -*- coding: utf-8 -*-
"""Low-level helpers: colors, noise, bmesh primitive builders and cloth helpers."""
import math

import bmesh
import bpy
from mathutils import Euler, Vector
from mathutils import noise as mnoise

TARGET_COLL = None  # collection where new objects are linked


def set_collection(coll):
    global TARGET_COLL
    TARGET_COLL = coll


def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col(r, g, b):
    return (lin(r), lin(g), lin(b), 1.0)


def fbm(p, freq=1.0, seed=0.0):
    """Cheap signed fractal noise (~[-1, 1]) sampled at world position p."""
    q = Vector((p.x * freq + seed * 17.3, p.y * freq + seed * 9.1, p.z * freq + seed * 5.7))
    return (mnoise.noise(q) + 0.5 * mnoise.noise(q * 2.03) + 0.25 * mnoise.noise(q * 4.1)) / 1.75


def _link(o, coll=None):
    target = coll or TARGET_COLL
    if target is not None:
        target.objects.link(o)
    else:
        bpy.context.scene.collection.objects.link(o)


def finish(bm, name, material, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), smooth=True, bind=None, coll=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    _link(o, coll)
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
    """Curved tapered feather / hair lock / cloth ribbon along a cubic bezier with UVs."""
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
    """Closed lofted tube from a list of (z, rx, ry) rings with UVs."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = {}
    rings = []
    n = len(profile)
    for i, (z, rx, ry) in enumerate(profile):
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
    """Ribbed knit torus (hem, cuffs, headband, collars)."""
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
    _link(o)
    o.data.materials.append(material)
    for p in o.data.polygons:
        p.use_smooth = True
    if bind:
        o["bind"] = bind
    return o


def add_text(name, text, size, extrude, material, loc, rot=None, bind=None, normal=None, up=(0, 0, 1)):
    """Create a mesh text. Face -Y with rot=(pi/2,0,0), or pass a facing normal."""
    bpy.ops.object.text_add(location=loc)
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
    if normal is not None:
        n = Vector(normal).normalized()
        upv = Vector(up)
        y_axis = (upv - n * upv.dot(n)).normalized()
        x_axis = y_axis.cross(n).normalized()
        mat3 = Matrix((x_axis, y_axis, n)).transposed()
        tob.rotation_euler = mat3.to_euler()
    elif rot is not None:
        tob.rotation_euler = Euler(rot)
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.active_object
    ob.name = name
    ob.data.name = name
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    _link(ob)
    ob.data.materials.append(material)
    for p in ob.data.polygons:
        p.use_smooth = False
    if bind:
        ob["bind"] = bind
    return ob


def folds(obj, amp, freq, seed=0.0, mask=None):
    """Displace mesh vertices along world normals using fractal noise."""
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


def resample(profile, factor=3):
    out = []
    for i in range(len(profile) - 1):
        a, b = profile[i], profile[i + 1]
        for j in range(factor):
            t = j / factor
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a))))
    out.append(profile[-1])
    return out


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# Matrix is used by add_text
from mathutils import Matrix  # noqa: E402
