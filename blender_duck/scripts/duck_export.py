# -*- coding: utf-8 -*-
"""GLB export, .blend saving and manifest/validation helpers."""
import json
import os
import struct

import bpy


def iter_collection(coll):
    for o in coll.objects:
        yield o
    for ch in coll.children:
        yield from iter_collection(ch)


def export_glb(filepath):
    coll = bpy.data.collections["Duck_Character"]
    objs = list(iter_collection(coll))
    rig = bpy.data.objects["Duck_Rig"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(
        filepath=filepath,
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
    return filepath


def inspect_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    chunk_len, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + chunk_len].decode("utf-8"))
    anims = []
    for a in gltf.get("animations", []):
        dur = 0.0
        for s in a.get("samplers", []):
            acc = gltf["accessors"][s["input"]]
            dur = max(dur, float(acc.get("max", [0])[0]))
        anims.append({"name": a.get("name"), "channels": len(a.get("channels", [])), "duration_s": round(dur, 3)})
    bones = [n.get("name") for n in gltf.get("nodes", []) if n.get("name") in
             ("root", "hips", "spine", "chest", "neck", "gaze_ctrl", "head", "jaw", "eye.L", "eye.R")]
    return {
        "file": path,
        "bytes": os.path.getsize(path),
        "nodes": len(gltf.get("nodes", [])),
        "meshes": len(gltf.get("meshes", [])),
        "materials": len(gltf.get("materials", [])),
        "textures": len(gltf.get("textures", [])),
        "images": [i.get("name") for i in gltf.get("images", [])],
        "skins": len(gltf.get("skins", [])),
        "joints": len(gltf["skins"][0].get("joints", [])) if gltf.get("skins") else 0,
        "control_bones": sorted(b for b in bones if b),
        "animations": anims,
    }


def save_blend(path):
    try:
        bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, relative_remap=True)
    backup = path + "1"
    if os.path.exists(backup):
        try:
            os.remove(backup)
        except OSError:
            pass
    return path


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return path
