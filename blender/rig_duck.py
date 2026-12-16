# -*- coding: utf-8 -*-
"""Rig + bind for the Streetwear Duck v2. Run after duck_build.py."""
import bpy
from mathutils import Vector


def move_to_coll(o, coll):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    coll.objects.link(o)


def build_rig():
    coll = bpy.data.collections["Duck"]
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
    rig = bpy.context.active_object
    rig.name = "Duck_Rig"
    rig.data.name = "Duck_RigData"
    move_to_coll(rig, coll)
    eb = rig.data.edit_bones
    for b in list(eb):
        eb.remove(b)

    def B(name, head, tail, parent=None, connect=False):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        return b

    B("root", (0, 0, 0), (0, 0, 0.18))
    B("hips", (0, 0.0, 0.72), (0, 0.0, 0.86), "root")
    B("spine", (0, 0.0, 0.86), (0, 0.0, 1.06), "hips", True)
    B("chest", (0, 0.0, 1.06), (0, 0.0, 1.22), "spine", True)
    B("neck", (0, 0.0, 1.22), (0, 0.0, 1.40), "chest", True)
    B("head", (0, 0.0, 1.40), (0, 0.0, 1.78), "neck", True)
    B("jaw", (0, -0.20, 1.47), (0, -0.52, 1.44), "head")
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        B(f"upper_arm.{s}", (side * 0.31, 0, 1.095), (side * 0.455, -0.035, 0.89), "chest")
        B(f"forearm.{s}", (side * 0.455, -0.035, 0.89), (side * 0.385, -0.195, 0.79), f"upper_arm.{s}", True)
        B(f"hand.{s}", (side * 0.385, -0.195, 0.79), (side * 0.36, -0.30, 0.75), f"forearm.{s}", True)
        B(f"thigh.{s}", (side * 0.17, 0.0, 0.73), (side * 0.17, 0.0, 0.455), "hips")
        B(f"shin.{s}", (side * 0.17, 0.0, 0.455), (side * 0.17, 0.005, 0.20), f"thigh.{s}", True)
        B(f"foot.{s}", (side * 0.17, 0.005, 0.20), (side * 0.17, -0.22, 0.05), f"shin.{s}", True)
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    rig.show_in_front = True
    rig.data.display_type = "STICK"
    return rig


def bind_parts(rig):
    coll = bpy.data.collections["Duck"]
    bound, missing = 0, []
    for o in list(coll.objects):
        if o.type != "MESH":
            continue
        bone = o.get("bind")
        if not bone:
            missing.append(o.name)
            continue
        vg = o.vertex_groups.get(bone) or o.vertex_groups.new(name=bone)
        vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = rig
        o.parent = rig
        o.matrix_parent_inverse = rig.matrix_world.inverted()
        bound += 1
    return bound, missing


if "Duck_Rig" not in bpy.data.objects:
    RIG = build_rig()
else:
    RIG = bpy.data.objects["Duck_Rig"]

BOUND, MISSING = bind_parts(RIG)

AXES = {}
for bn in ("root", "hips", "spine", "head", "jaw", "upper_arm.L", "forearm.L", "hand.L", "thigh.L", "shin.L", "foot.L"):
    b = RIG.data.bones[bn]
    m = b.matrix_local
    AXES[bn] = {
        "X": [round(v, 2) for v in (m.col[0].xyz).normalized()],
        "Y": [round(v, 2) for v in (m.col[1].xyz).normalized()],
        "Z": [round(v, 2) for v in (m.col[2].xyz).normalized()],
    }
RESULT = {"bound": BOUND, "missing": MISSING, "bones": len(RIG.data.bones), "axes": AXES}
