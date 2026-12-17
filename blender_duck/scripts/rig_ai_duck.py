# -*- coding: utf-8 -*-
"""
rig_ai_duck.py - Turns the AI generated T-pose duck (public/3d/*.glb) into a rigged,
animated and web-optimised character.

Pipeline
--------
1. import the 70 MB / 2M tris GLB and apply transforms
2. decimate to ~6 % (~120k tris) keeping UVs
3. build a 19-bone armature (root, hips, spine, chest, neck, gaze_ctrl, head, arms, legs)
4. compute smooth procedural skin weights from anatomical zones (numpy)
5. pose the arms down into a relaxed stance, bake it as the new rest pose
6. author actions: Idle, LookAround (gaze exploration), Wave
7. shrink the 4K textures (2K base colour, 1K normal + metal/rough, JPEG)
8. render preview checks, save .blend and export the web GLB

Run:  blender --background --factory-startup --python scripts/rig_ai_duck.py
"""
import json
import math
import os
import struct
import sys
import tempfile
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)                      # blender_duck/
REPO = os.path.dirname(PROJECT)                      # portfolio/
SOURCE = os.path.join(REPO, "public", "3d", "20261217133104_3e8fd7b1.glb")
OUT_GLB = os.path.join(REPO, "public", "3d", "duck_rigged.glb")
OUT_BLEND = os.path.join(PROJECT, "models", "ai_duck_rigged.blend")
PREVIEW_DIR = os.path.join(PROJECT, "renders")

# 0.10 (~200k tris) keeps the jacket folds clean; lower ratios make collapsed cloth folds
# self-intersect and show dark speckles on the orange fleece.
DECIMATE_RATIO = 0.10
TEX_BASE = 2048
TEX_OTHER = 1024
FPS = 24

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))


def log(*a):
    print("[rig_ai_duck]", *a, flush=True)


# ---------------------------------------------------------------------------
# armature definition (Blender coords: Z up, character faces -Y, height 1.087)
# ---------------------------------------------------------------------------
BONES = [
    ("root", (0, 0, 0), (0, 0, 0.09), None, False),
    ("hips", (0, 0.0, 0.42), (0, 0.0, 0.50), "root", False),
    ("spine", (0, 0.0, 0.50), (0, 0.0, 0.585), "hips", True),
    ("chest", (0, 0.0, 0.585), (0, 0.0, 0.70), "spine", True),
    ("neck", (0, -0.005, 0.715), (0, -0.005, 0.775), "chest", False),
    ("gaze_ctrl", (0, -0.005, 0.775), (0, -0.005, 0.805), "neck", True),
    ("head", (0, -0.005, 0.805), (0, -0.005, 1.00), "gaze_ctrl", True),
]
for _s, _x in (("L", 0.085), ("R", -0.085)):
    BONES.append((f"thigh.{_s}", (_x, 0.0, 0.43), (_x, 0.0, 0.255), "hips", False))
    BONES.append((f"shin.{_s}", (_x, 0.0, 0.255), (_x, 0.0, 0.085), f"thigh.{_s}", True))
    BONES.append((f"foot.{_s}", (_x, 0.0, 0.085), (_x, -0.13, 0.02), f"shin.{_s}", True))
for _s, _sign in (("L", 1.0), ("R", -1.0)):
    BONES.append((f"upper_arm.{_s}", (_sign * 0.115, -0.02, 0.655), (_sign * 0.235, -0.02, 0.655), "chest", False))
    BONES.append((f"forearm.{_s}", (_sign * 0.235, -0.02, 0.655), (_sign * 0.345, -0.02, 0.655), f"upper_arm.{_s}", True))
    BONES.append((f"hand.{_s}", (_sign * 0.345, -0.02, 0.655), (_sign * 0.44, -0.02, 0.655), f"forearm.{_s}", True))
BONE_ORDER = [b[0] for b in BONES]
DEFORM_BONES = [b for b in BONE_ORDER if b != "gaze_ctrl"]


