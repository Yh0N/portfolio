# -*- coding: utf-8 -*-
"""Procedurally generated textures (numpy) for the realistic Streetwear Duck v3.
Creates packed images in bpy.data.images: T_Bandana, T_KnitNormal, T_TwillNormal, T_LeatherNormal, T_FeatherNormal
"""
import bpy
import numpy as np

S = 512


def _save(name, rgb, colorspace="sRGB"):
    arr = np.clip(rgb, 0.0, 1.0).astype(np.float32)
    h, w = arr.shape[:2]
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.colorspace_settings.name = colorspace
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = arr[::-1, :, :]
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()
    img.use_fake_user = True
    return img


def _tile_fbm(size, base, octaves, seed):
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size), dtype=np.float32)
    amp, total, cells = 1.0, 0.0, base
    ys = np.linspace(0, cells, size, endpoint=False)
    for _ in range(octaves):
        g = rng.random((cells, cells)).astype(np.float32)
        xs = np.linspace(0, cells, size, endpoint=False)
        y0 = np.floor(ys).astype(int)
        x0 = np.floor(xs).astype(int)
        fy = ys - y0
        fx = xs - x0
        fy = fy * fy * (3 - 2 * fy)
        fx = fx * fx * (3 - 2 * fx)
        y1 = (y0 + 1) % cells
        x1 = (x0 + 1) % cells
        y0 %= cells
        x0 %= cells
        a = g[np.ix_(y0, x0)]
        b = g[np.ix_(y0, x1)]
        c = g[np.ix_(y1, x0)]
        d = g[np.ix_(y1, x1)]
        top = a + (b - a) * fx[None, :]
        bot = c + (d - c) * fx[None, :]
        out += amp * (top + (bot - top) * fy[:, None])
        total += amp
        amp *= 0.5
        cells *= 2
    return out / total


