# -*- coding: utf-8 -*-
"""Animation actions for the Streetwear Duck: Idle, LookAround, Walk, Wave.

All actions are authored with world-axis rotations converted into each bone's
local rest space, so the poses are easy to read and tweak.
"""
import math

import bpy
from mathutils import Quaternion, Vector

from duck_config import FPS, LOOK_FRAMES

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))
SKIP_BONES = {"gaze_ctrl"}  # driven by custom properties, never keyframed here


def _q_axis(pb, axis, angle):
    r = pb.bone.matrix_local.to_3x3()
    local_axis = (r.inverted() @ Vector(axis)).normalized()
    return Quaternion(local_axis, angle)


def apply_and_key(rig, frame, rots=None, hips_dz=0.0):
    """rots: {bone: [(world_axis, angle), ...]}  - keys every bone except gaze_ctrl."""
    rots = rots or {}
    for pb in rig.pose.bones:
        if pb.name in SKIP_BONES:
            continue
        q = Quaternion((1, 0, 0, 0))
        for axis, angle in rots.get(pb.name, []):
            q = q @ _q_axis(pb, axis, angle)
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    hips = rig.pose.bones["hips"]
    hips.location = Vector((0.0, hips_dz, 0.0))  # local Y == world Z
    hips.keyframe_insert("location", frame=frame)


def iter_fcurves(act):
    if hasattr(act, "layers") and len(act.layers):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        yield fc
    else:
        for fc in act.fcurves:
            yield fc


def new_action(rig, name):
    if rig.animation_data is None:
        rig.animation_data_create()
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    for pb in rig.pose.bones:
        if pb.name in SKIP_BONES:
            continue
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = Vector((0, 0, 0))
        pb.scale = Vector((1, 1, 1))
    return act


def finish_action(act, f_start, f_end):
    act.use_frame_range = True
    for fc in iter_fcurves(act):
        fc.extrapolation = "CONSTANT"
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"
        fc.update()
    # shift so the action starts at frame 0 -> exact loop durations on glTF export
    for fc in iter_fcurves(act):
        for kp in fc.keyframe_points:
            kp.co.x -= 1.0
            kp.handle_left.x -= 1.0
            kp.handle_right.x -= 1.0
        fc.update()
    act.frame_start = f_start - 1
    act.frame_end = f_end - 1


def set_active_action(rig, name):
    act = bpy.data.actions[name]
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    if hasattr(rig.animation_data, "action_slot"):
        try:
            slots = list(getattr(act, "slots", []))
            if slots:
                rig.animation_data.action_slot = slots[0]
        except Exception:
            pass


# ---------------------------------------------------------------------------
# IDLE (frames 1..97 -> 0..96, 4 s loop)
# ---------------------------------------------------------------------------
def build_idle(rig):
    act = new_action(rig, "Idle")

    def pose(frame, dz, spine_x, spine_y, head, neck_x, jaw, arm_l, arm_r, forearm):
        rots = {
            "spine": [(X, spine_x), (Z, spine_y)],
            "chest": [(X, spine_x * 0.4)],
            "neck": [(X, neck_x)],
            "head": [(X, head[0]), (Z, head[1]), (Y, head[2])],
            "jaw": [(X, jaw)],
            "upper_arm.L": [(X, arm_l[0]), (Y, arm_l[1])],
            "upper_arm.R": [(X, arm_r[0]), (Y, arm_r[1])],
            "forearm.L": [(X, forearm)],
            "forearm.R": [(X, forearm)],
            "hand.L": [(X, -forearm * 0.4)],
            "hand.R": [(X, -forearm * 0.4)],
        }
        apply_and_key(rig, frame, rots, hips_dz=dz)

    pose(1, 0.0, 0.015, 0.0, (-0.02, 0.06, 0.03), 0.0, 0.02, (0.0, 0.05), (0.0, -0.05), -0.05)
    pose(25, 0.012, -0.025, 0.015, (-0.05, 0.0, -0.035), 0.015, 0.07, (-0.03, 0.08), (-0.03, -0.08), -0.1)
    pose(49, 0.0, 0.02, 0.0, (0.055, -0.10, -0.04), -0.01, 0.0, (0.02, 0.04), (0.02, -0.04), -0.03)
    pose(73, 0.012, -0.015, -0.015, (0.0, -0.02, 0.055), 0.015, 0.05, (-0.02, 0.075), (-0.02, -0.075), -0.085)
    pose(97, 0.0, 0.015, 0.0, (-0.02, 0.06, 0.03), 0.0, 0.02, (0.0, 0.05), (0.0, -0.05), -0.05)
    finish_action(act, 1, 97)
    return act