def ss(a, b, v):
    """Smoothstep from a to b (numpy arrays)."""
    t = np.clip((v - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def compute_weights(co):
    """co: (N,3) vertex positions -> dict[bone] = (N,) weights (already normalised)."""
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    n = len(co)
    w = {}

    # ---- arm chain (T-pose, arms along +/-X around z = 0.655) ----
    arm_gate = 1.0 - ss(0.735, 0.795, z)
    arm_mask = ss(0.10, 0.165, ax) * arm_gate
    upper_f = 1.0 - ss(0.215, 0.265, ax)
    fore_f = ss(0.215, 0.265, ax) * (1.0 - ss(0.325, 0.37, ax))
    hand_f = ss(0.325, 0.37, ax)
    is_l = ss(-0.02, 0.02, x)
    is_r = 1.0 - is_l

    # ---- torso / neck / head chain ----
    t_hips = 1.0 - ss(0.47, 0.53, z)
    t_spine = ss(0.47, 0.53, z) * (1.0 - ss(0.555, 0.615, z))
    t_chest = ss(0.555, 0.615, z) * (1.0 - ss(0.70, 0.75, z))
    t_neck = ss(0.70, 0.75, z) * (1.0 - ss(0.775, 0.815, z))
    t_head = ss(0.775, 0.815, z)

    # ---- leg chain ----
    leg_mask = 1.0 - ss(0.39, 0.445, z)
    l_foot = 1.0 - ss(0.075, 0.115, z)
    l_thigh = ss(0.225, 0.29, z) * (1.0 - l_foot)
    l_shin = np.clip((1.0 - l_foot) - l_thigh, 0.0, 1.0)

    def put(name, arr):
        w[name] = arr

    # torso chain scaled by (1 - arm_mask) and (1 - leg_mask)
    body = (1.0 - arm_mask) * (1.0 - leg_mask)
    put("hips", body * t_hips)
    put("spine", body * t_spine)
    put("chest", body * t_chest)
    put("neck", body * t_neck)
    put("head", body * t_head)

    # arms
    armw = arm_mask * (1.0 - leg_mask)
    put("upper_arm.L", armw * upper_f * is_l)
    put("forearm.L", armw * fore_f * is_l)
    put("hand.L", armw * hand_f * is_l)
    put("upper_arm.R", armw * upper_f * is_r)
    put("forearm.R", armw * fore_f * is_r)
    put("hand.R", armw * hand_f * is_r)

    # legs
    legw = leg_mask * (1.0 - arm_mask * 0.0)  # legs never overlap arms
    put("thigh.L", leg_mask * l_thigh * is_l)
    put("shin.L", leg_mask * l_shin * is_l)
    put("foot.L", leg_mask * l_foot * is_l)
    put("thigh.R", leg_mask * l_thigh * is_r)
    put("shin.R", leg_mask * l_shin * is_r)
    put("foot.R", leg_mask * l_foot * is_r)

    # normalise
    total = np.zeros(n, dtype=np.float32)
    for v in w.values():
        total += v
    tiny = total < 1e-6
    w["root"] = tiny.astype(np.float32) if tiny.any() else np.zeros(n, dtype=np.float32)
    total = total + w["root"]
    for k in w:
        w[k] = (w[k] / total).astype(np.float32)
    return w


def relax_hands(co):
    """Relax the open AI hands (T-pose, fingers along +/-X, palm facing -Y) into natural
    hanging hands: fingers stay visible and separate but curve gently toward the palm,
    the fan spread is slightly narrowed and the thumb relaxes inward.

    Works on a copy of the vertex coordinates; relies on the hand landmarks of this model:
    wrist ~x=0.345, knuckle line ~x=0.393, fingers x in [0.393, 0.45] / z in [0.60, 0.68],
    thumb x in [0.35, 0.40] / z in [0.688, 0.73].
    """
    out = co.copy()
    for sgn in (1.0, -1.0):  # +1 = left hand (+X), -1 = right hand (mirrored)
        x = out[:, 0] * sgn
        y = out[:, 1].copy()
        z = out[:, 2].copy()

        # ---- fingers: gentle relaxed curl (~48 deg at the tips) + slight closing of the fan ----
        x0, yc, L = 0.392, -0.032, 0.060
        zc = 0.641
        fingers = (x >= 0.386) & (x <= 0.462) & (z > 0.585) & (z < 0.684) & (y > -0.11) & (y < 0.03)
        dx = x[fingers] - x0
        dy = y[fingers] - yc
        d = np.clip(dx / L, 0.0, 1.25)
        theta = 0.84 * np.clip(d, 0.0, 1.15) ** 1.2            # soft curl, fingers clearly visible
        g = 1.0 - 0.22 * np.clip(d, 0.0, 1.0) ** 0.8           # narrow the spread a little, keep gaps
        ct, st = np.cos(theta), np.sin(theta)
        x[fingers] = x0 + dx * ct + dy * st
        y[fingers] = yc - dx * st + dy * ct
        z[fingers] = zc + (z[fingers] - zc) * g

        # ---- thumb: relax slightly forward / inward ----
        thumb = (x > 0.340) & (x < 0.412) & (z >= 0.684) & (z < 0.745) & (y > -0.11) & (y < 0.03)
        w = np.clip((z[thumb] - 0.688) / 0.020, 0.0, 1.0)
        T = np.array([0.378, -0.038, 0.694])
        px = x[thumb] - T[0]
        py = y[thumb] - T[1]
        pz = z[thumb] - T[2]
        a = 0.42 * w
        ca, sa = np.cos(a), np.sin(a)
        ry = py * ca - pz * sa
        rz = py * sa + pz * ca
        b = 0.16 * w
        cb, sb = np.cos(b), np.sin(b)
        rx = px * cb - ry * sb
        ry2 = px * sb + ry * cb
        x[thumb] = T[0] + rx
        y[thumb] = T[1] + ry2
        z[thumb] = T[2] + rz

        out[:, 0] = x * sgn
        out[:, 1] = y
        out[:, 2] = z
    return out


def pointing_left_hand(co):
    """T-pose coordinates with the LEFT hand pointing: index finger straight, middle + little
    fingers and thumb curled into the palm (same curl math as close_hands)."""
    out = co.copy()
    x = out[:, 0].copy()
    y = out[:, 1].copy()
    z = out[:, 2].copy()
    x0, yc, L = 0.392, -0.032, 0.060
    # ---- middle + lower fingers: retract them into the knuckles (compact folded stub, no ribbons) ----
    fingers = (x >= 0.380) & (x <= 0.462) & (z > 0.585) & (z < 0.647) & (y > -0.11) & (y < 0.03)
    zc = 0.631
    w = np.clip((x[fingers] - 0.380) / 0.020, 0.0, 1.0)
    w = w * w * (3.0 - 2.0 * w)                       # smooth blend from the palm
    x[fingers] = x[fingers] - (x[fingers] - x0) * 0.82 * w        # pull tips back to the knuckle line
    z[fingers] = z[fingers] + (zc - z[fingers]) * 0.60 * w        # stack them into one compact knuckle
    y[fingers] = y[fingers] + (yc - y[fingers]) * 0.30 * w        # flatten slightly into the palm
    # ---- thumb: rest it forward against the side of the hand (no hitchhiker spike) ----
    thumb = (x > 0.340) & (x < 0.412) & (z >= 0.684) & (z < 0.745) & (y > -0.11) & (y < 0.03)
    w = np.clip((z[thumb] - 0.688) / 0.020, 0.0, 1.0)
    T = np.array([0.378, -0.038, 0.694])
    px = x[thumb] - T[0]
    py = y[thumb] - T[1]
    pz = z[thumb] - T[2]
    a = 0.80 * w
    ca, sa = np.cos(a), np.sin(a)
    ry = py * ca - pz * sa
    rz = py * sa + pz * ca
    b = 0.30 * w
    cb, sb = np.cos(b), np.sin(b)
    rx = px * cb - ry * sb
    ry2 = px * sb + ry * cb
    x[thumb] = T[0] + rx
    y[thumb] = T[1] + ry2
    z[thumb] = T[2] + rz
    # ---- index finger (top finger, z >= 0.647): keep straight, only tidy it slightly downward ----
    idx = (x >= 0.386) & (x <= 0.462) & (z >= 0.647) & (z < 0.684) & (y > -0.11) & (y < 0.03)
    dxi = np.clip((x[idx] - x0) / L, 0.0, 1.25)
    w_i = np.clip((z[idx] - 0.647) / 0.012, 0.0, 1.0)  # only the index cluster, not the middle finger edge
    z[idx] = z[idx] - 0.010 * np.clip(dxi, 0.0, 1.0) * w_i
    out[:, 0] = x
    out[:, 1] = y
    out[:, 2] = z
    return out


def chain_local_quats(rig, targets):
    """Local pose quaternions that aim a chain of bones along world directions.

    targets: [(bone_name, world_direction), ...] in parent->child order.
    Returns (local_quats_by_bone, accumulated_world_rotation_quaternion)."""
    T = Quaternion((1, 0, 0, 0))
    out = {}
    for name, d in targets:
        pb = rig.pose.bones[name]
        R = pb.bone.matrix_local.to_3x3()
        rest_dir = (pb.bone.tail_local - pb.bone.head_local).normalized()
        d_local = T.inverted() @ Vector(d).normalized()
        A = rest_dir.rotation_difference(d_local)
        out[name] = (R.inverted() @ A.to_matrix() @ R).to_quaternion()
        T = T @ A
    return out, T


def hand_world_quat(rig, T_parent, f, p):
    """Local quaternion for hand.L that gives it an absolute world orientation:
    fingers along f, palm normal along p (both world directions, rest = T-pose hand along +X)."""
    f = Vector(f).normalized()
    p0 = Vector(p)
    p = (p0 - f * p0.dot(f)).normalized()
    t = p.cross(f)  # thumb side
    Qw = Matrix(((f.x, -p.x, t.x), (f.y, -p.y, t.y), (f.z, -p.z, t.z)))
    R = rig.pose.bones["hand.L"].bone.matrix_local.to_3x3()
    try:
        Rt = bpy.types.Bone.MatrixFromAxisRoll(Vector((1, 0, 0)), 0.0).to_3x3()
    except Exception:
        Rt = Matrix(((0, -1, 0), (1, 0, 0), (0, 0, 1)))
    return (R.inverted() @ T_parent.to_matrix().inverted() @ Qw @ Rt).to_quaternion()


def solve_elbow(S, W, L1, L2, pole):
    """Two-bone IK: shoulder S, wrist target W, pole vector hint -> elbow position."""
    S, W, pole = Vector(S), Vector(W), Vector(pole)
    delta = W - S
    d = min(delta.length, (L1 + L2) * 0.999)
    u = delta.normalized()
    a = (L1 * L1 - L2 * L2 + d * d) / (2.0 * d)
    h = math.sqrt(max(L1 * L1 - a * a, 0.0))
    p = pole - u * pole.dot(u)
    v = p.normalized() if p.length > 1e-6 else Vector((1, 0, 0))
    return S + u * a + v * h


def shaka_left_hand(co):
    """T-pose coordinates with the LEFT hand doing the 'call me' / shaka sign:
    thumb and little finger stay extended, index + middle fingers retract into the knuckles."""
    out = co.copy()
    x = out[:, 0].copy()
    y = out[:, 1].copy()
    z = out[:, 2].copy()
    x0, yc = 0.392, -0.032
    # index + middle fingers (z between the pinky and the thumb) -> compact folded stub
    fingers = (x >= 0.380) & (x <= 0.462) & (z >= 0.630) & (z < 0.684) & (y > -0.11) & (y < 0.03)
    zc = 0.652
    w = np.clip((x[fingers] - 0.380) / 0.020, 0.0, 1.0)
    w = w * w * (3.0 - 2.0 * w)
    x[fingers] = x[fingers] - (x[fingers] - x0) * 0.82 * w
    z[fingers] = z[fingers] + (zc - z[fingers]) * 0.62 * w
    y[fingers] = y[fingers] + (yc - y[fingers]) * 0.30 * w
    # pinky (z < 0.630) and thumb (z >= 0.684) are left untouched -> both stay extended
    out[:, 0] = x
    out[:, 1] = y
    out[:, 2] = z
    return out


def q_axis(pb, axis, angle):
    r = pb.bone.matrix_local.to_3x3()
    local_axis = (r.inverted() @ Vector(axis)).normalized()
    return Quaternion(local_axis, angle)


def apply_and_key(rig, frame, rots=None, hips_dz=0.0, override=None):
    rots = rots or {}
    override = override or {}
    for pb in rig.pose.bones:
        if pb.name in ("gaze_ctrl", "root"):
            continue
        if pb.name in override:
            q = override[pb.name].copy()
        else:
            q = Quaternion((1, 0, 0, 0))
            for axis, angle in rots.get(pb.name, []):
                q = q @ q_axis(pb, axis, angle)
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    hips = rig.pose.bones["hips"]
    hips.location = Vector((0.0, hips_dz, 0.0))  # local Y == world Z (up)
    hips.keyframe_insert("location", frame=frame)


def iter_fcurves(act):
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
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
        if pb.name in ("gaze_ctrl", "root"):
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


def build_actions(rig):
    # ---------------- IDLE (4 s loop) ----------------
    act = new_action(rig, "Idle")

    def idle_pose(frame, dz, sp_x, sp_y, head, jaw_unused, arm, fore, hip_x):
        rots = {
            "spine": [(X, sp_x), (Z, sp_y)],
            "chest": [(X, sp_x * 0.5)],
            "neck": [(X, -sp_x * 0.3)],
            "head": [(X, head[0]), (Z, head[1]), (Y, head[2])],
            "hips": [(Y, hip_x)],
            "upper_arm.L": [(X, arm), (Y, 0.025)],
            "upper_arm.R": [(X, -arm), (Y, -0.025)],
            "forearm.L": [(X, fore)],
            "forearm.R": [(X, -fore * 0.7)],
        }
        apply_and_key(rig, frame, rots, hips_dz=dz)

    idle_pose(1, 0.0, 0.012, 0.0, (-0.015, 0.0, 0.012), 0, 0.0, -0.02, 0.0)
    idle_pose(25, 0.004, -0.018, 0.012, (-0.035, 0.04, -0.02), 0, -0.025, -0.045, 0.012)
    idle_pose(49, 0.0, 0.016, 0.0, (0.03, -0.02, 0.018), 0, 0.012, -0.015, 0.0)
    idle_pose(73, 0.004, -0.012, -0.012, (-0.01, 0.035, -0.025), 0, -0.02, -0.04, -0.012)
    idle_pose(97, 0.0, 0.012, 0.0, (-0.015, 0.0, 0.012), 0, 0.0, -0.02, 0.0)
    finish_action(act, 1, 97)

    # ---------------- LOOK AROUND (10 s loop) ----------------
    act = new_action(rig, "LookAround")

    def look_pose(frame, yaw, pitch=0.0, roll=0.0, neck_share=0.35, sway=0.0):
        rots = {
            "neck": [(Z, yaw * neck_share), (X, pitch * 0.40), (Y, roll * 0.35)],
            "head": [(Z, yaw * (1 - neck_share)), (X, pitch * 0.60), (Y, roll)],
            "upper_arm.L": [(X, sway), (Y, 0.02)],
            "upper_arm.R": [(X, -sway), (Y, -0.02)],
            "spine": [(Z, yaw * 0.05)],
        }
        apply_and_key(rig, frame, rots, hips_dz=0.0)

    keys = [
        (1, 0.000, 0.000, 0.000, 0.000),
        (14, -0.025, -0.008, 0.004, 0.002),
        (30, 0.240, 0.012, -0.018, 0.006),
        (48, 0.580, 0.028, -0.042, 0.010),
        (66, 0.612, 0.036, -0.046, 0.008),
        (84, 0.585, 0.020, -0.040, 0.005),
        (100, 0.270, 0.004, -0.018, 0.002),
        (116, 0.015, -0.006, 0.008, 0.000),
        (132, 0.000, 0.006, 0.000, -0.002),
        (146, 0.028, -0.004, 0.004, -0.002),
        (162, -0.260, 0.010, 0.018, -0.006),
        (180, -0.580, 0.024, 0.042, -0.010),
        (198, -0.612, 0.032, 0.046, -0.008),
        (214, -0.575, 0.016, 0.038, -0.005),
        (228, -0.220, 0.002, 0.015, -0.002),
        (241, 0.000, 0.000, 0.000, 0.000),
    ]
    for frame, yaw, pitch, roll, sway in keys:
        look_pose(frame, yaw, pitch, roll, sway=sway)
    finish_action(act, 1, 241)

    # ---------------- LOOK LEFT + NOD "yes, that one" + POINT with the left hand (5.5 s) ----------
    act = new_action(rig, "LeftNod")
    # Left arm raised across the chest aiming to the LEFT OF THE SCREEN (the duck's own right).
    # The relaxed hand stays aligned with the forearm (no wrist twist -> no candy-wrapper), so the
    # whole cartoon glove is visible: palm towards the viewer, fingers pointing left and slightly up,
    # like saying "look at that over there". Relative to the relaxed rest pose of the rig.
    POINT, _t = chain_local_quats(rig, [
        ("upper_arm.L", (0.10, -0.97, -0.20)),
        ("forearm.L", (-0.89, -0.38, 0.26)),
        ("hand.L", (-0.89, -0.38, 0.26)),
    ])
    log("pointing quats:", {k: [round(x, 3) for x in v] for k, v in POINT.items()})

    def ack_pose(frame, yaw, pitch, roll, dz=0.0, sway=0.0, point=0.0):
        rots = {
            "spine": [(Z, yaw * 0.06), (X, 0.006 + abs(pitch) * 0.04)],
            "chest": [(Z, yaw * 0.10), (X, pitch * 0.12)],
            "neck": [(Z, yaw * 0.36), (X, pitch * 0.30), (Y, roll * 0.30)],
            "head": [(Z, yaw * 0.64), (X, pitch * 0.70), (Y, roll * 0.70)],
            "upper_arm.R": [(X, -sway), (Y, -0.02)],
            "forearm.R": [(X, -0.015)],
        }
        ident = Quaternion((1, 0, 0, 0))
        override = {name: ident.slerp(q, point) for name, q in POINT.items()}
        apply_and_key(rig, frame, rots, hips_dz=dz, override=override)

    # (frame, yaw, pitch, roll, dz, sway, point)   yaw + = izquierda del pato, pitch + = abajo
    ack = [
        (1, 0.000, 0.000, 0.000, 0.000, 0.000, 0.00),    # neutro
        (6, -0.035, 0.022, -0.010, -0.001, 0.000, 0.00),  # pequena anticipacion
        (14, 0.300, -0.020, 0.020, 0.000, 0.004, 0.22),   # gira hacia la izquierda y empieza a levantar el brazo
        (22, 0.560, -0.055, 0.045, 0.000, 0.008, 0.80),   # mira y senala a la izquierda
        (28, 0.600, -0.045, 0.052, 0.000, 0.008, 0.98),   # sostiene / descubre
        (34, 0.585, -0.035, 0.055, 0.000, 0.006, 1.00),
        # asentimiento 1
        (40, 0.575, 0.150, 0.045, -0.002, 0.004, 1.00),
        (46, 0.585, -0.060, 0.058, 0.001, 0.007, 1.00),
        # asentimiento 2 (un poco mas marcado)
        (52, 0.570, 0.180, 0.048, -0.003, 0.003, 1.00),
        (58, 0.585, -0.055, 0.062, 0.001, 0.007, 1.00),
        # asentimiento 3 (mas suave)
        (64, 0.578, 0.135, 0.050, -0.002, 0.004, 1.00),
        (70, 0.590, -0.030, 0.058, 0.001, 0.006, 1.00),
        # confirmacion: barbilla ligeramente arriba, cabeza ladeada, sigue senalando
        (78, 0.595, -0.045, 0.065, 0.000, 0.006, 1.00),
        (84, 0.590, -0.030, 0.060, 0.000, 0.005, 1.00),
        # regreso suave al centro (baja el brazo)
        (96, 0.340, -0.010, 0.032, 0.000, 0.003, 0.55),
        (106, 0.070, 0.010, 0.006, 0.000, 0.000, 0.14),
        (112, -0.018, 0.004, -0.004, 0.000, -0.001, 0.02),  # ligerisimo rebote
        (118, 0.004, 0.000, 0.000, 0.000, 0.000, 0.00),
        (133, 0.000, 0.000, 0.000, 0.000, 0.000, 0.00),   # fin = inicio
    ]
    # NOTE: the gesture looks and points to the LEFT OF THE SCREEN (the duck's own right,
    # yaw < 0 and arm aimed at -X): signs are flipped on yaw/roll/sway.
    for frame, yaw, pitch, roll, dz, sway, point in ack:
        ack_pose(frame, -yaw, pitch, -roll, dz=dz, sway=-sway, point=point)
    finish_action(act, 1, 133)

    # ---------------- CALL ME: shaka hand (thumb + little finger) raised to the ear (5 s, one-shot) ---
    act = new_action(rig, "CallMe")
    ub = rig.pose.bones["upper_arm.L"]
    fb0 = rig.pose.bones["forearm.L"]
    S = ub.bone.head_local.copy()
    L1 = (ub.bone.tail_local - ub.bone.head_local).length
    L2 = (fb0.bone.tail_local - fb0.bone.head_local).length
    W = Vector((0.180, -0.090, 0.808))                     # wrist right beside the left cheek / ear
    E = solve_elbow(S, W, L1, L2, (1.0, 0.25, -0.45))      # elbow out, slightly forward and down
    CALL, T_call = chain_local_quats(rig, [("upper_arm.L", E - S), ("forearm.L", W - E)])
    # absolute hand orientation: fingers up, palm facing the viewer (thumb toward the ear, pinky out)
    CALL["hand.L"] = hand_world_quat(rig, T_call, (-0.10, -0.15, 0.98), (0.10, -0.98, -0.12))
    log("call-me pose: elbow %s wrist %s" % ([round(v, 3) for v in E], [round(v, 3) for v in W]))

    def call_pose(frame, yaw, pitch, roll, s, dz=0.0, sway=0.0):
        rots = {
            "spine": [(Z, yaw * 0.06), (X, 0.006 + abs(pitch) * 0.03)],
            "chest": [(Z, yaw * 0.10), (X, pitch * 0.10)],
            "neck": [(Z, yaw * 0.36), (X, pitch * 0.30), (Y, roll * 0.30)],
            "head": [(Z, yaw * 0.64), (X, pitch * 0.70), (Y, roll * 0.70)],
            "upper_arm.R": [(X, -sway), (Y, -0.025)],
            "forearm.R": [(X, -0.02)],
        }
        ident = Quaternion((1, 0, 0, 0))
        override = {name: ident.slerp(q, s) for name, q in CALL.items()}
        apply_and_key(rig, frame, rots, hips_dz=dz, override=override)

    # (frame, yaw, pitch, roll, s, dz, sway)  roll + = cabeza inclinada hacia su izquierda (la mano)
    call_keys = [
        (1, 0.000, 0.000, 0.000, 0.00, 0.000, 0.000),
        (8, -0.015, 0.010, -0.008, 0.12, -0.001, 0.000),   # pequena anticipacion
        (18, 0.050, -0.010, 0.060, 0.72, 0.000, 0.004),    # sube la mano hacia el oido
        (26, 0.085, -0.030, 0.125, 0.97, 0.000, 0.006),    # postura de llamada
        (34, 0.095, 0.020, 0.150, 1.00, -0.001, 0.006),    # cabeceo jugueton 1
        (42, 0.090, -0.035, 0.135, 1.00, 0.001, 0.006),
        (50, 0.095, 0.045, 0.155, 1.00, -0.002, 0.005),    # cabeceo 2
        (58, 0.090, -0.020, 0.140, 1.00, 0.001, 0.005),
        (66, 0.092, 0.030, 0.150, 1.00, -0.001, 0.005),
        (76, 0.090, -0.015, 0.142, 1.00, 0.000, 0.005),    # sostiene
        (84, 0.085, -0.025, 0.135, 1.00, 0.000, 0.004),
        (94, 0.050, -0.005, 0.075, 0.62, 0.000, 0.002),    # baja la mano
        (106, 0.015, 0.006, 0.022, 0.16, 0.000, 0.000),
        (114, -0.006, 0.002, -0.006, 0.02, 0.000, 0.000),  # rebote minimo
        (121, 0.000, 0.000, 0.000, 0.00, 0.000, 0.000),    # fin = inicio
    ]
    for frame, yaw, pitch, roll, s, dz, sway in call_keys:
        call_pose(frame, yaw, pitch, roll, s, dz=dz, sway=sway)
    finish_action(act, 1, 121)

    set_active_action(rig, "Idle")
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start = 0
    sc.frame_end = 96
    sc.frame_set(0)
    # sanity check: how far the head turns at the two extremes of LookAround
    yaw_check = {}
    set_active_action(rig, "LookAround")
    for fr in (47, 179):
        sc.frame_set(fr)
        bpy.context.view_layer.update()
        axis = rig.pose.bones["head"].matrix.to_3x3() @ Vector((1, 0, 0))
        yaw_check[fr] = round(math.degrees(math.atan2(axis.y, axis.x)), 2)
    set_active_action(rig, "Idle")
    sc.frame_set(0)
    log("LookAround head yaw degrees (frame 47 left / 179 right):", yaw_check)
    return {n: [float(bpy.data.actions[n].frame_start), float(bpy.data.actions[n].frame_end)] for n in ("Idle", "LookAround", "LeftNod", "CallMe")}


def build_morph_action(mesh_obj, key_name, action_name, keys0):
    """Shape-key action for a morph target. keys0 = [(frame_0_based, value), ...].
    (The glTF exporter writes shape-key animation as a separate animation whose name starts
    with `action_name`; merge_glb_animation() appends its channels to the armature animation.)"""
    keys = mesh_obj.data.shape_keys
    sk = keys.key_blocks[key_name]
    keys.animation_data_create()
    old = bpy.data.actions.get(action_name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(action_name)
    act.use_fake_user = True
    keys.animation_data.action = act
    for fr, val in keys0:
        sk.value = val
        sk.keyframe_insert("value", frame=fr)
    for fc in iter_fcurves(act):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"
        fc.update()
    sk.value = 0.0
    return act


def merge_glb_animation(path, extra_prefix, target_name):
    """Merge the sampled channels of animation `extra_prefix*` into `target_name` inside a GLB.

    Blender's glTF exporter writes shape-key animation as a separate animation (actions need
    unique names), so the morph-weight channels are appended to the armature animation here."""
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, total = struct.unpack_from("<4sII", data, 0)
    jlen, jtype = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + jlen].decode("utf-8"))
    rest = data[20 + jlen:]  # BIN chunk untouched
    anims = gltf.get("animations", [])
    target = next((a for a in anims if a.get("name") == target_name), None)
    extra = next((a for a in anims if (a.get("name") or "").startswith(extra_prefix)), None)
    if target is None or extra is None:
        return False
    offset = len(target["samplers"])
    for ch in extra["channels"]:
        ch["sampler"] = ch["sampler"] + offset
    target["samplers"].extend(extra["samplers"])
    target["channels"].extend(extra["channels"])
    gltf["animations"] = [a for a in anims if a is not extra]
    js = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    out = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + len(rest))
    out += struct.pack("<I4s", len(js), b"JSON") + js + rest
    with open(path, "wb") as f:
        f.write(out)
    return True


