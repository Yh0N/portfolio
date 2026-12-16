# -*- coding: utf-8 -*-
"""Rig + rigid skin binding for the realistic Streetwear Duck v3. Run after real_build.py."""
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

    B("root", (0, 0, 0), (0, 0, 0.2))
    B("hips", (0, 0.0, 0.82), (0, 0.0, 0.96), "root")
    B("spine", (0, 0.0, 0.96), (0, 0.0, 1.16), "hips", True)
    B("chest", (0, 0.0, 1.16), (0, 0.0, 1.34), "spine", True)
    B("neck", (0, 0.0, 1.34), (0, 0.0, 1.56), "chest", True)
    B("head", (0, 0.0, 1.56), (0, 0.0, 1.92), "neck", True)
    B("jaw", (0, -0.17, 1.645), (0, -0.44, 1.60), "head")
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        B(f"upper_arm.{s}", (side * 0.245, 0.0, 1.275), (side * 0.335, -0.025, 1.03), "chest")
        B(f"forearm.{s}", (side * 0.335, -0.025, 1.03), (side * 0.225, -0.165, 0.95), f"upper_arm.{s}", True)
        B(f"hand.{s}", (side * 0.225, -0.165, 0.95), (side * 0.165, -0.24, 0.94), f"forearm.{s}", True)
        B(f"thigh.{s}", (side * 0.15, 0.004, 0.82), (side * 0.15, 0.004, 0.50), "hips")
        B(f"shin.{s}", (side * 0.15, 0.004, 0.50), (side * 0.15, 0.0, 0.215), f"thigh.{s}", True)
        B(f"foot.{s}", (side * 0.15, 0.0, 0.215), (side * 0.15, -0.2, 0.05), f"shin.{s}", True)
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


if "Duck_Rig" in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects["Duck_Rig"], do_unlink=True)
RIG = build_rig()
BOUND, MISSING = bind_parts(RIG)
RESULT = {"bound": BOUND, "missing": MISSING, "bones": len(RIG.data.bones)}