# ---------------------------------------------------------------------------
# LOOK AROUND - gaze exploration (frames 1..241 -> 0..240, 10 s loop)
# ---------------------------------------------------------------------------
def build_look_around(rig):
    act = new_action(rig, "LookAround")

    def pose(frame, yaw, pitch=0.0, roll=0.0, jaw=0.04, neck_share=0.32, sway=0.0):
        rots = {
            "neck": [(Z, yaw * neck_share), (X, pitch * 0.40), (Y, roll * 0.35)],
            "head": [(Z, yaw * (1 - neck_share)), (X, pitch * 0.60), (Y, roll)],
            "eye.L": [(Z, yaw * 0.24), (X, -pitch * 0.45), (Y, roll * 0.2)],
            "eye.R": [(Z, yaw * 0.24), (X, -pitch * 0.45), (Y, roll * 0.2)],
            "jaw": [(X, jaw)],
            "upper_arm.L": [(X, sway), (Y, 0.012)],
            "upper_arm.R": [(X, -sway), (Y, -0.012)],
            "forearm.L": [(X, -0.01)],
            "forearm.R": [(X, -0.01)],
        }
        apply_and_key(rig, frame, rots, hips_dz=0.0)

    # (frame, yaw, pitch, roll, jaw, sway)
    keys = [
        (1, 0.000, 0.000, 0.000, 0.030, 0.000),    # centro
        (14, -0.025, -0.008, 0.004, 0.034, 0.002),  # pequeña anticipación
        (30, 0.240, 0.012, -0.018, 0.048, 0.006),
        (48, 0.580, 0.028, -0.042, 0.060, 0.010),   # mirada a la izquierda
        (66, 0.612, 0.036, -0.046, 0.052, 0.008),   # sostiene con leve deriva
        (84, 0.585, 0.020, -0.040, 0.044, 0.005),
        (100, 0.270, 0.004, -0.018, 0.040, 0.002),  # regreso
        (116, 0.015, -0.006, 0.008, 0.036, 0.000),  # centro (ligero rebote)
        (132, 0.000, 0.006, 0.000, 0.032, -0.002),  # pausa central
        (146, 0.028, -0.004, 0.004, 0.036, -0.002), # anticipación
        (162, -0.260, 0.010, 0.018, 0.048, -0.006),
        (180, -0.580, 0.024, 0.042, 0.060, -0.010), # mirada a la derecha
        (198, -0.612, 0.032, 0.046, 0.052, -0.008),
        (214, -0.575, 0.016, 0.038, 0.044, -0.005),
        (228, -0.220, 0.002, 0.015, 0.038, -0.002),
        (241, 0.000, 0.000, 0.000, 0.030, 0.000),   # cierre = inicio (bucle)
    ]
    for frame, yaw, pitch, roll, jaw, sway in keys:
        pose(frame, yaw, pitch, roll, jaw, sway=sway)
    finish_action(act, 1, 241)
    return act


# ---------------------------------------------------------------------------
# WAVE (frames 1..73 -> 0..72, 3 s)
# ---------------------------------------------------------------------------
def build_wave(rig):
    act = new_action(rig, "Wave")

    def pose(frame, arm_l_y, arm_l_x, fore_base, fore_wave, hand_wave, head, spine, jaw, arm_r_y, dz=0.0):
        rots = {
            "upper_arm.L": [(Y, arm_l_y), (X, arm_l_x)],
            "forearm.L": [(Y, fore_base + fore_wave), (X, -0.1)],
            "hand.L": [(Y, hand_wave)],
            "upper_arm.R": [(Y, arm_r_y)],
            "forearm.R": [(X, -0.05)],
            "head": [(X, head[0]), (Z, head[1]), (Y, head[2])],
            "neck": [(Y, head[2] * 0.35)],
            "spine": [(Y, spine), (X, 0.015)],
            "chest": [(Y, spine * 0.4)],
            "jaw": [(X, jaw)],
            "eye.L": [(Z, head[1] * 0.6)],
            "eye.R": [(Z, head[1] * 0.6)],
        }
        apply_and_key(rig, frame, rots, hips_dz=dz)

    pose(1, 0.0, 0.0, 0.0, 0.0, 0.0, (0.0, 0.0, 0.0), 0.0, 0.02, 0.0)
    pose(7, -0.55, 0.05, -0.2, 0.0, 0.0, (0.02, 0.03, 0.03), -0.02, 0.03, 0.06, -0.01)
    pose(15, -2.2, 0.12, -0.45, -0.35, 0.15, (-0.05, 0.1, 0.14), -0.07, 0.14, 0.14, 0.01)
    pose(21, -2.25, 0.12, -0.4, 0.35, -0.2, (-0.05, 0.1, 0.12), -0.07, 0.1, 0.14, 0.012)
    pose(27, -2.25, 0.12, -0.4, -0.45, 0.25, (-0.05, 0.1, 0.15), -0.07, 0.14, 0.14, 0.012)
    pose(33, -2.25, 0.12, -0.4, 0.35, -0.2, (-0.05, 0.1, 0.12), -0.07, 0.1, 0.14, 0.012)
    pose(39, -2.25, 0.12, -0.4, -0.45, 0.25, (-0.05, 0.1, 0.15), -0.07, 0.14, 0.14, 0.012)
    pose(45, -2.25, 0.12, -0.4, 0.35, -0.2, (-0.05, 0.1, 0.12), -0.07, 0.1, 0.14, 0.012)
    pose(51, -2.22, 0.12, -0.42, -0.4, 0.2, (-0.04, 0.1, 0.14), -0.06, 0.12, 0.14, 0.01)
    pose(61, -0.9, 0.06, -0.25, 0.0, 0.0, (0.0, 0.04, 0.05), -0.02, 0.05, 0.07, 0.0)
    pose(73, 0.0, 0.0, 0.0, 0.0, 0.0, (0.0, 0.0, 0.0), 0.0, 0.02, 0.0)
    finish_action(act, 1, 73)
    return act