# ---------------------------------------------------------------------------
# main pipeline
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "AIDuckStudio"

    log("importing", SOURCE)
    bpy.ops.import_scene.gltf(filepath=SOURCE)
    mesh_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    for o in bpy.context.selected_objects:
        o.select_set(False)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    mesh_obj.name = "Duck_Mesh"
    mesh_obj.data.name = "Duck_MeshData"
    me = mesh_obj.data
    log("imported: verts=%d tris=%d" % (len(me.vertices), len(me.polygons)))

    # ---- 1. decimate for the web ------------------------------------------------
    mod = mesh_obj.modifiers.new("Decimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = DECIMATE_RATIO
    bpy.ops.object.modifier_apply(modifier=mod.name)
    me = mesh_obj.data
    # uniform smooth shading: drop imported custom split normals and shade every face smooth
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception as exc:
        log("custom split normals clear skipped:", exc)
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    log("decimated: verts=%d faces=%d" % (len(me.vertices), len(me.polygons)))

    # ---- 2. armature ---------------------------------------------------------------
    arm = bpy.data.armatures.new("Duck_RigData")
    rig = bpy.data.objects.new("Duck_Rig", arm)
    sc.collection.objects.link(rig)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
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
    log("armature: %d bones" % len(arm.bones))

    # ---- 3. procedural skin weights ---------------------------------------------------
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)
    # weights are computed on the T-pose anatomy (straight fingers), then the hands are closed
    weights = compute_weights(co)
    closed = relax_hands(co)
    me.vertices.foreach_set("co", closed.ravel())
    me.update()
    moved = int((np.abs(closed - co).sum(axis=1) > 1e-5).sum())
    log("relaxed hands baked into the mesh (%d vertices softly curled, fingers visible)" % moved)
    # T-pose input for the 'ShakaL' morph target (relaxed hands everywhere, LEFT hand = shaka)
    shaka_t = shaka_left_hand(co)
    modified = np.abs(shaka_t - co).sum(axis=1) > 1e-6
    t_input = closed.copy()
    t_input[modified] = shaka_t[modified]
    log("shaka morph: %d left-hand vertices reshaped (thumb + little finger extended)" % int(modified.sum()))
    for bone in DEFORM_BONES:
        vg = mesh_obj.vertex_groups.new(name=bone)
        arr = weights[bone]
        idx = np.nonzero(arr > 0.002)[0]
        for i in idx:
            vg.add([int(i)], float(arr[i]), "REPLACE")
    amod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    amod.object = rig
    mesh_obj.parent = rig
    log("weights assigned to %d groups (avg influences %.2f)" % (len(DEFORM_BONES), float((sum((weights[b] > 0.002) for b in DEFORM_BONES)).mean())))

    # ---- 4. relaxed stance: arms hanging at the sides, palms facing INWARD, fists closed --------
    # T-pose hands have the palm facing -Y (forward) and fingers along +/-X. Lowering the arm
    # (rotation about world Y) keeps the palm facing forward, so we twist forearm+hand around the
    # arm axis (world X in T-pose) by ~87 deg: the palm then faces the thigh and the thumb forward.
    def set_pose(name, quats):
        pb = rig.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        q = Quaternion((1, 0, 0, 0))
        for axis, ang in quats:
            q = q @ q_axis(pb, axis, ang)
        pb.rotation_quaternion = q

    arm_down = 0.96  # rad (~55 deg): arms hang slightly away from the body so hands never clip the clothes
    for s, sgn in (("L", 1.0), ("R", -1.0)):
        set_pose(f"upper_arm.{s}", [(Y, sgn * arm_down), (Z, -sgn * 0.10)])
        set_pose(f"forearm.{s}", [(X, 0.40), (Y, sgn * 0.14)])   # 0.40 rad of forearm twist
        set_pose(f"hand.{s}", [(X, 1.12), (Y, sgn * 0.03)])      # + 1.12 rad wrist twist = palms inward
    bpy.context.view_layer.update()
    # linear-blend-skinning matrices of the relaxed pose (used to bake the ShakaL morph target)
    M_def = {pb.name: pb.matrix @ pb.bone.matrix_local.inverted() for pb in rig.pose.bones if pb.name != "gaze_ctrl"}
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.modifier_apply(modifier=amod.name)       # bake relaxed pose into the mesh
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)            # relaxed pose becomes the rest pose
    bpy.ops.object.mode_set(mode="OBJECT")
    # re-bind
    amod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    amod.object = rig
    mesh_obj.parent = rig
    mesh_obj.matrix_parent_inverse = rig.matrix_world.inverted()
    log("relaxed rest pose baked (arms down)")

    # ---- 4b. morph target 'ShakaL': LEFT hand with thumb + little finger extended (in rest pose space) ----
    def lbs(tco):
        res = np.zeros_like(tco)
        for b in DEFORM_BONES:
            w_b = weights[b]
            idx = np.nonzero(w_b > 0.001)[0]
            if len(idx) == 0:
                continue
            Mb = np.array(M_def[b], dtype=np.float64)
            pts = tco[idx].astype(np.float64) @ Mb[:3, :3].T + Mb[:3, 3]
            res[idx] += (pts * w_b[idx, None]).astype(np.float32)
        return res

    target_shaka = lbs(t_input)
    bpy.context.view_layer.objects.active = mesh_obj
    mesh_obj.shape_key_add(name="Basis", from_mix=False)
    sk = mesh_obj.shape_key_add(name="ShakaL", from_mix=False)
    sk.data.foreach_set("co", target_shaka.astype(np.float32).ravel())
    sk.value = 0.0
    me = mesh_obj.data
    me.update()
    log("morph target 'ShakaL' created (%d hand vertices differ from the relaxed hand)" % int((np.linalg.norm(target_shaka - lbs(closed), axis=1) > 0.005).sum()))

    # ---- 5. gaze custom properties + drivers (Blender-side parametric control) ----------
    rig["gaze_yaw"] = 0.0
    rig["gaze_pitch"] = 0.0
    try:
        rig.id_properties_ui("gaze_yaw").update(min=-1.0, max=1.0, description="Giro horizontal de la mirada (-1 derecha, +1 izquierda)")
        rig.id_properties_ui("gaze_pitch").update(min=-1.0, max=1.0, description="Inclinacion vertical (-1 abajo, +1 arriba)")
    except Exception:
        pass
    gpb = rig.pose.bones["gaze_ctrl"]
    for index, prop, factor in ((1, "gaze_yaw", 0.85), (0, "gaze_pitch", -0.40)):
        drv = gpb.driver_add("rotation_euler", index).driver
        drv.type = "SCRIPTED"
        var = drv.variables.new()
        var.name = "v"
        var.type = "SINGLE_PROP"
        var.targets[0].id_type = "OBJECT"
        var.targets[0].id = rig
        var.targets[0].data_path = '["%s"]' % prop
        drv.expression = "v * %.3f" % factor

    # ---- 6. actions -------------------------------------------------------------------------
    actions = build_actions(rig)
    # shaka morph is visible while the hand is raised to the ear during CallMe (0..120 frames)
    morph_action = build_morph_action(mesh_obj, "ShakaL", "CallMe_ShapeKey",
                                      [(0, 0.0), (6, 0.0), (11, 1.0), (89, 1.0), (99, 0.0), (120, 0.0)])
    bpy.context.scene.frame_set(0)
    log("actions:", actions, "| morph action:", morph_action.name)

    # ---- 7. texture optimisation (4K -> 2K base / 1K data maps, JPEG) ------------------------
    tmpdir = tempfile.mkdtemp(prefix="duck_ai_tex_")
    mat = me.materials[0]
    mat.name = "Duck_AI_PBR"
    # export as double-sided: three.js culls back faces of single-sided materials, which made the
    # thin glove fingers look like paper cut-outs, while Blender always draws both sides
    mat.use_backface_culling = False
    tex_nodes = [nd for nd in mat.node_tree.nodes if nd.type == "TEX_IMAGE" and nd.image is not None]
    report_tex = []
    for nd in tex_nodes:
        img = nd.image
        old_name = img.name
        is_base = img.colorspace_settings.name.lower().startswith("srgb")
        target = TEX_BASE if is_base else TEX_OTHER
        w0, h0 = img.size
        if max(w0, h0) > target:
            img.scale(target, target)
        path = os.path.join(tmpdir, ("%s_%d.jpg" % (old_name, target)))
        img.filepath_raw = path
        img.file_format = "JPEG"
        img.save()
        new_img = bpy.data.images.load(path)
        new_img.name = old_name + "_web"
        new_img.colorspace_settings.name = "sRGB" if is_base else "Non-Color"
        nd.image = new_img
        try:
            if img.users == 0:
                bpy.data.images.remove(img)
        except Exception:
            pass
        report_tex.append((old_name, target, os.path.getsize(path) // 1024))
    log("textures:", report_tex)

    # ---- 8. preview studio (not exported) --------------------------------------------------------
    studio = bpy.data.collections.new("Studio_Preview")
    sc.collection.children.link(studio)
    world = bpy.data.worlds.new("PreviewWorld")
    sc.world = world
    world.use_nodes = True
    bg = next(nd for nd in world.node_tree.nodes if nd.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.05, 0.05, 0.055, 1.0)
    bg.inputs["Strength"].default_value = 1.0

    def area(name, loc, energy, size, color, target=(0, 0, 0.56)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        studio.objects.link(lo)
        lo.location = Vector(loc)
        d = Vector(target) - lo.location
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return lo

    area("Key", (-1.6, -2.4, 2.1), 160, 2.0, (1.0, 0.96, 0.9))
    area("Fill", (2.1, -1.7, 1.1), 55, 1.8, (0.88, 0.93, 1.0))
    area("Rim", (0.9, 2.2, 1.9), 110, 1.5, (1.0, 0.9, 0.78))
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 58
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    studio.objects.link(cam)
    cam.location = Vector((0.42, -2.68, 0.80))
    cam.rotation_euler = (Vector((0, 0, 0.56)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x = 720
    sc.render.resolution_y = 900
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    try:
        sc.eevee.taa_render_samples = 24
        sc.eevee.use_raytracing = True
    except Exception:
        pass

    def render(name, frame=None, action=None):
        if action:
            set_active_action(rig, action)
        if frame is not None:
            sc.frame_set(frame)
        bpy.context.view_layer.update()
        path = os.path.join(PREVIEW_DIR, name)
        sc.render.filepath = path
        sc.render.image_settings.file_format = "PNG"
        bpy.ops.render.render(write_still=True)
        return path

    previews = []
    set_active_action(rig, "Idle")
    previews.append(render("ai_duck_rest.png", frame=0))
    previews.append(render("ai_duck_look_left.png", frame=47, action="LookAround"))
    previews.append(render("ai_duck_look_right.png", frame=179, action="LookAround"))
    # LeftNod: sosteniendo la mirada a la izquierda (f27) y en el punto bajo del asentimiento (f51)
    previews.append(render("ai_duck_leftnod_look.png", frame=27, action="LeftNod"))
    previews.append(render("ai_duck_leftnod_nod.png", frame=51, action="LeftNod"))
    # close-up of the pointing hand from the web viewer angle
    cam_hold = (cam.location.copy(), cam.rotation_euler.copy())
    cam.data.lens = 88.0
    cam.location = Vector((0.28, -1.25, 0.82))
    cam.rotation_euler = (Vector((-0.015, -0.15, 0.655)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    previews.append(render("ai_duck_leftnod_point_closeup.png", frame=27, action="LeftNod"))
    cam.location, cam.rotation_euler = cam_hold
    cam.data.lens = 58.0
    # CallMe (shaka at the ear): full body + close-up
    previews.append(render("ai_duck_callme.png", frame=49, action="CallMe"))
    cam_hold = (cam.location.copy(), cam.rotation_euler.copy())
    cam.data.lens = 88.0
    cam.location = Vector((0.44, -1.25, 1.00))
    cam.rotation_euler = (Vector((0.09, -0.06, 0.80)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    previews.append(render("ai_duck_callme_closeup.png", frame=49, action="CallMe"))
    cam.location, cam.rotation_euler = cam_hold
    cam.data.lens = 58.0
    wave_prev = os.path.join(PREVIEW_DIR, "ai_duck_wave.png")
    if os.path.exists(wave_prev):
        os.remove(wave_prev)
    set_active_action(rig, "Idle")
    sc.frame_set(0)

    # ---- 9. save .blend + export GLB ----------------------------------------------------------------
    for o in bpy.context.selected_objects:
        o.select_set(False)
    mesh_obj.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig

    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        use_selection=True,
        export_apply=False,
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
        export_image_format="AUTO",
    )
    # merge the shape-key animation channels of CallMe into the armature CallMe animation
    merged = merge_glb_animation(OUT_GLB, "CallMe_ShapeKey", "CallMe")
    log("CallMe morph animation merged:", merged)

    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    try:
        bpy.context.preferences.filepaths.save_version = 0
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)

    # ---- 10. inspect GLB -----------------------------------------------------------------------------
    with open(OUT_GLB, "rb") as f:
        data = f.read()
    cl, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + cl].decode("utf-8"))
    anims = []
    for a in gltf.get("animations", []):
        dur = 0.0
        for s in a.get("samplers", []):
            acc = gltf["accessors"][s["input"]]
            dur = max(dur, float(acc.get("max", [0])[0]))
        weight_ch = sum(1 for c in a.get("channels", []) if c.get("target", {}).get("path") == "weights")
        anims.append({"name": a.get("name"), "duration_s": round(dur, 3), "channels": len(a.get("channels", [])),
                      "weight_channels": weight_ch})
    morph_targets = len(gltf["meshes"][0]["primitives"][0].get("targets", []) or [])
    summary = {
        "morph_targets": morph_targets,
        "morph_names": gltf["meshes"][0].get("extras", {}).get("targetNames"),
        "glb": OUT_GLB,
        "glb_mb": round(os.path.getsize(OUT_GLB) / 1048576, 2),
        "blend_mb": round(os.path.getsize(OUT_BLEND) / 1048576, 2),
        "mesh_verts": len(me.vertices),
        "mesh_tris": len(me.polygons),
        "joints": len(gltf["skins"][0]["joints"]) if gltf.get("skins") else 0,
        "meshes": len(gltf.get("meshes", [])),
        "materials": len(gltf.get("materials", [])),
        "images": [(im.get("name"), gltf["bufferViews"][im["bufferView"]]["byteLength"] // 1024) for im in gltf.get("images", [])],
        "animations": anims,
        "textures": report_tex,
        "previews": previews,
        "seconds": round(time.time() - t0, 1),
    }
    with open(os.path.join(PROJECT, "exports", "ai_duck_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    log("DONE", json.dumps(summary))


if __name__ == "__main__":
    main()
