# -*- coding: utf-8 -*-
"""Minimal orange studio: flat backdrop, soft studio lights, 16:9 camera and renders.

The character is rendered on a transparent film and composited with numpy over a flat
orange backdrop plus an analytic soft contact shadow under the shoes. This keeps the
studio perfectly seamless at every resolution with no extra scene objects.
"""
import math
import os
import shutil
import tempfile

import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

from duck_config import FPS, LOOK_FRAMES, RENDER_H, RENDER_PCT, RENDER_W
from duck_utils import col, look_at

ORANGE_LIN = col(238, 103, 24)
BG = np.array([238, 103, 24], dtype=np.float32) / 255.0          # display-space backdrop
SHADOW = np.array([116, 40, 8], dtype=np.float32) / 255.0         # display-space soft shadow


def setup_world(scene):
    """Neutral soft ambient light for the character (backdrop is composited separately)."""
    world = bpy.data.worlds.get("Studio_World") or bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = col(236, 226, 216)
    bg.inputs["Strength"].default_value = 0.38
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    return world


def _area(coll, name, loc, energy, size, color, target=(0, 0, 1.1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    ld.shape = "DISK"
    try:
        ld.use_shadow = True
    except Exception:
        pass
    lo = bpy.data.objects.new(name, ld)
    coll.objects.link(lo)
    lo.location = Vector(loc)
    look_at(lo, target)
    return lo


def character_bounds(objs):
    bpy.context.view_layer.update()
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i])
                mx[i] = max(mx[i], w[i])
    return mn, mx


def setup_studio(scene, duck_objects):
    """Studio collection: 4 soft lights + 16:9 camera framing the duck at ~70% height."""
    coll = bpy.data.collections.new("Studio")
    scene.collection.children.link(coll)
    setup_world(scene)

    # soft studio lights (neutral white so the palette stays true)
    _area(coll, "Studio_Key", (-3.0, -4.2, 4.0), 300, 3.6, (1.0, 0.97, 0.93), (0, 0, 1.15))
    _area(coll, "Studio_Fill", (3.6, -3.0, 1.9), 85, 3.0, (0.9, 0.94, 1.0), (0, 0, 1.1))
    _area(coll, "Studio_Rim", (1.8, 3.6, 3.4), 190, 2.6, (1.0, 0.92, 0.82), (0, 0, 1.25))
    _area(coll, "Studio_Top", (0.0, 0.0, 4.8), 55, 3.4, (1.0, 1.0, 1.0), (0, 0, 1.2))

    # ---- camera: 3/4 hero angle, character = 70% of the frame height, 16:9 ----
    mn, mx = character_bounds(duck_objects)
    height = mx.z - mn.z
    target = Vector((0.0, (mn.y + mx.y) * 0.5, (mn.z + mx.z) * 0.5 + 0.01))
    cam_data = bpy.data.cameras.new("Studio_Camera")
    cam_data.lens = 58.0
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = "HORIZONTAL"
    cam = bpy.data.objects.new("Studio_Camera", cam_data)
    coll.objects.link(cam)

    scene.render.resolution_x = RENDER_W
    scene.render.resolution_y = RENDER_H
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS

    sensor_h = cam_data.sensor_width * RENDER_H / RENDER_W
    vfov = 2.0 * math.atan(sensor_h * 0.5 / cam_data.lens)
    frame_h = height / RENDER_PCT
    dist = frame_h * 0.5 / math.tan(vfov * 0.5)
    az = Vector((-0.55, -0.835, 0.0)).normalized()  # camera on the duck's right-front (reference 3/4)
    cam_z = target.z + 0.14

    def place(dh_):
        cam.location = Vector((target.x + az.x * dh_, target.y + az.y * dh_, cam_z))
        look_at(cam, target)

    dh = math.sqrt(max(dist * dist - (cam_z - target.z) ** 2, 0.01))
    scene.camera = cam
    place(dh)
    # refine the distance so the projected character fills exactly RENDER_PCT of the frame height
    for _ in range(4):
        frac = _project_fraction(scene, cam, duck_objects)
        if frac <= 0.01:
            break
        dh *= frac / RENDER_PCT
        place(dh)
    scene.frame_set(0)
    scene.camera = cam

    # render settings: transparent film -> composited in numpy (flat orange + soft shadow)
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.use_nodes = False
    try:
        scene.eevee.taa_render_samples = 64
        scene.eevee.use_raytracing = True
        scene.eevee.use_shadows = True
        scene.eevee.shadow_ray_count = 3
        scene.eevee.shadow_step_count = 8
        scene.eevee.use_gtao = True
    except Exception:
        pass
    final_dist = math.sqrt(dh * dh + (cam_z - target.z) ** 2)
    return {"camera": cam, "target": target, "distance": round(final_dist, 3), "height": round(height, 3),
            "collection": coll}


