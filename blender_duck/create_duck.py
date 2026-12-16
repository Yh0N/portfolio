# -*- coding: utf-8 -*-
"""
create_duck.py - Streetwear Duck: procedural 3D character generator for Blender 4.5+
====================================================================================
Generates the whole project from scratch (no external assets, no network):

  * procedural textures (bandana print + knit / fleece / twill / leather / feather normal maps)
  * PBR materials (Principled BSDF)
  * detailed character geometry (plumage, polar fleece jacket, cargo pants, high-top sneakers...)
  * armature with facial controls (jaw, eyes, gaze control bone driven by custom properties)
  * 4 animation actions: LookAround (gaze exploration), Idle, Walk, Wave
  * orange 16:9 studio (camera framing the character at ~70% of the frame height, soft lights, floor)
  * 1920x1080 test render, contact sheet + preview video, GLB exports, .blend file

Usage
-----
  blender --background --python create_duck.py              # full pipeline
  blender --background --python create_duck.py -- --fast    # skip video, lower samples
  blender --background --python create_duck.py -- --no-render  # build + export only

Or open it in Blender's Scripting workspace and press "Run Script".
"""
import json
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import duck_anim            # noqa: E402
import duck_config as CFG   # noqa: E402
import duck_export          # noqa: E402
import duck_materials       # noqa: E402
import duck_model           # noqa: E402
import duck_rig             # noqa: E402
import duck_studio          # noqa: E402
import duck_textures        # noqa: E402
import duck_utils           # noqa: E402


def log(msg):
    print("[create_duck] " + str(msg), flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return {
        "fast": "--fast" in argv,
        "no_render": "--no-render" in argv,
        "no_video": "--no-video" in argv or "--fast" in argv,
    }


def reset_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    keep_images = set(duck_textures.TEXTURE_NAMES)
    for store in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures, bpy.data.cameras, bpy.data.lights,
                  bpy.data.materials, bpy.data.actions):
        for b in list(store):
            try:
                store.remove(b)
            except Exception:
                pass
    for img in list(bpy.data.images):
        if img.name not in keep_images:
            try:
                bpy.data.images.remove(img)
            except Exception:
                pass
    for _ in range(2):
        try:
            bpy.data.orphans_purge(do_recursive=True)
        except Exception:
            pass


