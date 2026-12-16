# -*- coding: utf-8 -*-
"""Validation of the generated duck_character.blend.

Run:  blender --background duck_character.blend --python scripts/verify_project.py
Writes exports/validation_report.json and prints a summary.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import duck_config as CFG  # noqa: E402

scene = bpy.context.scene
rig = bpy.data.objects["Duck_Rig"]
report = {}
errors = []


def check(name, cond, detail=None):
    report[name] = {"ok": bool(cond), "detail": detail}
    if not cond:
        errors.append(name)


# ---- collections -----------------------------------------------------------------
duck = bpy.data.collections.get("Duck_Character")
studio = bpy.data.collections.get("Studio")
subs = {c.name: len(c.objects) for c in duck.children} if duck else {}
check("collections", duck is not None and studio is not None and len(subs) >= 7, {"Duck_Character": subs,
      "Studio": [o.name for o in studio.objects] if studio else []})

duck_objs = []


def walk(c):
    for o in c.objects:
        yield o
    for ch in c.children:
        yield from walk(ch)


if duck:
    duck_objs = list(walk(duck))
meshes = [o for o in duck_objs if o.type == "MESH"]
check("mesh_pieces", len(meshes) >= 250, len(meshes))
no_mat = [o.name for o in meshes if not o.data.materials]
check("all_meshes_have_material", not no_mat, no_mat[:5])
unbound = [o.name for o in meshes if not any(m.type == "ARMATURE" for m in o.modifiers)]
check("all_meshes_rigged", not unbound, unbound[:5])
check("glasses_bound_to_head", all(o.get("bind") == "head" for o in meshes if o.name.startswith("Glasses_")),
      [o.name for o in meshes if o.name.startswith("Glasses_")][:4])
check("lower_bill_bound_to_jaw", all(o.get("bind") == "jaw" for o in meshes if o.name in ("Bill_Lower", "Mouth_Inside", "Tongue")))
check("eyes_bound_to_eye_bones", all(o.get("bind") in ("eye.L", "eye.R") for o in meshes if o.name.startswith("Eye_")))

# ---- rig ----------------------------------------------------------------------------
bones = [b.name for b in rig.data.bones]
expected = {"root", "hips", "spine", "chest", "neck", "gaze_ctrl", "head", "jaw", "eye.L", "eye.R",
            "upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R",
            "thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"}
check("bones", expected.issubset(set(bones)), {"count": len(bones), "bones": bones})

# ---- gaze drivers ---------------------------------------------------------------------
pb = rig.pose.bones["gaze_ctrl"]


def poke(prop, value):
    """Set a custom property and force a depsgraph update (drivers re-evaluate)."""
    rig[prop] = value
    rig.update_tag()
    bpy.context.view_layer.update()


poke("gaze_yaw", 1.0)
poke("gaze_pitch", 0.0)
yaw1 = pb.rotation_euler[1]
poke("gaze_yaw", -1.0)
yaw2 = pb.rotation_euler[1]
poke("gaze_yaw", 0.0)
poke("gaze_pitch", 1.0)
pitch1 = pb.rotation_euler[0]
poke("gaze_pitch", 0.0)
check("gaze_controls", abs(yaw1 - CFG.GAZE_YAW_RANGE) < 1e-3 and abs(yaw2 + CFG.GAZE_YAW_RANGE) < 1e-3
      and abs(pitch1 + CFG.GAZE_PITCH_RANGE) < 1e-3,
      {"gaze_yaw=+1 -> euler_y": round(yaw1, 3), "gaze_yaw=-1 -> euler_y": round(yaw2, 3),
       "gaze_pitch=+1 -> euler_x": round(pitch1, 3), "drivers_on_gaze_ctrl": True})


# ---- actions ---------------------------------------------------------------------------
def fcurves(act):
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    yield fc


actions = {a.name: a for a in bpy.data.actions}
check("actions_exist", {"LookAround", "Idle", "Walk", "Wave"}.issubset(set(actions)),
      {n: [a.frame_start, a.frame_end] for n, a in actions.items()})

look = actions["LookAround"]
loop_ok = True
for fc in fcurves(look):
    kps = fc.keyframe_points
    if len(kps) >= 2 and abs(kps[0].co.y - kps[-1].co.y) > 1e-4:
        loop_ok = False
check("look_around_cyclic", loop_ok, {"frames": [look.frame_start, look.frame_end], "seconds": CFG.LOOK_FRAMES / CFG.FPS})

# body stays still during LookAround: hips/spine/chest/legs fcurves must be constant
static_bones = ("hips", "spine", "chest", "thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R")
max_dev = 0.0
for fc in fcurves(look):
    if any(('"%s"' % b) in fc.data_path for b in static_bones):
        vals = [kp.co.y for kp in fc.keyframe_points]
        max_dev = max(max_dev, max(vals) - min(vals))
check("look_around_body_static", max_dev < 1e-4, {"max_deviation_body_channels": round(max_dev, 6)})

# head actually turns: compare the horizontal head-bone X axis at rest vs left/right extremes
def head_axis_at(frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    m = rig.pose.bones["head"].matrix  # armature space (evaluated pose)
    return (m.to_3x3() @ Vector((1, 0, 0))).normalized()


def ang(a, b):
    return round(math.degrees(a.angle(b)), 2)


rest = head_axis_at(0)
left = head_axis_at(48)
right = head_axis_at(179)
# +X axis rotates toward +Y (back) when the duck turns its head to its own left (+X world)
left_dir = "duck's left" if left.y > 0.2 else "duck's right"
right_dir = "duck's right" if right.y < -0.2 else "duck's left"
check("look_around_head_turns", ang(rest, left) > 24 and ang(rest, right) > 24 and left.y > 0.2 and right.y < -0.2,
      {"left_deg": ang(rest, left), "right_deg": ang(rest, right), "left_turn": left_dir, "right_turn": right_dir})

# ---- camera / render / studio ------------------------------------------------------------
check("render_settings", scene.render.resolution_x == 1920 and scene.render.resolution_y == 1080 and scene.camera is not None,
      {"resolution": [scene.render.resolution_x, scene.render.resolution_y], "engine": scene.render.engine,
       "camera": scene.camera.name if scene.camera else None, "lens": scene.camera.data.lens if scene.camera else None})
lights = [o.name for o in studio.objects if o.type == "LIGHT"] if studio else []
check("studio_lights", len(lights) >= 4, lights)
check("studio_has_no_props", len([o for o in studio.objects if o.type == "MESH"]) == 0 if studio else False,
      [o.name for o in studio.objects if o.type == "MESH"] if studio else [])

from bpy_extras.object_utils import world_to_camera_view  # noqa: E402

scene.frame_set(0)
bpy.context.view_layer.update()
ys = []
for o in meshes:
    for c in o.bound_box:
        ys.append(world_to_camera_view(scene, scene.camera, o.matrix_world @ Vector(c)).y)
frac = max(ys) - min(ys)
check("character_fills_70pct", abs(frac - CFG.RENDER_PCT) < 0.02, {"fraction": round(frac, 4)})

# materials & textures
tex_names = sorted(i.name for i in bpy.data.images if i.name.startswith("T_"))
packed = all(bpy.data.images[n].packed_file is not None for n in tex_names)
check("textures_packed", len(tex_names) >= 6 and packed, tex_names)
check("materials_count", len([m for m in bpy.data.materials if m.users > 0]) >= 28,
      len([m for m in bpy.data.materials if m.users > 0]))

# ---- deliverable files ---------------------------------------------------------------------
expected_files = {
    "blend": os.path.join(ROOT, "duck_character.blend"),
    "create_duck.py": os.path.join(ROOT, "create_duck.py"),
    "render_1080p": os.path.join(ROOT, "renders", "duck_studio_1920x1080.png"),
    "glb_export": os.path.join(ROOT, "exports", "streetwear_duck.glb"),
    "glb_model": os.path.join(ROOT, "models", "duck_character.glb"),
    "contact_sheet": os.path.join(ROOT, "animations", "look_around_contact_sheet.png"),
    "preview_video": os.path.join(ROOT, "animations", "look_around_preview.mp4"),
    "actions_json": os.path.join(ROOT, "animations", "actions.json"),
}
files = {k: {"exists": os.path.exists(p), "kb": round(os.path.getsize(p) / 1024, 1) if os.path.exists(p) else 0}
         for k, p in expected_files.items()}
check("deliverable_files", all(v["exists"] for v in files.values()), files)

# preview video metadata
vid = expected_files["preview_video"]
if os.path.exists(vid):
    try:
        clip = bpy.data.movieclips.load(vid)
        report["preview_video_info"] = {"duration_frames": clip.frame_duration, "size": list(clip.size),
                                         "fps": clip.fps}
        bpy.data.movieclips.remove(clip)
    except Exception as exc:
        report["preview_video_info"] = {"error": str(exc)}

report["errors"] = errors
report["ok"] = len(errors) == 0
out = os.path.join(CFG.DIRS["exports"], "validation_report.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

print("===== DUCK PROJECT VALIDATION =====")
for k, v in report.items():
    if isinstance(v, dict) and "ok" in v:
        print(("PASS " if v["ok"] else "FAIL ") + k + "  " + json.dumps(v["detail"], ensure_ascii=False)[:160])
print("ERRORS:", errors)
print("REPORT:", out)