def _project_fraction(scene, cam, objs):
    scene.frame_set(0)
    bpy.context.view_layer.update()
    ys = []
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            ys.append(world_to_camera_view(scene, cam, w).y)
    return (max(ys) - min(ys)) if ys else 0.0


def projected_height_fraction(scene, cam, objs):
    """Fraction of the frame height covered by the character (bounding box, ~0.70)."""
    return round(_project_fraction(scene, cam, objs), 4)


# ---------------------------------------------------------------------------
# numpy compositing: flat orange backdrop + analytic soft contact shadow
# ---------------------------------------------------------------------------
def compute_shadow(scene, cam, aspect=None):
    """Screen-space (normalized, bottom-up) parameters of the soft shadow under the shoes."""
    scene.frame_set(0)
    bpy.context.view_layer.update()
    corners = [world_to_camera_view(scene, cam, Vector((x, y, 0.0))) for x in (-0.40, 0.40) for y in (-0.36, 0.30)]
    xs = [c.x for c in corners]
    ys = [c.y for c in corners]
    if aspect is None:
        aspect = scene.render.resolution_x / scene.render.resolution_y
    wu = (max(xs) - min(xs)) * aspect  # footprint width in frame-height units
    return {
        "cx": (min(xs) + max(xs)) * 0.5,
        "cy": (min(ys) + max(ys)) * 0.5 + 0.004,
        "sx_halo": wu * 0.66, "sy_halo": max(wu * 0.27, 0.030),
        "sx_core": wu * 0.47, "sy_core": max(wu * 0.16, 0.016),
    }


def composite_on_orange(rgba, shadow):
    """rgba: HxWx4 bottom-up float array (display space) -> RGB over orange + soft shadow."""
    h, w = rgba.shape[:2]
    xs = (np.arange(w, dtype=np.float32)[None, :] + 0.5) / w
    ys = (np.arange(h, dtype=np.float32)[:, None] + 0.5) / h
    dx = (xs - shadow["cx"]) * (w / h)
    dy = ys - shadow["cy"]
    halo = np.exp(-(((dx / shadow["sx_halo"]) ** 2 + (dy / shadow["sy_halo"]) ** 2) ** 1.35))
    core = np.exp(-(((dx / shadow["sx_core"]) ** 2 + (dy / shadow["sy_core"]) ** 2) ** 1.25))
    a = np.clip(0.30 * halo + 0.40 * core, 0.0, 0.70)[..., None]
    bg = BG[None, None, :] * (1.0 - a) + SHADOW[None, None, :] * a
    alpha = rgba[..., 3:4]
    return rgba[..., :3] * alpha + bg * (1.0 - alpha)