def main():
    args = parse_args()
    t0 = time.time()
    scene = bpy.context.scene
    scene.name = "DuckStudio"
    scene.frame_set(0)

    # ---- 1. textures & materials -------------------------------------------------
    log("generating procedural textures -> textures/")
    duck_textures.make_all(CFG.DIRS["textures"])

    # ---- 2. clean scene & character geometry ------------------------------------
    log("building character geometry")
    reset_scene()
    scene.frame_set(0)
    build_coll = bpy.data.collections.new("Duck_Build")
    scene.collection.children.link(build_coll)
    duck_utils.set_collection(build_coll)
    M = duck_materials.make_materials()
    duck_model.build_character(M)
    n_mesh = sum(1 for o in build_coll.objects if o.type == "MESH")
    log(f"  {n_mesh} mesh pieces created")

    # ---- 3. rig, eyes/gaze controls, binding & collections ------------------------
    log("building armature + gaze controls")
    rig = duck_rig.build_rig(build_coll)
    duck_rig.add_gaze_controls(rig)
    bound, missing = duck_rig.bind_parts(rig, build_coll)
    if missing:
        log("WARNING: unbound meshes: %s" % missing[:8])
    log(f"  {bound} meshes bound to {len(rig.data.bones)} bones")

    # ---- 4. animations ------------------------------------------------------------
    log("authoring actions: LookAround, Idle, Walk, Wave")
    anim_info = duck_anim.build_all_actions(rig)

    # ---- 5. studio ------------------------------------------------------------------
    log("setting up orange studio + camera")
    duck_coll = bpy.data.collections["Duck_Build"]
    studio = duck_studio.setup_studio(scene, list(duck_coll.objects))
    duck_rig.organize_collections(duck_coll, studio["collection"])
    duck_utils.set_collection(None)
    scene.frame_set(0)
    duck_objs = [o for o in duck_rig.iter_collection(bpy.data.collections["Duck_Character"]) if o.type == "MESH"]
    frac = duck_studio.projected_height_fraction(scene, studio["camera"], duck_objs)
    log(f"  camera distance {studio['distance']} m, character fills {frac * 100:.1f}% of frame height")

    result = {
        "textures_dir": CFG.DIRS["textures"],
        "meshes": n_mesh,
        "bound_meshes": bound,
        "bones": [b.name for b in rig.data.bones],
        "actions": anim_info,
        "camera": {"distance": studio["distance"], "frame_height_fraction": frac},
        "files": {},
    }

    # ---- 6. renders -----------------------------------------------------------------
    if not args["no_render"]:
        log("rendering 1920x1080 studio still")
        still = os.path.join(CFG.DIRS["renders"], "duck_studio_1920x1080.png")
        duck_studio.render_still(scene, still, CFG.RENDER_W, CFG.RENDER_H, samples=32 if args["fast"] else 64)
        result["files"]["render_1080p"] = still
        # extra sculpting check views (front / side / back) at lower res
        cam = studio["camera"]
        old_loc, old_rot = cam.location.copy(), cam.rotation_euler.copy()
        log("rendering turnaround checks (front / side / back)")
        target = studio["target"]
        d = studio["distance"]
        views = [("front", (0.0, -1.0), 0.10), ("side", (1.0, -0.08), 0.10), ("back", (0.35, 1.0), 0.10),
                 ("three_quarter", (-0.55, -0.84), 0.16)]
        for name, (ax, ay), dz in views:
            direction = Vector((ax, ay, 0.0)).normalized()
            cam.location = Vector((target.x + direction.x * d, target.y + direction.y * d, target.z + dz))
            duck_utils.look_at(cam, target)
            if name == "three_quarter":
                cam.data.lens = 58.0
                out = os.path.join(CFG.DIRS["renders"], "duck_three_quarter_1280x720.png")
                sh = duck_studio.compute_shadow(scene, cam, aspect=1280 / 720)
                duck_studio.render_still(scene, out, 1280, 720, samples=32, shadow=sh)
            else:
                cam.data.lens = 104.0  # keep the character large on square frames
                out = os.path.join(CFG.DIRS["renders"], f"duck_check_{name}.png")
                sh = duck_studio.compute_shadow(scene, cam, aspect=1.0)
                duck_studio.render_still(scene, out, 640, 640, samples=24, shadow=sh)
        cam.location, cam.rotation_euler = old_loc, old_rot
        cam.data.lens = 58.0

        log("rendering LookAround contact sheet")
        sheet = os.path.join(CFG.DIRS["animations"], "look_around_contact_sheet.png")
        duck_studio.render_contact_sheet(scene, sheet)
        import shutil
        shutil.copyfile(sheet, os.path.join(CFG.DIRS["renders"], "look_around_contact_sheet.png"))
        result["files"]["contact_sheet"] = sheet

        if not args["no_video"]:
            log("rendering LookAround preview video (mp4)")
            try:
                vid = os.path.join(CFG.DIRS["animations"], "look_around_preview.mp4")
                duck_studio.render_preview_video(scene, vid)
                result["files"]["preview_video"] = vid
            except Exception as exc:
                log("preview video skipped: %s" % exc)
        scene.frame_set(0)

    # ---- 7. save .blend & export GLB ------------------------------------------------
    log("saving .blend")
    blend_path = os.path.join(CFG.ROOT, "duck_character.blend")
    duck_export.save_blend(blend_path)
    result["files"]["blend"] = blend_path

    log("exporting GLB")
    glb_web = os.path.join(CFG.DIRS["exports"], "streetwear_duck.glb")
    glb_model = os.path.join(CFG.DIRS["models"], "duck_character.glb")
    duck_export.export_glb(glb_web)
    import shutil
    shutil.copyfile(glb_web, glb_model)
    result["files"]["glb_export"] = glb_web
    result["files"]["glb_model"] = glb_model
    glb_info = duck_export.inspect_glb(glb_web)
    result["glb"] = glb_info

    manifest = {
        "character": "Streetwear Duck",
        "generator": "blender_duck/create_duck.py",
        "blender": bpy.app.version_string,
        "fps": CFG.FPS,
        "actions": {
            "LookAround": {"frames": [0, CFG.LOOK_FRAMES], "seconds": CFG.LOOK_FRAMES / CFG.FPS, "loop": True,
                           "description": "Exploracion visual: centro -> izquierda -> centro -> derecha -> centro"},
            "Idle": {"frames": [0, 96], "seconds": 4.0, "loop": True, "description": "Respiracion y balanceo sutil"},
            "Walk": {"frames": [0, 24], "seconds": 1.0, "loop": True, "description": "Ciclo de caminata en el sitio"},
            "Wave": {"frames": [0, 72], "seconds": 3.0, "loop": False, "description": "Saludo con la mano"},
        },
        "gaze_controls": {
            "rig": "Duck_Rig",
            "custom_properties": {"gaze_yaw": [-1.0, 1.0], "gaze_pitch": [-1.0, 1.0]},
            "driver_bone": "gaze_ctrl",
            "three_js": "rotate the 'head' bone (or drive the LookAround clip time) for external gaze control",
        },
        "bones": [b.name for b in rig.data.bones],
        "files": result["files"],
    }
    duck_export.write_json(os.path.join(CFG.DIRS["animations"], "actions.json"), manifest)
    duck_export.write_json(os.path.join(CFG.DIRS["exports"], "duck_manifest.json"),
                           {"generator": "create_duck.py", "result": result})
    log("DONE in %.1fs" % (time.time() - t0))
    log("GLB: %s (%d kB, animations: %s)" % (
        glb_web, glb_info["bytes"] // 1024,
        ", ".join(f"{a['name']} {a['duration_s']}s" for a in glb_info["animations"])))
    return result


from mathutils import Vector  # noqa: E402  (used above for turnaround views)

if __name__ == "__main__":
    main()