# ---------------------------------------------------------------------------
# WALK (frames 1..25 -> 0..24, 1 s loop)
# ---------------------------------------------------------------------------
def build_walk(rig):
    act = new_action(rig, "Walk")

    def pose(frame, dz, spine_x, spine_z, thigh_l, shin_l, foot_l, thigh_r, shin_r, foot_r,
             arm_l_x, fore_l, arm_r_x, fore_r, head_x=0.02):
        rots = {
            "spine": [(X, spine_x), (Z, spine_z)],
            "chest": [(X, spine_x * 0.5), (Z, spine_z * 0.6)],
            "head": [(X, head_x), (Z, -spine_z * 0.8)],
            "hips": [(Z, -spine_z * 0.5)],
            "thigh.L": [(X, thigh_l)],
            "shin.L": [(X, shin_l)],
            "foot.L": [(X, foot_l)],
            "thigh.R": [(X, thigh_r)],
            "shin.R": [(X, shin_r)],
            "foot.R": [(X, foot_r)],
            "upper_arm.L": [(X, arm_l_x), (Y, 0.06)],
            "forearm.L": [(X, fore_l)],
            "upper_arm.R": [(X, arm_r_x), (Y, -0.06)],
            "forearm.R": [(X, fore_r)],
            "jaw": [(X, 0.04)],
        }
        apply_and_key(rig, frame, rots, hips_dz=dz)

    pose(1, -0.012, 0.08, 0.07, -0.52, 0.22, 0.24, 0.42, 0.42, 0.18, 0.34, -0.12, -0.34, -0.38, 0.05)
    pose(7, 0.018, 0.07, 0.0, -0.03, 0.08, -0.04, -0.18, 0.95, 0.1, 0.08, -0.2, -0.08, -0.3, 0.03)
    pose(13, -0.012, 0.08, -0.07, 0.42, 0.42, 0.18, -0.52, 0.22, 0.24, -0.34, -0.38, 0.34, -0.12, 0.05)
    pose(19, 0.018, 0.07, 0.0, -0.18, 0.95, 0.1, -0.03, 0.08, -0.04, -0.08, -0.3, 0.08, -0.2, 0.03)
    pose(25, -0.012, 0.08, 0.07, -0.52, 0.22, 0.24, 0.42, 0.42, 0.18, 0.34, -0.12, -0.34, -0.38, 0.05)
    finish_action(act, 1, 25)
    return act


def build_all_actions(rig):
    bpy.context.scene.render.fps = FPS
    actions = {
        "Idle": build_idle(rig),
        "LookAround": build_look_around(rig),
        "Walk": build_walk(rig),
        "Wave": build_wave(rig),
    }
    set_active_action(rig, "LookAround")
    sc = bpy.context.scene
    sc.frame_start = 0
    sc.frame_end = LOOK_FRAMES
    sc.frame_set(0)
    info = {}
    for name, act in actions.items():
        fcs = list(iter_fcurves(act))
        info[name] = {
            "fcurves": len(fcs),
            "keyframes": sum(len(fc.keyframe_points) for fc in fcs),
            "frame_range": [float(act.frame_start), float(act.frame_end)],
            "duration_s": round((float(act.frame_end) - float(act.frame_start)) / FPS, 3),
        }
    return info