def _read_rgba(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    arr = buf.reshape(h, w, 4).copy()  # bottom-up
    bpy.data.images.remove(img)
    return arr


def _save_rgb_display(path, arr_bottom_up):
    h, w = arr_bottom_up.shape[:2]
    img = bpy.data.images.new("_duck_out", w, h, alpha=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(arr_bottom_up, 0.0, 1.0)
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def _set_res(scene, w, h, pct=100):
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = pct


def render_still(scene, path, w=RENDER_W, h=RENDER_H, samples=64, shadow=None, compose=True):
    """Render the character and (optionally) composite it over the orange studio + shadow."""
    _set_res(scene, w, h)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    try:
        scene.eevee.taa_render_samples = samples
    except Exception:
        pass
    if not compose:
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        return path
    tmp = tempfile.mkdtemp(prefix="duck_render_")
    raw = os.path.join(tmp, "raw.png")
    scene.render.filepath = raw
    bpy.ops.render.render(write_still=True)
    rgba = _read_rgba(raw)
    shutil.rmtree(tmp, ignore_errors=True)
    if shadow is None:
        shadow = compute_shadow(scene, scene.camera, aspect=w / h)
    comp = composite_on_orange(rgba, shadow)
    _save_rgb_display(path, comp)
    scene.render.image_settings.color_mode = "RGB"
    return path


def render_contact_sheet(scene, out_path, frames=(0, 47, 65, 115, 179, 209), cell=(640, 360)):
    """Render key frames of the active action into one 3x2 contact sheet."""
    tmp = tempfile.mkdtemp(prefix="duck_sheet_")
    old_frame = scene.frame_current
    _set_res(scene, cell[0], cell[1])
    scene.eevee.taa_render_samples = 24
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    shadow = compute_shadow(scene, scene.camera, aspect=cell[0] / cell[1])
    cells = []
    for i, f in enumerate(frames):
        scene.frame_set(f)
        raw = os.path.join(tmp, f"raw_{i}.png")
        scene.render.filepath = raw
        bpy.ops.render.render(write_still=True)
        cells.append(composite_on_orange(_read_rgba(raw), shadow))
    shutil.rmtree(tmp, ignore_errors=True)
    cols, rows = 3, 2
    ch, cw = cells[0].shape[:2]
    sheet = np.zeros((rows * ch, cols * cw, 3), dtype=np.float32)
    for i, cimg in enumerate(cells):
        r, c = i // cols, i % cols
        sheet[(rows - 1 - r) * ch:(rows - r) * ch, c * cw:(c + 1) * cw] = cimg
    _save_rgb_display(out_path, sheet)
    scene.frame_set(old_frame)
    _set_res(scene, RENDER_W, RENDER_H)
    return out_path


def render_preview_video(scene, out_path, w=640, h=360, step=2):
    """Small H.264 preview of the active LookAround action (frames composited in numpy)."""
    tmp = tempfile.mkdtemp(prefix="duck_video_")
    old = (scene.frame_start, scene.frame_end, scene.render.fps)
    old_step = scene.frame_step
    _set_res(scene, w, h)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.eevee.taa_render_samples = 16
    scene.frame_set(0)
    shadow = compute_shadow(scene, scene.camera, aspect=w / h)
    frames = list(range(0, LOOK_FRAMES, step))  # 120 frames @ 12 fps = 10.0 s loop
    for i, f in enumerate(frames):
        scene.frame_set(f)
        raw = os.path.join(tmp, f"f_{i:04d}.png")
        scene.render.filepath = raw
        bpy.ops.render.render(write_still=True)
        comp = composite_on_orange(_read_rgba(raw), shadow)
        _save_rgb_display(os.path.join(tmp, f"c_{i:04d}.png"), comp)
    scene.frame_set(0)

    # encode the composited PNG sequence with Blender's own video sequencer
    seq = bpy.data.scenes.new("DuckPreviewEncode")
    seq.render.resolution_x, seq.render.resolution_y = w, h
    seq.render.resolution_percentage = 100
    seq.render.fps = max(1, FPS // step)
    seq.view_settings.view_transform = "Standard"
    seq.render.image_settings.file_format = "FFMPEG"
    seq.render.ffmpeg.format = "MPEG4"
    seq.render.ffmpeg.codec = "H264"
    seq.render.ffmpeg.constant_rate_factor = "HIGH"
    seq.render.ffmpeg.ffmpeg_preset = "GOOD"
    seq.render.ffmpeg.gopsize = 12
    seq.render.ffmpeg.audio_codec = "NONE"
    seq.render.filepath = out_path
    se = seq.sequence_editor_create()
    names = [f"c_{i:04d}.png" for i in range(len(frames))]
    strips = se.strips if hasattr(se, "strips") else se.sequences
    strip = strips.new_image(name="LookAround_preview", filepath=os.path.join(tmp, names[0]), channel=1, frame_start=1)
    for nm in names[1:]:
        strip.elements.append(nm)
    strip.frame_final_duration = len(names)
    strip.frame_final_start = 1
    strip.frame_final_end = len(names) + 1
    seq.frame_start = 1
    seq.frame_end = len(names)
    seq.frame_current = 1
    try:
        bpy.ops.render.render(animation=True, scene=seq.name)
    finally:
        bpy.data.scenes.remove(seq)
        scene.frame_step = old_step
        scene.frame_start, scene.frame_end, scene.render.fps = old
        scene.render.image_settings.file_format = "PNG"
        _set_res(scene, RENDER_W, RENDER_H)
        scene.frame_set(0)
        shutil.rmtree(tmp, ignore_errors=True)
    return out_path