def _normal(h, strength=1.0, scale=1.0):
    """Height (rows downward) -> OpenGL normal map RGB."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx = -dx * strength * scale
    ny = dy * strength * scale
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([nx / ln, ny / ln, nz / ln], axis=-1)
    return rgb * 0.5 + 0.5


# ---------------------------------------------------------------------------
# normal maps
# ---------------------------------------------------------------------------
def make_knit():
    size = S
    u = np.linspace(0, 1, size, endpoint=False)[None, :]
    v = np.linspace(0, 1, size, endpoint=False)[:, None]
    # stockinette "V" stitches: 22 columns, 14 rows
    nu, nv = 22, 14
    wav = np.abs(np.sin(np.pi * (v * nv)))
    h = 0.5 + 0.5 * np.cos(2 * np.pi * (u * nu) + 1.7 * wav * 2.0)
    h = h ** 1.5
    h = h * (0.72 + 0.28 * _tile_fbm(size, 8, 3, 21))
    h += 0.18 * _tile_fbm(size, 24, 2, 22)
    return _save("T_KnitNormal", _normal(h, 1.35, 2.2), "Non-Color")


def make_twill():
    size = S
    u = np.linspace(0, 1, size, endpoint=False)[None, :]
    v = np.linspace(0, 1, size, endpoint=False)[:, None]
    h = 0.5 + 0.5 * np.sin(2 * np.pi * 34 * (u + v))
    h = h * (0.75 + 0.25 * _tile_fbm(size, 8, 3, 31))
    h += 0.35 * _tile_fbm(size, 48, 2, 32)
    h += 0.25 * _tile_fbm(size, 16, 2, 33)
    return _save("T_TwillNormal", _normal(h, 1.15, 2.6), "Non-Color")


def make_leather():
    size = S
    h = 0.55 * _tile_fbm(size, 40, 3, 41) + 0.3 * _tile_fbm(size, 14, 2, 42) + 0.15 * _tile_fbm(size, 72, 1, 43)
    return _save("T_LeatherNormal", _normal(h, 1.2, 2.4), "Non-Color")


def make_feather():
    size = S
    u = np.linspace(0, 1, size, endpoint=False)[None, :]
    v = np.linspace(0, 1, size, endpoint=False)[:, None]
    strands = 0.5 + 0.5 * np.sin(2 * np.pi * (u * 46 + 0.35 * np.sin(2 * np.pi * v * 6)))
    h = 0.5 * strands * (0.6 + 0.4 * _tile_fbm(size, 8, 3, 51)) + 0.5 * _tile_fbm(size, 18, 3, 52)
    return _save("T_FeatherNormal", _normal(h, 0.8, 1.8), "Non-Color")


# ---------------------------------------------------------------------------
# bandana: black with white skull + paisley motifs (tileable 1024)
# ---------------------------------------------------------------------------
def _ell(tx, ty, cx, cy, rx, ry, rot=0.0):
    dx = (tx - cx + 0.5) % 1.0 - 0.5
    dy = (ty - cy + 0.5) % 1.0 - 0.5
    c, s = np.cos(rot), np.sin(rot)
    a = (dx * c + dy * s) / rx
    b = (-dx * s + dy * c) / ry
    r = np.sqrt(a * a + b * b)
    return np.clip((1.0 - r) * 45.0, 0.0, 1.0)


def _ring(tx, ty, cx, cy, rx, ry, rot=0.0, inner=0.5):
    dx = (tx - cx + 0.5) % 1.0 - 0.5
    dy = (ty - cy + 0.5) % 1.0 - 0.5
    c, s = np.cos(rot), np.sin(rot)
    a = (dx * c + dy * s) / rx
    b = (-dx * s + dy * c) / ry
    r = np.sqrt(a * a + b * b)
    outer = np.clip((1.0 - r) * 45.0, 0.0, 1.0)
    hole = np.clip((1.0 - r / inner) * 45.0, 0.0, 1.0)
    return np.clip(outer - hole, 0.0, 1.0)


def make_bandana():
    size = 1024
    ys, xs = np.mgrid[0:size, 0:size].astype(np.float32)
    tx = (xs / size) % 1.0
    ty = (ys / size) % 1.0
    w = np.zeros((size, size), dtype=np.float32)

    # ---- skull ----
    skull = np.maximum(_ell(tx, ty, 0.5, 0.43, 0.165, 0.155), _ell(tx, ty, 0.5, 0.585, 0.112, 0.105))
    eyes = np.maximum(_ell(tx, ty, 0.437, 0.47, 0.052, 0.064, 0.25), _ell(tx, ty, 0.563, 0.47, 0.052, 0.064, -0.25))
    nose = _ell(tx, ty, 0.5, 0.535, 0.022, 0.03)
    teeth = np.zeros_like(w)
    for tx0 in (0.474, 0.5, 0.526):
        teeth = np.maximum(teeth, _ell(tx, ty, tx0, 0.655, 0.006, 0.042))
    skull_m = np.clip(skull * (1 - eyes) * (1 - nose) * (1 - teeth), 0, 1)
    w = np.maximum(w, skull_m)

    # ---- paisley / teardrop rings diagonally around the skull ----
    for (cx, cy, rot) in [(0.115, 0.13, 0.78), (0.885, 0.13, -0.78), (0.115, 0.87, -0.78), (0.885, 0.87, 0.78)]:
        w = np.maximum(w, _ring(tx, ty, cx, cy, 0.062, 0.095, rot, 0.5))
        w = np.maximum(w, _ell(tx, ty, cx, cy, 0.022, 0.034, rot))
        # small curl dot next to it
        w = np.maximum(w, _ell(tx, ty, cx + 0.085 * (1 if cx < 0.5 else -1), cy - 0.09 * (1 if cy < 0.5 else -1), 0.013, 0.013))

    # ---- small diamonds and dots ----
    for (cx, cy) in [(0.5, 0.13), (0.5, 0.87), (0.12, 0.5), (0.88, 0.5)]:
        d = _ell(tx, ty, cx, cy, 0.032, 0.032, np.pi / 4)
        d = np.clip(d * 1.15, 0, 1)
        w = np.maximum(w, d * (1 - _ell(tx, ty, cx, cy, 0.012, 0.012, np.pi / 4)))
        w = np.maximum(w, _ell(tx, ty, cx, cy, 0.0045, 0.0045))
    for (cx, cy) in [(0.3, 0.07), (0.7, 0.07), (0.3, 0.93), (0.7, 0.93), (0.07, 0.32), (0.93, 0.32), (0.07, 0.68), (0.93, 0.68),
                     (0.26, 0.24), (0.74, 0.24), (0.26, 0.76), (0.74, 0.76)]:
        w = np.maximum(w, _ell(tx, ty, cx, cy, 0.013, 0.013))
        w = np.maximum(w, _ring(tx, ty, cx, cy, 0.024, 0.024, 0.0, 0.55))

    # tiny stars between motifs
    for (cx, cy) in [(0.5, 0.27), (0.5, 0.74), (0.28, 0.5), (0.72, 0.5)]:
        w = np.maximum(w, _ell(tx, ty, cx, cy, 0.009, 0.009))

    # fabric wear: slightly uneven print
    wear = 0.9 + 0.1 * _tile_fbm(size, 24, 3, 77)
    w = np.clip(w * wear, 0, 1)

    bg = np.array([17, 17, 20], dtype=np.float32) / 255.0
    fg = np.array([236, 232, 223], dtype=np.float32) / 255.0
    rgb = bg[None, None, :] + (fg - bg)[None, None, :] * w[..., None]
    # subtle cloth noise
    n = _tile_fbm(size, 16, 3, 78)[..., None]
    rgb = np.clip(rgb + (n - 0.5) * 0.035, 0, 1)
    return _save("T_Bandana", rgb, "sRGB")


def make_all():
    return {
        "bandana": make_bandana(),
        "knit": make_knit(),
        "twill": make_twill(),
        "leather": make_leather(),
        "feather": make_feather(),
    }


TEX = make_all()
RESULT = {k: [v.size[0], v.size[1]] for k, v in TEX.items()}
