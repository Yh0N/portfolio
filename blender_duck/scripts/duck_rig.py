# -*- coding: utf-8 -*-
"""Armature, rigid skin binding, gaze controls (drivers) and collection layout."""
import bpy
from mathutils import Vector

from duck_config import GAZE_PITCH_RANGE, GAZE_YAW_RANGE

BONES = [
    # name, head, tail, parent, connected
    ("root", (0, 0, 0), (0, 0, 0.2), None, False),
    ("hips", (0, 0.0, 0.82), (0, 0.0, 0.96), "root", False),
    ("spine", (0, 0.0, 0.96), (0, 0.0, 1.16), "hips", True),
    ("chest", (0, 0.0, 1.16), (0, 0.0, 1.34), "spine", True),
    ("neck", (0, 0.0, 1.34), (0, 0.0, 1.55), "chest", True),
    ("gaze_ctrl", (0, 0.0, 1.55), (0, 0.0, 1.62), "neck", True),
    ("head", (0, 0.0, 1.62), (0, 0.0, 1.92), "gaze_ctrl", True),
    ("jaw", (0, -0.17, 1.645), (0, -0.44, 1.60), "head", False),
    ("eye.L", (0.098, -0.178, 1.742), (0.098, -0.30, 1.742), "head", False),
    ("eye.R", (-0.098, -0.178, 1.742), (-0.098, -0.30, 1.742), "head", False),
]
for _side in (1, -1):
    _s = "L" if _side > 0 else "R"
    BONES += [
        (f"upper_arm.{_s}", (_side * 0.245, 0.0, 1.275), (_side * 0.345, -0.025, 1.03), "chest", False),
        (f"forearm.{_s}", (_side * 0.345, -0.025, 1.03), (_side * 0.228, -0.165, 0.95), f"upper_arm.{_s}", True),
        (f"hand.{_s}", (_side * 0.228, -0.165, 0.95), (_side * 0.168, -0.24, 0.94), f"forearm.{_s}", True),
        (f"thigh.{_s}", (_side * 0.15, 0.004, 0.82), (_side * 0.15, 0.004, 0.50), "hips", False),
        (f"shin.{_s}", (_side * 0.15, 0.004, 0.50), (_side * 0.15, 0.0, 0.215), f"thigh.{_s}", True),
        (f"foot.{_s}", (_side * 0.15, 0.0, 0.215), (_side * 0.15, -0.2, 0.05), f"shin.{_s}", True),
    ]


def build_rig(coll):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
    rig = bpy.context.active_object
    rig.name = "Duck_Rig"
    rig.data.name = "Duck_RigData"
    for c in list(rig.users_collection):
        c.objects.unlink(rig)
    coll.objects.link(rig)
    eb = rig.data.edit_bones
    for b in list(eb):
        eb.remove(b)
    for name, head, tail, parent, connect in BONES:
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    rig.pose.bones["gaze_ctrl"].rotation_mode = "XYZ"
    rig.show_in_front = True
    rig.data.display_type = "STICK"
    return rig


def add_gaze_controls(rig):
    """Custom properties on the rig + drivers on the gaze control bone.

    rig["gaze_yaw"]   : -1 .. +1  (-1 = mira a la derecha del pato, +1 = a su izquierda)
    rig["gaze_pitch"] : -1 .. +1  (-1 = mira abajo, +1 = mira arriba)
    """
    rig["gaze_yaw"] = 0.0
    rig["gaze_pitch"] = 0.0
    try:
        rig.id_properties_ui("gaze_yaw").update(min=-1.0, max=1.0, soft_min=-1.0, soft_max=1.0,
                                                description="Giro horizontal de la mirada (-1 derecha, +1 izquierda)")
        rig.id_properties_ui("gaze_pitch").update(min=-1.0, max=1.0, soft_min=-1.0, soft_max=1.0,
                                                  description="Inclinacion vertical de la mirada (-1 abajo, +1 arriba)")
    except Exception:
        pass
    pb = rig.pose.bones["gaze_ctrl"]
    for index, prop, factor, expr in ((1, "gaze_yaw", GAZE_YAW_RANGE, "v * %.3f" % GAZE_YAW_RANGE),
                                      (0, "gaze_pitch", -GAZE_PITCH_RANGE, "v * %.3f" % (-GAZE_PITCH_RANGE))):
        for fc in list(pb.driver_add("rotation_euler", index).driver.variables):
            pass
        drv = pb.driver_add("rotation_euler", index).driver
        drv.type = "SCRIPTED"
        var = drv.variables.new()
        var.name = "v"
        var.type = "SINGLE_PROP"
        var.targets[0].id_type = "OBJECT"
        var.targets[0].id = rig
        var.targets[0].data_path = '["%s"]' % prop
        drv.expression = expr
    return rig


def bind_parts(rig, model_coll):
    bound, missing = 0, []
    for o in list(model_coll.objects):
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


def iter_collection(coll):
    for o in coll.objects:
        yield o
    for ch in coll.children:
        yield from iter_collection(ch)


CATEGORY_RULES = [
    ("Rig", ("Duck_Rig",)),
    ("Bandana", ("Bandana_",)),
    ("Jacket", ("Jacket_", "Sleeve_", "Hand_")),
    ("Pants", ("Pants_",)),
    ("Sneakers", ("Sneaker_",)),
    ("Hair_Accessories", ("Hair_", "Headband_", "Glasses_")),
    ("Head_Face", ("Head_", "Bill_", "Mouth_", "Tongue", "Eye_", "Neck")),
]


def categorize(name):
    for cat, prefixes in CATEGORY_RULES:
        if any(name == p or name.startswith(p) for p in prefixes):
            return cat
    return "Misc"


def organize_collections(model_coll, studio_coll):
    """Split the build collection into logical child collections under Duck_Character."""
    parent = bpy.data.collections.new("Duck_Character")
    bpy.context.scene.collection.children.link(parent)
    subs = {}
    for cat in ("Head_Face", "Hair_Accessories", "Jacket", "Bandana", "Pants", "Sneakers", "Rig", "Misc"):
        subs[cat] = bpy.data.collections.new(cat)
        parent.children.link(subs[cat])
    for o in list(model_coll.objects):
        cat = categorize(o.name)
        if o.name == "Duck_Rig":
            cat = "Rig"
        subs[cat].objects.link(o)
        model_coll.objects.unlink(o)
    bpy.data.collections.remove(model_coll)
    # tidy the studio collection too
    if studio_coll is not None:
        studio_coll.name = "Studio"
    return parent, subs
