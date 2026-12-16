# -*- coding: utf-8 -*-
"""Export the Streetwear Duck v3 to GLB + inspect the result."""
import json
import os
import struct

import bpy

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_GLB = os.path.join(REPO, "public", "streetwear_duck_v3.glb")
OUT_BLEND = os.path.join(REPO, "blender", "streetwear_duck_v3.blend")

rig = bpy.data.objects["Duck_Rig"]
sc = bpy.context.scene

# make Idle the active action and reset to frame 1 for a clean rest state
act = bpy.data.actions["Idle"]
rig.animation_data.action = act
if hasattr(rig.animation_data, "action_slot"):
    try:
        slots = list(getattr(act, "slots", []))
        if slots:
            rig.animation_data.action_slot = slots[0]
    except Exception:
        pass
sc.frame_set(1)

coll = bpy.data.collections["Duck"]
bpy.ops.object.select_all(action="DESELECT")
for o in coll.objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = rig

kwargs = dict(
    filepath=OUT_GLB,
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_animations=True,
    export_animation_mode="ACTIONS",
    export_frame_range=False,
    export_force_sampling=True,
    export_optimize_animation_size=False,
    export_anim_single_armature=True,
    export_skins=True,
    export_yup=True,
    export_cameras=False,
    export_lights=False,
    export_extras=False,
    export_materials="EXPORT",
)
bpy.ops.export_scene.gltf(**kwargs)

# ---- inspect GLB ----
with open(OUT_GLB, "rb") as f:
    data = f.read()
magic, version, length = struct.unpack_from("<4sII", data, 0)
chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
gltf = json.loads(data[20:20 + chunk_len].decode("utf-8"))
anims = []
for a in gltf.get("animations", []):
    dur = 0.0
    for s in a.get("samplers", []):
        acc = gltf["accessors"][s["input"]]
        dur = max(dur, float(acc.get("max", [0])[0]))
    anims.append({"name": a.get("name"), "channels": len(a.get("channels", [])), "duration_s": round(dur, 3)})

# ---- save .blend copy ----
os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, copy=True)

RESULT = {
    "glb": OUT_GLB,
    "glb_bytes": os.path.getsize(OUT_GLB),
    "blend_bytes": os.path.getsize(OUT_BLEND),
    "nodes": len(gltf.get("nodes", [])),
    "meshes": len(gltf.get("meshes", [])),
    "materials": len(gltf.get("materials", [])),
    "skins": len(gltf.get("skins", [])),
    "joints": len(gltf.get("skins", [{}])[0].get("joints", [])) if gltf.get("skins") else 0,
    "animations": anims,
    "scene_roots": [gltf["nodes"][i].get("name") for i in gltf["scenes"][gltf.get("scene", 0)]["nodes"]],
}

