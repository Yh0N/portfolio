# -*- coding: utf-8 -*-
"""Procedural geometry for the Streetwear Duck v4 (collectible / cinematic look).

Character faces -Y, Z up, feet on Z = 0, total height ~2.28.
Every mesh stores its driving bone in the custom property "bind".
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from duck_utils import (add_text, ellipsoid, ellipsoid_between, finish, folds, fbm, lock, loft, resample,
                        ribbed_ring, rod, rounded_box, torus)

# ---------------------------------------------------------------------------
# torso profile (z, rx, ry) shared by the jacket shell
# ---------------------------------------------------------------------------
TORSO_PROFILE = [
    (0.795, 0.208, 0.168),
    (0.815, 0.266, 0.205),
    (0.86, 0.286, 0.221),
    (0.93, 0.294, 0.227),
    (1.00, 0.294, 0.226),
    (1.07, 0.287, 0.219),
    (1.14, 0.278, 0.211),
    (1.21, 0.263, 0.20),
    (1.27, 0.240, 0.183),
    (1.32, 0.204, 0.159),
    (1.355, 0.150, 0.124),
    (1.375, 0.096, 0.086),
]


def torso_radius(z):
    prof = TORSO_PROFILE
    if z <= prof[0][0]:
        return prof[0][1], prof[0][2]
    if z >= prof[-1][0]:
        return prof[-1][1], prof[-1][2]
    for i in range(len(prof) - 1):
        z0, rx0, ry0 = prof[i]
        z1, rx1, ry1 = prof[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return rx0 + (rx1 - rx0) * t, ry0 + (ry1 - ry0) * t
    return prof[-1][1], prof[-1][2]


def torso_front_y(x, z, offset=0.03):
    rx, ry = torso_radius(z)
    t = max(0.0, 1 - (x / rx) ** 2)
    return -ry * math.sqrt(t) - offset


# ---------------------------------------------------------------------------
# sneakers (high-top basketball shoes)
# ---------------------------------------------------------------------------
def build_sneaker(M, side, x, s, bone, rng):
    _before = set(o.name for o in bpy.data.objects if o.name.startswith("Sneaker_"))
    # outsole + midsole
    rounded_box(f"Sneaker_{s}_Outsole", M["outsole"], (x, -0.045, 0.014), (0.19, 0.355, 0.03), bevel=0.013, seg=3, bind=bone)
    rounded_box(f"Sneaker_{s}_Midsole", M["sole"], (x, -0.045, 0.052), (0.196, 0.36, 0.05), bevel=0.022, seg=4, bind=bone)
    rounded_box(f"Sneaker_{s}_MidsoleLine", M["shoe_orange"], (x, -0.045, 0.079), (0.19, 0.352, 0.015), bevel=0.007, seg=2, bind=bone)
    # upper body (orange leather)
    ellipsoid(f"Sneaker_{s}_Upper", M["shoe_orange"], (x, -0.025, 0.118), (0.09, 0.175, 0.098), bind=bone, segs=36, rings=22)
    # white toe box + perforations
    ellipsoid(f"Sneaker_{s}_Toe", M["shoe_white"], (x, -0.166, 0.098), (0.082, 0.088, 0.062), bind=bone, segs=32, rings=20)
    for i, (dx, dy) in enumerate([(-0.03, -0.012), (0.0, -0.02), (0.03, -0.012), (-0.015, 0.012), (0.015, 0.012)]):
        ellipsoid(f"Sneaker_{s}_Perf{i}", M["nostril"], (x + dx, -0.186 + dy, 0.152), (0.007, 0.007, 0.004), bind=bone, segs=10, rings=8)
    # orange mudguard wrapping the toe + bumper
    for sx in (-1, 1):
        ellipsoid(f"Sneaker_{s}_Mudguard{'A' if sx > 0 else 'B'}", M["shoe_orange"],
                  (x + sx * 0.062, -0.135, 0.086), (0.033, 0.105, 0.046), rot=(0.12, 0, 0), bind=bone)
    ellipsoid(f"Sneaker_{s}_ToeBumper", M["shoe_orange"], (x, -0.222, 0.066), (0.072, 0.028, 0.03), bind=bone)
    # white side quarter panels + black swoosh
    for sx in (-1, 1):
        tag = "A" if sx > 0 else "B"
        ellipsoid(f"Sneaker_{s}_SidePanel{tag}", M["shoe_white"], (x + sx * 0.079, 0.012, 0.112), (0.017, 0.088, 0.042), rot=(0.05, 0, 0), bind=bone)
        lock(f"Sneaker_{s}_Swoosh{tag}", M["swoosh"],
             (x + sx * 0.097, 0.078, 0.138), (x + sx * 0.099, 0.03, 0.072),
             (x + sx * 0.098, -0.06, 0.078), (x + sx * 0.094, -0.168, 0.132),
             0.024, 0.004, wide_u=0.4, thin_v=1.0, rings=12, sides=10, bind=bone, power=1.1)
    ellipsoid(f"Sneaker_{s}_HeelCounter", M["shoe_orange"], (x, 0.105, 0.14), (0.086, 0.068, 0.085), bind=bone)
    # high-top collar + padded rim
    ellipsoid(f"Sneaker_{s}_Collar", M["shoe_orange"], (x, 0.058, 0.205), (0.078, 0.085, 0.075), bind=bone)
    torus(f"Sneaker_{s}_CollarPad", M["sole"], (x, 0.058, 0.252), 0.062, 0.02, scale=(1.0, 1.08, 0.85), mseg=28, nseg=10, bind=bone)
    # tongue + label
    ellipsoid(f"Sneaker_{s}_Tongue", M["shoe_white"], (x, -0.062, 0.205), (0.048, 0.045, 0.068), rot=(0.32, 0, 0), bind=bone)
    ellipsoid(f"Sneaker_{s}_TongueLabel", M["shoe_orange"], (x, -0.084, 0.262), (0.024, 0.014, 0.02), rot=(0.32, 0, 0), bind=bone)
    # black criss-cross laces + hanging ends
    for i in range(5):
        t = i / 4
        yy = -0.148 + t * 0.105
        zz = 0.138 + t * 0.078
        rod(f"Sneaker_{s}_Lace{i}A", M["laces"], (x - 0.046, yy, zz), (x + 0.046, yy - 0.024, zz + 0.014), 0.0095, segs=10, bind=bone)
        rod(f"Sneaker_{s}_Lace{i}B", M["laces"], (x + 0.046, yy, zz), (x - 0.046, yy - 0.024, zz + 0.014), 0.0095, segs=10, bind=bone)
    lock(f"Sneaker_{s}_LaceEndA", M["laces"], (x - 0.02, -0.045, 0.225), (x - 0.05, -0.075, 0.215), (x - 0.07, -0.09, 0.17), (x - 0.068, -0.1, 0.12), 0.008, 0.006, rings=8, sides=8, bind=bone)
    lock(f"Sneaker_{s}_LaceEndB", M["laces"], (x + 0.02, -0.045, 0.225), (x + 0.055, -0.07, 0.212), (x + 0.075, -0.085, 0.17), (x + 0.072, -0.098, 0.125), 0.008, 0.006, rings=8, sides=8, bind=bone)
    # ankle wing detail
    ellipsoid(f"Sneaker_{s}_AnkleWing", M["shoe_orange"], (x + side * 0.072, 0.045, 0.2), (0.018, 0.035, 0.042), bind=bone)
    ellipsoid(f"Sneaker_{s}_AnkleDot", M["sole"], (x + side * 0.086, 0.045, 0.2), (0.008, 0.016, 0.016), bind=bone)
    # scale the whole shoe up 8% around its ground contact point
    for o in bpy.data.objects:
        if o.name.startswith("Sneaker_") and o.name not in _before:
            k = 1.12
            o.location = Vector((x + (o.location.x - x) * k, -0.03 + (o.location.y + 0.03) * k, o.location.z * k))
            o.scale = o.scale * k


# ---------------------------------------------------------------------------
# cargo pants
# ---------------------------------------------------------------------------
def build_leg(M, side, x, s, rng):
    thigh_bone, shin_bone = f"thigh.{s}", f"shin.{s}"
    thigh_prof = [
        (0.455, 0.133, 0.124),
        (0.52, 0.146, 0.135),
        (0.59, 0.154, 0.141),
        (0.66, 0.158, 0.144),
        (0.73, 0.157, 0.142),
        (0.79, 0.148, 0.133),
        (0.83, 0.128, 0.115),
        (0.86, 0.10, 0.09),
    ]
    thigh = loft(f"Pants_{s}_Thigh", M["cargo"], resample(thigh_prof, 3), sides=56, loc=(x, 0.004, 0.0),
                 uv_scale=(1, 1), bind=thigh_bone)
    folds(thigh, 0.014, 11.0, seed=3.1 + side,
          mask=lambda c: 0.35 + 0.65 * min(1.0, max(0.0, (0.83 - c.z) / 0.3)))

    shin_prof = [
        (0.228, 0.107, 0.101),
        (0.244, 0.123, 0.115),
        (0.27, 0.131, 0.123),
        (0.30, 0.127, 0.119),
        (0.34, 0.123, 0.115),
        (0.385, 0.124, 0.116),
        (0.43, 0.130, 0.121),
        (0.48, 0.138, 0.130),
        (0.53, 0.142, 0.134),
    ]
    shin = loft(f"Pants_{s}_Shin", M["cargo"], resample(shin_prof, 3), sides=56, loc=(x, 0.0, 0.0),
                uv_scale=(1, 1), bind=shin_bone)
    bpy.context.view_layer.update()
    me = shin.data
    for v in me.vertices:
        w = Vector((v.co.x + x, v.co.y, v.co.z))
        bunch = math.exp(-((v.co.z - 0.285) / 0.07) ** 2)
        gather = 0.014 * bunch * math.sin((v.co.z - 0.22) * 140 + 2.2 * math.atan2(v.co.y, v.co.x) + 1.2 * fbm(w, 8.0, 4.0 + side))
        v.co += v.normal * (0.013 * fbm(w, 12.0, 5.0 + side) + gather)
    me.update()
    ribbed_ring(f"Pants_{s}_AnkleCuff", M["cargo_dark"], (x, 0.0, 0.238), 0.104, 0.028, ribs=24, rib_amp=0.06,
                major_segs=144, minor_segs=10, flatten=1.0, scale=(1.1, 1.04, 1.0), bind=shin_bone)
    ellipsoid(f"Pants_{s}_KneeFold", M["cargo"], (x, 0.004, 0.50), (0.139, 0.13, 0.055), bind=shin_bone, segs=36, rings=18)

    seam_pts = [(x + side * 0.156, 0.0, 0.78), (x + side * 0.158, 0.0, 0.64), (x + side * 0.152, 0.0, 0.51)]
    for i in range(len(seam_pts) - 1):
        rod(f"Pants_{s}_Seam{i}", M["cargo_seam"], seam_pts[i], seam_pts[i + 1], 0.0045, segs=8, bind=thigh_bone)
    rod(f"Pants_{s}_SeamShin", M["cargo_seam"], (x + side * 0.14, 0.0, 0.46), (x + side * 0.132, 0.0, 0.27), 0.0045, segs=8, bind=shin_bone)

    if side < 0:
        # big cargo pocket with flap + button on the front-left of the duck's right thigh
        ppx, ppy = x - 0.113, -0.086
        pk = rounded_box("Pants_CargoPocket", M["cargo_dark"], (ppx, ppy, 0.598), (0.066, 0.162, 0.186), bevel=0.026, seg=4,
                         rot=(0.0, 0.0, 0.6), bind=thigh_bone)
        folds(pk, 0.004, 16.0, seed=5.5)
        rounded_box("Pants_CargoFlap", M["cargo_dark"], (ppx - 0.021, ppy - 0.013, 0.702), (0.078, 0.174, 0.06), bevel=0.02, seg=4,
                    rot=(0.0, 0.0, 0.6), bind=thigh_bone)
        ellipsoid("Pants_CargoButton", M["button"], (ppx - 0.062, ppy - 0.066, 0.688), (0.014, 0.014, 0.012), bind=thigh_bone, segs=14, rings=10)
        rod("Pants_CargoSeamA", M["cargo_seam"], (ppx - 0.08, ppy - 0.054, 0.675), (ppx - 0.08, ppy - 0.054, 0.525), 0.004, segs=8, bind=thigh_bone)
        lock("Pants_FrontPocketWelt", M["cargo_seam"], (x - 0.055, -0.135, 0.80), (x - 0.07, -0.143, 0.77),
             (x - 0.095, -0.135, 0.73), (x - 0.102, -0.118, 0.67), 0.007, 0.005, rings=8, sides=8, bind=thigh_bone)
    else:
        # dangling drawstrings with metal tips on the duck's left hip
        lock("Pants_CordA", M["cargo_seam"], (x + 0.105, -0.118, 0.805), (x + 0.12, -0.142, 0.76),
             (x + 0.16, -0.15, 0.68), (x + 0.152, -0.142, 0.60), 0.011, 0.01, rings=12, sides=8, bind=thigh_bone)
        lock("Pants_CordB", M["cargo_seam"], (x + 0.125, -0.115, 0.805), (x + 0.15, -0.14, 0.75),
             (x + 0.185, -0.14, 0.69), (x + 0.185, -0.125, 0.635), 0.01, 0.009, rings=12, sides=8, bind=thigh_bone)
        rod("Pants_CordTipA", M["button"], (x + 0.153, -0.142, 0.60), (x + 0.152, -0.141, 0.575), 0.012, segs=10, bind=thigh_bone)
        rod("Pants_CordTipB", M["button"], (x + 0.186, -0.124, 0.635), (x + 0.186, -0.123, 0.61), 0.011, segs=10, bind=thigh_bone)
        lock("Pants_FrontPocketWelt", M["cargo_seam"], (x + 0.055, -0.135, 0.80), (x + 0.07, -0.143, 0.77),
             (x + 0.095, -0.135, 0.73), (x + 0.102, -0.118, 0.67), 0.007, 0.005, rings=8, sides=8, bind=thigh_bone)


def build_pelvis(M):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=36, v_segments=20, radius=1.0, calc_uvs=True)
    o = finish(bm, "Pants_Pelvis", M["cargo"], loc=(0, 0.0, 0.805), scale=(0.262, 0.192, 0.15), bind="hips")
    folds(o, 0.008, 12.0, seed=8.0)


# ---------------------------------------------------------------------------
# polar fleece jacket
# ---------------------------------------------------------------------------
def build_jacket(M):
    torso = loft("Jacket_Torso", M["fleece"], resample(TORSO_PROFILE, 3), sides=72, uv_scale=(1, 1), bind="spine", cap=True)
    bpy.context.view_layer.update()

    def torso_fold(co):
        w = co.copy()
        phi = math.atan2(co.y, co.x)
        low = max(0.0, min(1.0, (1.22 - co.z) / 0.34))
        drape = 0.008 * low * math.sin(7.0 * phi + 2.6 * fbm(w, 3.2, 1.0) + 1.3)
        drape2 = 0.004 * low * math.sin(13.0 * phi + 4.0 * fbm(w * 1.4, 2.6, 2.0))
        return 0.0125 * (0.45 + 0.55 * low) * fbm(w, 8.5, 1.5) + drape + drape2

    for v in torso.data.vertices:
        v.co += v.normal * torso_fold(v.co)
    torso.data.update()

    # ribbed hem
    ribbed_ring("Jacket_Hem", M["fleece_dark"], (0, 0.0, 0.80), 0.265, 0.037, ribs=64, rib_amp=0.055,
                major_segs=320, minor_segs=12, flatten=1.0, scale=(1.11, 1.0, 1.0), bind="spine")

    # kangaroo pocket (hands tucked inside)
    pk = rounded_box("Jacket_Pocket", M["fleece"], (0, -0.212, 0.925), (0.275, 0.078, 0.17), bevel=0.046, seg=5,
                     rot=(-0.10, 0, 0), bind="spine")
    folds(pk, 0.008, 11.0, seed=6.0)
    for sx in (-1, 1):
        rod(f"Jacket_PocketWelt{'L' if sx > 0 else 'R'}", M["fleece_seam"], (sx * 0.12, -0.257, 0.998), (sx * 0.155, -0.245, 0.876), 0.0085, segs=10, bind="spine")

    # front zipper (tape + metallic teeth + pull tab)
    def zpt(z, off=0.013):
        return (0.0, torso_front_y(0.0, z, off), z)
    lock("Jacket_ZipperTape", M["zipper"], zpt(0.805, 0.016), zpt(0.995, 0.016), zpt(1.20, 0.015), zpt(1.37, 0.014),
         0.017, 0.016, wide_u=1.35, thin_v=0.32, rings=16, sides=8, bind="spine")
    lock("Jacket_ZipperTeeth", M["zip_metal"], zpt(0.81, 0.03), zpt(0.995, 0.03), zpt(1.20, 0.028), zpt(1.37, 0.026),
         0.007, 0.006, wide_u=1.15, thin_v=0.45, rings=16, sides=8, bind="spine")
    rounded_box("Jacket_ZipperPull", M["zip_metal"], (0.004, torso_front_y(0.0, 1.335, 0.045), 1.325), (0.022, 0.012, 0.048),
                bevel=0.006, seg=2, rot=(-0.08, 0, 0.08), bind="spine")

    # funnel collar + hood bunched behind the neck
    ribbed_ring("Jacket_Collar", M["fleece_dark"], (0, 0.022, 1.386), 0.122, 0.05, ribs=36, rib_amp=0.055,
                major_segs=190, minor_segs=10, flatten=1.0, rot=(0.14, 0, 0), scale=(1.26, 1.1, 1.0), bind="chest")
    hb = ellipsoid("Jacket_HoodBack", M["fleece"], (0, 0.155, 1.315), (0.185, 0.11, 0.105), rot=(0.5, 0, 0), bind="chest")
    folds(hb, 0.009, 12.0, seed=7.0)

    # baggy sleeves, ribbed cuffs, hands tucked into the pocket
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        shoulder = Vector((side * 0.245, 0.0, 1.275))
        elbow = Vector((side * 0.345, -0.025, 1.03))
        wrist = Vector((side * 0.228, -0.165, 0.95))
        up = ellipsoid_between(f"Sleeve_{s}_Upper", M["fleece"], shoulder, elbow, 0.112, 0.117, extra=0.08,
                               bind=f"upper_arm.{s}", segs=40, rings=26)
        folds(up, 0.014, 10.5, seed=4.0 + side)
        fore = ellipsoid_between(f"Sleeve_{s}_Fore", M["fleece"], elbow, wrist, 0.10, 0.102, extra=0.05,
                                 bind=f"forearm.{s}", segs=36, rings=22)
        folds(fore, 0.012, 11.5, seed=9.0 + side)
        d = (wrist - elbow).normalized()
        q = d.to_track_quat("Z", "Y")
        ribbed_ring(f"Sleeve_{s}_Cuff", M["fleece_dark"], wrist + d * 0.01, 0.062, 0.025, ribs=22, rib_amp=0.06,
                    major_segs=110, minor_segs=10, flatten=1.0, rot=q.to_euler(), bind=f"forearm.{s}")
        hand_c = Vector((side * 0.168, -0.224, 0.95))
        ellipsoid(f"Hand_{s}", M["white"], hand_c, (0.048, 0.048, 0.042), rot=(0.4, 0, side * 0.3), bind=f"hand.{s}", segs=28, rings=16)
        ellipsoid(f"Hand_{s}_Thumb", M["white"], hand_c + Vector((-side * 0.03, -0.03, 0.016)), (0.022, 0.032, 0.024),
                  rot=(0.4, 0, 0), bind=f"hand.{s}")

    # "1934" varsity print on the duck's RIGHT sleeve (viewer's left)
    p_mid = Vector((-0.286, -0.014, 1.172))
    n = Vector((-0.58, -0.79, 0.20)).normalized()
    add_text("Jacket_SleeveText_Outline", "1934", 0.116, 0.006, M["text_outline"], p_mid + n * 0.124,
             bind="upper_arm.R", normal=n)
    add_text("Jacket_SleeveText_1934", "1934", 0.103, 0.011, M["text"], p_mid + n * 0.133,
             bind="upper_arm.R", normal=n)
    # shoulder / armhole seam hints
    for sx in (-1, 1):
        lock(f"Jacket_RaglanSeam{'L' if sx > 0 else 'R'}", M["fleece_seam"],
             (sx * 0.192, -0.15, 1.33), (sx * 0.222, -0.135, 1.312), (sx * 0.25, -0.062, 1.303), (sx * 0.265, 0.0, 1.30),
             0.006, 0.006, rings=8, sides=8, bind="spine")
    # hem side seams
    for sx in (-1, 1):
        lock(f"Jacket_SideSeam{'L' if sx > 0 else 'R'}", M["fleece_seam"],
             (sx * 0.247, -0.10, 0.825), (sx * 0.26, -0.10, 0.84), (sx * 0.30, -0.065, 0.9), (sx * 0.30, -0.06, 0.95),
             0.0055, 0.005, rings=8, sides=8, bind="spine")


# ---------------------------------------------------------------------------
# neck, neck fluff & bandana
# ---------------------------------------------------------------------------
def build_neck_bandana(M, rng):
    loft("Neck", M["white"],
         [(1.33, 0.09, 0.086), (1.40, 0.078, 0.074), (1.48, 0.072, 0.068), (1.56, 0.077, 0.073), (1.60, 0.084, 0.08)],
         sides=32, bind="neck")
    # short downy fluff on the back half of the upper neck
    for i in range(9):
        ang = 0.45 + i / 8 * (math.pi - 0.9) + rng.uniform(-0.06, 0.06)
        cx, cy = math.cos(ang), math.sin(ang)
        base = Vector((cx * 0.064, cy * 0.06, 1.535 + rng.uniform(-0.012, 0.012)))
        out = Vector((cx, cy, 0))
        L = rng.uniform(0.04, 0.065)
        p1 = base + out * 0.018 + Vector((0, 0, 0.008))
        p2 = base + out * L * 0.7 + Vector((0, 0, -0.008))
        p3 = base + out * L + Vector((0, 0, -0.028 - rng.uniform(0, 0.015)))
        lock(f"Neck_Feather_{i:02d}", M["white"], base, p1, p2, p3, 0.03, 0.006, wide_u=0.8, thin_v=1.0,
             rings=6, sides=8, bind="neck")

    torus("Bandana_Ring", M["bandana_ring"], (0, 0.004, 1.385), 0.124, 0.052, rot=(0.13, 0, 0), scale=(1.22, 1.16, 0.95),
          mseg=64, nseg=16, bind="chest")

    def bpt(u, v):
        half_w = 0.205 * (1 - v) ** 0.92 + 0.012
        x = u * half_w
        z = 1.392 - v * 0.32
        y_top = 0.004 - 0.138 * math.cos(u * 1.2)
        y_body = torso_front_y(x, z, 0.026 + 0.012 * math.sin(v * math.pi))
        k = min(1.0, v / 0.26)
        k = k * k * (3 - 2 * k)
        y = y_top * (1 - k) + y_body * k - 0.018 * math.sin(math.pi * k) * (1 - 0.3 * abs(u))
        return Vector((x, y, z))

    nu, nv = 22, 26
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    grid = []
    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu + 1):
            u = -1 + 2 * i / nu
            p = bpt(u, v)
            ripple = 0.006 * math.sin((u * 2.3 + v * 3.4) * math.pi * 1.5) * (v ** 0.6) * (1 - v * 0.35)
            p.y -= ripple + 0.004 * fbm(p, 14.0, 3.3) * (0.3 + v)
            row.append(bm.verts.new(p))
        grid.append(row)
    uvmap = {}
    for j in range(nv + 1):
        for i in range(nu + 1):
            p = bpt(-1 + 2 * i / nu, j / nv)
            uvmap[grid[j][i]] = (0.5 + p.x * 2.2, 0.5 + (p.z - 1.243) * 2.2)
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for l in f.loops:
                l[uv_layer].uv = uvmap[l.vert]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cloth = finish(bm, "Bandana_Front", M["bandana"], bind="chest")
    sol = cloth.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.012
    sol.offset = 0.0

    ellipsoid("Bandana_Knot", M["bandana_solid"], (0.088, 0.155, 1.385), (0.042, 0.036, 0.036), bind="chest")
    lock("Bandana_TailA", M["bandana_ring"], (0.09, 0.165, 1.375), (0.13, 0.20, 1.34), (0.155, 0.21, 1.27), (0.16, 0.19, 1.195),
         0.042, 0.022, wide_u=0.35, thin_v=1.0, twist=0.4, rings=8, sides=8, bind="chest")
    lock("Bandana_TailB", M["bandana_ring"], (0.08, 0.168, 1.37), (0.10, 0.205, 1.33), (0.11, 0.215, 1.27), (0.10, 0.20, 1.21),
         0.037, 0.02, wide_u=0.35, thin_v=1.0, twist=-0.3, rings=8, sides=8, bind="chest")


# ---------------------------------------------------------------------------
# head: skull, fluff, hair, headband, eyes, glasses, bill
# ---------------------------------------------------------------------------
def build_head(M, rng):
    hc = Vector((0.0, -0.01, 1.72))
    skull = ellipsoid("Head_Skull", M["white"], hc, (0.225, 0.212, 0.205), segs=48, rings=30, bind="head")
    folds(skull, 0.006, 14.0, seed=2.0)

    # ---- fluffy cheeks + soft layered feathers ----
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        ck = ellipsoid(f"Head_Cheek_{s}", M["white_soft"], (side * 0.148, -0.075, 1.662), (0.13, 0.122, 0.108), segs=32, rings=20, bind="head")
        folds(ck, 0.009, 18.0, seed=3.0 + side)
        n_f = 12
        for i in range(n_f):
            t = i / (n_f - 1)
            base = Vector((side * (0.168 + 0.05 * math.sin(t * 2.6 + 0.4)), -0.095 + 0.05 * math.sin(t * 1.4) + 0.035 * t, 1.705 - 0.075 * t))
            out = Vector((side * (0.62 + 0.2 * math.sin(t * 2.2)), -0.32 + 0.42 * t + rng.uniform(-0.08, 0.08), -0.34 - 0.22 * t)).normalized()
            L = rng.uniform(0.042, 0.066) * (0.92 + 0.22 * math.sin(t * math.pi))
            p1 = base + out * 0.014 + Vector((0, 0, 0.01))
            p2 = base + out * L * 0.6 + Vector((0, 0, 0.006))
            p3 = base + out * L + Vector((0, -0.005, -0.016 - 0.008 * t + rng.uniform(-0.006, 0.006)))
            lock(f"Head_Feather_{s}{i:02d}", M["white_soft"], base, p1, p2, p3, rng.uniform(0.04, 0.05), 0.008,
                 wide_u=0.72, thin_v=1.0, twist=rng.uniform(-0.4, 0.4), rings=7, sides=8, bind="head")
        # small sideburn tufts behind the cheek
        for i in range(3):
            base = Vector((side * 0.19, 0.03 + i * 0.022, 1.70 - i * 0.035))
            lock(f"Head_SideTuft_{s}{i}", M["white_soft"], base, base + Vector((side * 0.05, 0.02, 0.02)),
                 base + Vector((side * 0.08, 0.035, -0.03)), base + Vector((side * 0.09, 0.04, -0.08 - i * 0.01)),
                 0.032, 0.005, wide_u=0.6, thin_v=1.0, rings=6, sides=8, bind="head")
        # temple fluff peeking from under the headband
        for i in range(3):
            base = Vector((side * (0.196 + 0.012 * i), -0.045 + i * 0.03, 1.795 - i * 0.012))
            out = Vector((side * 0.75, -0.25 + 0.25 * i, -0.6 - 0.12 * i)).normalized()
            L = rng.uniform(0.055, 0.08)
            lock(f"Head_TempleTuft_{s}{i}", M["hair"], base, base + out * L * 0.3 + Vector((0, 0, 0.012)),
                 base + out * L * 0.7, base + out * L + Vector((0, 0, -0.02)), 0.03, 0.005,
                 wide_u=0.7, thin_v=1.0, twist=rng.uniform(-0.4, 0.4), rings=6, sides=8, bind="head")

    # ---- eyes (behind the tinted lenses; own bones for facial control) ----
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        ex, ey, ez = side * 0.098, -0.178, 1.742
        eb = f"eye.{s}"
        ellipsoid(f"Eye_{s}_White", M["eye_white"], (ex, ey, ez), (0.052, 0.04, 0.052), bind=eb, segs=28, rings=18)
        ellipsoid(f"Eye_{s}_Iris", M["iris"], (ex - side * 0.004, ey - 0.034, ez - 0.002), (0.03, 0.014, 0.03), bind=eb, segs=24, rings=14)
        ellipsoid(f"Eye_{s}_Pupil", M["pupil"], (ex - side * 0.004, ey - 0.044, ez - 0.002), (0.016, 0.008, 0.016), bind=eb, segs=20, rings=12)
        ellipsoid(f"Eye_{s}_Highlight", M["shine"], (ex - side * 0.004 - 0.008, ey - 0.05, ez + 0.009), (0.006, 0.004, 0.006), bind=eb, segs=12, rings=8)

    # ---- orange knit headband (thick rolled cuff + edge + knot tails) ----
    ribbed_ring("Headband_Roll", M["band"], (0.0, 0.018, 1.832), 0.192, 0.074, ribs=52, rib_amp=0.06,
                major_segs=260, minor_segs=14, flatten=1.0, rot=(0.20, 0.0, 0.035), scale=(1.07, 1.03, 0.9), bind="head")
    ribbed_ring("Headband_Edge", M["band_light"], (0.0, 0.018, 1.785), 0.206, 0.03, ribs=52, rib_amp=0.075,
                major_segs=260, minor_segs=10, flatten=1.0, rot=(0.20, 0.0, 0.035), scale=(1.075, 1.035, 0.85), bind="head")
    ellipsoid("Headband_Knot", M["band"], (0.128, 0.19, 1.85), (0.052, 0.046, 0.056), rot=(0.2, 0, 0.5), bind="head")
    lock("Headband_TailA", M["band_light"], (0.13, 0.195, 1.84), (0.19, 0.24, 1.82), (0.235, 0.26, 1.78), (0.26, 0.25, 1.72),
         0.045, 0.018, wide_u=0.42, thin_v=1.0, twist=0.3, rings=8, sides=8, bind="head")
    lock("Headband_TailB", M["band_light"], (0.12, 0.20, 1.82), (0.16, 0.245, 1.79), (0.185, 0.255, 1.74), (0.19, 0.245, 1.69),
         0.038, 0.016, wide_u=0.42, thin_v=1.0, twist=0.2, rings=8, sides=8, bind="head")

    # ---- big fluffy windswept white quiff (3 layers + fringe + nape) ----
    cx, cy, cz = 0.0, 0.03, 1.905
    count = 0

    def add_lock(p0, c1, c2, p3, r0, r1=0.013, wu=1.0, tv=0.62, tw=0.0, rings=10, sides=8, mat_key="hair", name=None):
        nonlocal count
        nm = name or f"Hair_{count:02d}"
        count += 1
        lock(nm, M[mat_key], p0, c1, c2, p3, r0, r1, wide_u=wu, thin_v=tv, twist=tw, rings=rings, sides=sides, bind="head")

    # layer 1: outer crown ring
    n1 = 22
    for i in range(n1):
        ang = 2 * math.pi * i / n1 + rng.uniform(-0.1, 0.1)
        rad = 0.13 + rng.uniform(-0.022, 0.022)
        base = Vector((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.95 - 0.01, cz - 0.048 + rng.uniform(-0.014, 0.02)))
        sweep = Vector((0.52 + 0.2 * math.cos(ang) + rng.uniform(-0.15, 0.28),
                        0.08 + 0.12 * math.sin(ang) + rng.uniform(-0.12, 0.22),
                        0.92 + rng.uniform(-0.1, 0.12))).normalized()
        L = rng.uniform(0.20, 0.33)
        c1 = base + Vector((0.03 * math.cos(ang), 0.03 * math.sin(ang), 0.52 * L))
        c2 = base + sweep * L * 0.66 + Vector((0, 0, 0.22 * L))
        tip = base + sweep * L + Vector((rng.uniform(-0.02, 0.06), rng.uniform(-0.03, 0.04), rng.uniform(-0.055, 0.015)))
        add_lock(base, c1, c2, tip, rng.uniform(0.052, 0.068), tw=rng.uniform(-1.2, 1.2))
    # layer 2: longer top locks
    n2 = 16
    for i in range(n2):
        ang = 2 * math.pi * i / n2 + 0.35 + rng.uniform(-0.2, 0.2)
        rad = 0.06 + rng.uniform(0, 0.035)
        base = Vector((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad - 0.015, cz + 0.008 + rng.uniform(-0.01, 0.015)))
        sweep = Vector((0.68 + rng.uniform(-0.2, 0.3), rng.uniform(-0.1, 0.22), 0.9 + rng.uniform(-0.12, 0.15))).normalized()
        L = rng.uniform(0.24, 0.37)
        c1 = base + Vector((-0.04, 0.0, 0.5 * L))
        c2 = base + sweep * 0.62 * L + Vector((0, 0, 0.23 * L))
        tip = base + sweep * L + Vector((0.055, rng.uniform(-0.03, 0.03), -0.045))
        add_lock(base, c1, c2, tip, rng.uniform(0.048, 0.062), tw=rng.uniform(-1.5, 1.5))
    # layer 3: curly filler locks for a dense cloud-like silhouette
    n3 = 16
    for i in range(n3):
        ang = 2 * math.pi * i / n3 + 0.9 + rng.uniform(-0.25, 0.25)
        rad = 0.05 + rng.uniform(0, 0.07)
        base = Vector((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad, cz + 0.02 + rng.uniform(-0.012, 0.012)))
        sweep = Vector((0.38 + rng.uniform(-0.3, 0.42), rng.uniform(-0.22, 0.26), 1.0)).normalized()
        L = rng.uniform(0.15, 0.24)
        bend = rng.uniform(0.03, 0.06) * rng.choice((-1, 1))
        c1 = base + Vector((-bend, 0.0, 0.52 * L))
        c2 = base + sweep * 0.55 * L + Vector((bend * 1.4, 0.0, 0.3 * L))
        tip = base + sweep * L + Vector((bend * 2.2 + 0.03, rng.uniform(-0.02, 0.02), -0.03))
        add_lock(base, c1, c2, tip, rng.uniform(0.044, 0.056), tw=rng.uniform(-0.8, 0.8), wu=0.95)
    # front fringe over the band (sweeping to the duck's left / viewer's right)
    fringe = [
        (-0.135, -0.13, 1.862, 0.09, -0.19, 2.03, 0.058),
        (-0.09, -0.152, 1.868, 0.14, -0.215, 2.08, 0.056),
        (-0.035, -0.17, 1.865, 0.20, -0.22, 2.105, 0.058),
        (0.02, -0.172, 1.85, 0.265, -0.205, 2.09, 0.056),
        (0.08, -0.158, 1.845, 0.315, -0.175, 2.065, 0.054),
        (0.13, -0.135, 1.84, 0.355, -0.125, 2.025, 0.052),
        (-0.17, -0.075, 1.845, -0.02, -0.12, 2.02, 0.052),
    ]
    for (bx, by, bz, tx, ty, tz, r0) in fringe:
        base = Vector((bx, by, bz))
        tip = Vector((tx, ty, tz))
        c1 = base + Vector((-0.03, -0.035, 0.055))
        c2 = (base + tip) * 0.5 + Vector((0.0, -0.038, 0.048))
        add_lock(base, c1, c2, tip, r0, wu=1.0, tv=0.55, tw=rng.uniform(-0.8, 0.8))
    # back / nape tufts under the band
    n4 = 11
    for i in range(n4):
        t = i / (n4 - 1)
        ang = 0.35 + t * 2.4
        px = math.cos(ang) * 0.17
        py = 0.055 + math.sin(ang) * 0.155
        base = Vector((px, py, 1.77 + rng.uniform(-0.015, 0.02)))
        out = Vector((px * 2.2, py * 1.6, -0.35)).normalized()
        L = rng.uniform(0.085, 0.14)
        c1 = base + out * 0.2 * L + Vector((0, 0, -0.01))
        c2 = base + out * 0.65 * L + Vector((0, 0, -0.015))
        tip = base + out * L + Vector((0.02, 0, -0.045))
        add_lock(base, c1, c2, tip, rng.uniform(0.038, 0.048), tw=rng.uniform(-0.6, 0.6), wu=0.85, tv=0.75, rings=8, sides=8)
    # stray flyaway locks that break the silhouette and add a tousled look
    flyaways = [
        ((0.02, -0.05, 2.0), (-0.35, -0.25, 1.0), 0.21, -0.05),
        ((0.0, 0.04, 2.01), (-0.25, 0.15, 1.0), 0.24, 0.04),
        ((-0.06, 0.0, 2.0), (-0.55, 0.0, 0.95), 0.19, 0.05),
        ((0.08, 0.06, 2.0), (0.15, 0.5, 1.0), 0.20, -0.04),
        ((0.05, 0.12, 1.97), (0.25, 0.75, 0.8), 0.20, 0.04),
        ((-0.02, 0.14, 1.96), (-0.15, 0.7, 0.85), 0.18, -0.04),
        ((0.11, -0.07, 1.97), (0.55, -0.35, 0.95), 0.19, 0.05),
        ((-0.10, -0.05, 1.96), (-0.45, -0.45, 0.9), 0.17, 0.04),
    ]
    for bp, d, L, curl in flyaways:
        base = Vector(bp)
        d = Vector(d).normalized()
        c1 = base + Vector((-curl, 0, 0.5 * L))
        c2 = base + d * 0.6 * L + Vector((curl, 0, 0.22 * L))
        tip = base + d * L + Vector((curl * 2.5, rng.uniform(-0.02, 0.02), -0.03))
        add_lock(base, c1, c2, tip, rng.uniform(0.03, 0.038), r1=0.008, tw=rng.uniform(-1, 1), rings=9, sides=8)

    # ---- bill ----
    ellipsoid("Bill_Upper", M["beak"], (0, -0.262, 1.682), (0.146, 0.19, 0.058), rot=(-0.03, 0, 0), segs=44, rings=26, bind="head")
    ellipsoid("Bill_Bridge", M["beak"], (0, -0.182, 1.708), (0.08, 0.10, 0.048), segs=32, rings=20, bind="head")
    ellipsoid("Bill_TopRidge", M["beak"], (0, -0.305, 1.726), (0.058, 0.108, 0.02), segs=28, rings=16, bind="head")
    for side in (1, -1):
        ellipsoid(f"Bill_Nostril{'L' if side > 0 else 'R'}", M["nostril"], (side * 0.032, -0.222, 1.748), (0.011, 0.016, 0.007),
                  rot=(0.3, 0, side * 0.3), segs=14, rings=10, bind="head")
        # smile crease at the corner of the bill
        lock(f"Bill_Smile{'L' if side > 0 else 'R'}", M["beak_crease"],
             (side * 0.136, -0.195, 1.675), (side * 0.133, -0.215, 1.662), (side * 0.115, -0.245, 1.648), (side * 0.09, -0.268, 1.64),
             0.007, 0.004, rings=8, sides=8, bind="head")
    ellipsoid("Mouth_Inside", M["mouth"], (0, -0.255, 1.632), (0.12, 0.155, 0.03), bind="jaw", segs=32, rings=16)
    ellipsoid("Tongue", M["tongue"], (0, -0.275, 1.627), (0.054, 0.088, 0.019), rot=(0.06, 0, 0), bind="jaw", segs=24, rings=12)
    ellipsoid("Bill_Lower", M["beak_dark"], (0, -0.24, 1.6), (0.118, 0.165, 0.044), rot=(0.09, 0, 0), segs=40, rings=24, bind="jaw")

    # ---- sunglasses ----
    for side in (1, -1):
        s = "L" if side > 0 else "R"
        cxr, cyr, czr = side * 0.108, -0.24, 1.742
        yaw = side * 0.22
        torus(f"Glasses_Rim_{s}", M["frame"], (cxr, cyr, czr), 0.079, 0.0175, rot=(math.pi / 2, 0, yaw),
              scale=(1.0, 1.0, 0.93), mseg=48, nseg=14, bind="head")
        ellipsoid(f"Glasses_Lens_{s}", M["lens"], (cxr + side * 0.002, cyr + 0.006, czr), (0.075, 0.012, 0.07),
                  rot=(0, 0, yaw), segs=36, rings=18, bind="head")
        rounded_box(f"Glasses_Hinge_{s}", M["frame"], (cxr + side * 0.084, cyr + 0.03, czr + 0.012), (0.026, 0.03, 0.026),
                    bevel=0.008, seg=2, rot=(0, 0, yaw), bind="head")
        rod(f"Glasses_Temple_{s}", M["frame"], (cxr + side * 0.088, cyr + 0.035, czr + 0.012),
            (side * 0.224, 0.035, 1.79), 0.011, segs=12, bind="head")
        ellipsoid(f"Glasses_Tip_{s}", M["frame"], (side * 0.225, 0.05, 1.785), (0.02, 0.032, 0.016), bind="head", segs=14, rings=10)
    lock("Glasses_Bridge", M["frame"], (-0.036, -0.27, 1.752), (-0.012, -0.278, 1.768), (0.012, -0.278, 1.768),
         (0.036, -0.27, 1.752), 0.011, 0.011, rings=8, sides=10, bind="head")


# ---------------------------------------------------------------------------
# build the whole character into the current target collection
# ---------------------------------------------------------------------------
def build_character(M, seed=23):
    rng = random.Random(seed)
    build_pelvis(M)
    for side in (1, -1):
        x = 0.15 * side
        s = "L" if side > 0 else "R"
        build_sneaker(M, side, x, s, f"foot.{s}", rng)
        build_leg(M, side, x, s, rng)
    build_jacket(M)
    build_neck_bandana(M, rng)
    build_head(M, rng)
