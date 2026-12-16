# -*- coding: utf-8 -*-
"""Actions + GLB export for the Streetwear Duck v3. Run after real_build.py + real_rig.py."""
import json
import math
import os
import struct

import bpy
from mathutils import Quaternion, Vector

rig = bpy.data.objects["Duck_Rig"]
sc = bpy.context.scene
sc.render.fps = 24

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))


def q_axis(pb, axis, angle):
    r = pb.bone.matrix_local.to_3x3()
    local_axis = (r.inverted() @ Vector(axis)).normalized()
    return Quaternion(local_axis, angle)


def apply_and_key(frame, rots=None, hips_dz=0.0):
    """rots: {bone: [(world_axis, angle), ...]}"""
    rots = rots or {}
    for pb in rig.pose.bones:
        q = Quaternion((1, 0, 0, 0))
        for axis, angle in rots.get(pb.name, []):
            q = q @ q_axis(pb, axis, angle)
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


def new_action(name):
    if rig.animation_data is None:
        rig.animation_data_create()
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    # reset every pose bone before authoring
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = Vector((0, 0, 0))
        pb.scale = Vector((1, 1, 1))
    return act


def finish_action(act, f_start, f_end, interp="BEZIER"):
    act.use_frame_range = True
    for fc in iter_fcurves(act):
        fc.extrapolation = "CONSTANT"
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"
        fc.update()
    # shift so the action starts at frame 0 (exact loop durations on export)
    for fc in iter_fcurves(act):
        for kp in fc.keyframe_points:
            kp.co.x -= 1.0
            kp.handle_left.x -= 1.0
            kp.handle_right.x -= 1.0
        fc.update()
    try:
        act.frame_start = f_start - 1
        act.frame_end = f_end - 1
    except Exception:
        pass


# ---------------------------------------------------------------------------
# IDLE  (frames 1..97, 4 s loop)
# ---------------------------------------------------------------------------
def build_idle():
    act = new_action("Idle")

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
        apply_and_key(frame, rots, hips_dz=dz)

    #            frame  dz     sp_x    sp_y   head (x, z, y)      neck   jaw   arm_l (x, y)   arm_r (x, y)   fore
    pose(1, 0.0, 0.015, 0.0, (-0.02, 0.10, 0.03), 0.0, 0.02, (0.0, 0.05), (0.0, -0.05), -0.05)
    pose(25, 0.012, -0.025, 0.015, (-0.05, 0.0, -0.035), 0.015, 0.07, (-0.03, 0.08), (-0.03, -0.08), -0.1)
    pose(49, 0.0, 0.02, 0.0, (0.055, -0.16, -0.04), -0.01, 0.0, (0.02, 0.04), (0.02, -0.04), -0.03)
    pose(73, 0.012, -0.015, -0.015, (0.0, -0.03, 0.055), 0.015, 0.05, (-0.02, 0.075), (-0.02, -0.075), -0.085)
    pose(97, 0.0, 0.015, 0.0, (-0.02, 0.10, 0.03), 0.0, 0.02, (0.0, 0.05), (0.0, -0.05), -0.05)
    finish_action(act, 1, 97)
    return act


# ---------------------------------------------------------------------------
# WAVE  (frames 1..73, 3 s)
# ---------------------------------------------------------------------------
def build_wave():
    act = new_action("Wave")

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
        }
        apply_and_key(frame, rots, hips_dz=dz)

    # frame 1: rest
    pose(1, 0.0, 0.0, 0.0, 0.0, 0.0, (0.0, 0.0, 0.0), 0.0, 0.02, 0.0)
    # anticipation (small dip + arm starts)
    pose(7, -0.55, 0.05, -0.2, 0.0, 0.0, (0.02, 0.03, 0.03), -0.02, 0.03, 0.06, -0.01)
    # arm up
    pose(15, -2.2, 0.12, -0.45, -0.35, 0.15, (-0.05, 0.1, 0.14), -0.07, 0.14, 0.14, 0.01)
    pose(21, -2.25, 0.12, -0.4, 0.35, -0.2, (-0.05, 0.1, 0.12), -0.07, 0.1, 0.14, 0.012)
    pose(27, -2.25, 0.12, -0.4, -0.45, 0.25, (-0.05, 0.1, 0.15), -0.07, 0.14, 0.14, 0.012)
    pose(33, -2.25, 0.12, -0.4, 0.35, -0.2, (-0.05, 0.1, 0.12), -0.07, 0.1, 0.14, 0.012)
    pose(39, -2.25, 0.12, -0.4, -0.45, 0.25, (-0.05, 0.1, 0.15), -0.07, 0.14, 0.14, 0.012)
    pose(45, -2.25, 0.12, -0.4, 0.35, -0.2, (-0.05, 0.1, 0.12), -0.07, 0.1, 0.14, 0.012)
    pose(51, -2.22, 0.12, -0.42, -0.4, 0.2, (-0.04, 0.1, 0.14), -0.06, 0.12, 0.14, 0.01)
    # lowering
    pose(61, -0.9, 0.06, -0.25, 0.0, 0.0, (0.0, 0.04, 0.05), -0.02, 0.05, 0.07, 0.0)
    pose(73, 0.0, 0.0, 0.0, 0.0, 0.0, (0.0, 0.0, 0.0), 0.0, 0.02, 0.0)
    finish_action(act, 1, 73)
    return act


# ---------------------------------------------------------------------------
# WALK  (frames 1..25, 1 s loop)
# ---------------------------------------------------------------------------
def build_walk():
    act = new_action("Walk")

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
        apply_and_key(frame, rots, hips_dz=dz)

    # contact: L forward (flat heel strike), R back (push-off)
    pose(1, -0.012, 0.08, 0.07, -0.52, 0.22, 0.26, 0.42, 0.42, 0.18, 0.34, -0.12, -0.34, -0.38, 0.05)
    # passing: R leg swings through
    pose(7, 0.018, 0.07, 0.0, -0.03, 0.08, -0.04, -0.18, 0.95, 0.1, 0.08, -0.2, -0.08, -0.3, 0.03)
    # contact mirror
    pose(13, -0.012, 0.08, -0.07, 0.42, 0.42, 0.18, -0.52, 0.22, 0.26, -0.34, -0.38, 0.34, -0.12, 0.05)
    # passing: L leg swings through
    pose(19, 0.018, 0.07, 0.0, -0.18, 0.95, 0.1, -0.03, 0.08, -0.04, -0.08, -0.3, 0.08, -0.2, 0.03)
    pose(25, -0.012, 0.08, 0.07, -0.52, 0.22, 0.26, 0.42, 0.42, 0.18, 0.34, -0.12, -0.34, -0.38, 0.05)
    finish_action(act, 1, 25)
    return act


# ---------------------------------------------------------------------------
ACTIONS = {}
ACTIONS["Idle"] = build_idle()
ACTIONS["Wave"] = build_wave()
ACTIONS["Walk"] = build_walk()


def set_active_action(name):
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


set_active_action("Idle")
sc.frame_start = 0
sc.frame_end = 96
sc.frame_set(0)

INFO = {}
for name, act in ACTIONS.items():
    fcs = list(iter_fcurves(act))
    INFO[name] = {
        "fcurves": len(fcs),
        "keys": sum(len(fc.keyframe_points) for fc in fcs),
        "range": [float(fc.range()[0]) for fc in fcs][:1] + [float(fc.range()[1]) for fc in fcs][:1],
        "slots": len(getattr(act, "slots", [])),
    }
RESULT = {"actions": INFO}

