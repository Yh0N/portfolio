# -*- coding: utf-8 -*-
"""PBR material library (Principled BSDF + packed procedural textures)."""
import bpy

from duck_utils import col


def mat(name, rgba, rough=0.5, metal=0.0, coat=0.0, coat_rough=0.08, spec=0.5, emit=0.0,
        normal=None, n_strength=0.5, n_scale=(1, 1), alpha=1.0, blend=False,
        tex=None, tex_scale=(1, 1)):
    """Create (or fetch) a Principled BSDF material. No sheen on purpose: the glTF
    exporter turns sheen into a full-white KHR_materials_sheen that washes out fabrics."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Base Color"].default_value = rgba
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for key, val in (("Coat Weight", coat), ("Coat Roughness", coat_rough), ("Specular IOR Level", spec),
                     ("Emission Strength", emit), ("Alpha", alpha)):
        if key in b.inputs:
            b.inputs[key].default_value = val
    m.diffuse_color = (*rgba[:3], 1.0)

    def make_tex(img, scale, non_color):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale[0], scale[1], 1.0)
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = img
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
        return ti

    if tex is not None:
        img = bpy.data.images.get(tex)
        if img is not None:
            ti = make_tex(img, tex_scale, False)
            nt.links.new(ti.outputs["Color"], b.inputs["Base Color"])
    if normal is not None:
        img = bpy.data.images.get(normal)
        if img is not None:
            img.colorspace_settings.name = "Non-Color"
            ti = make_tex(img, n_scale, True)
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = n_strength
            nt.links.new(ti.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if blend:
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
        try:
            m.blend_method = "BLEND"
        except Exception:
            pass
    return m


def make_materials():
    M = {}
    # ---- plumage ----
    M["white"] = mat("Feathers_White", col(246, 243, 237), rough=0.62, normal="T_FeatherNormal", n_strength=0.45, n_scale=(4, 4))
    M["white_soft"] = mat("Feathers_White_Soft", col(250, 246, 238), rough=0.7, normal="T_FeatherNormal", n_strength=0.55, n_scale=(5, 5))
    M["hair"] = mat("Hair_White", col(253, 251, 247), rough=0.5, normal="T_FeatherNormal", n_strength=0.3, n_scale=(3, 2))
    # ---- polar fleece jacket ----
    M["fleece"] = mat("Jacket_Fleece_Orange", col(234, 88, 14), rough=0.94, normal="T_FleeceNormal", n_strength=0.95, n_scale=(7, 7))
    M["fleece_dark"] = mat("Jacket_Fleece_Rib_DarkOrange", col(202, 62, 8), rough=0.92, normal="T_FleeceNormal", n_strength=0.85, n_scale=(6, 3))
    M["fleece_seam"] = mat("Jacket_Seam_DarkOrange", col(184, 54, 6), rough=0.9)
    M["zipper"] = mat("Jacket_Zipper_Tape", col(58, 38, 22), rough=0.7)
    M["zip_metal"] = mat("Jacket_Zipper_Metal", col(196, 150, 96), rough=0.32, metal=0.8)
    # ---- headband ----
    M["band"] = mat("Headband_Knit_Orange", col(240, 116, 20), rough=0.86, normal="T_KnitNormal", n_strength=0.85, n_scale=(6, 3))
    M["band_light"] = mat("Headband_Rib_Light", col(249, 138, 38), rough=0.86, normal="T_KnitNormal", n_strength=0.9, n_scale=(8, 2))
    # ---- bill & mouth ----
    M["beak"] = mat("Bill_Orange", col(255, 148, 28), rough=0.28, coat=0.4, coat_rough=0.12, normal="T_LeatherNormal", n_strength=0.16, n_scale=(3, 3))
    M["beak_dark"] = mat("Bill_Lower_Orange", col(228, 102, 14), rough=0.34, coat=0.3, normal="T_LeatherNormal", n_strength=0.14, n_scale=(3, 3))
    M["beak_crease"] = mat("Bill_Crease", col(150, 60, 8), rough=0.5)
    M["nostril"] = mat("Bill_Nostril", col(132, 52, 6), rough=0.55)
    M["mouth"] = mat("Mouth_Dark", col(60, 24, 9), rough=0.6)
    M["tongue"] = mat("Tongue", col(238, 118, 108), rough=0.45)
    # ---- cargo pants ----
    M["cargo"] = mat("Pants_Twill_Black", col(34, 34, 40), rough=0.92, normal="T_TwillNormal", n_strength=0.75, n_scale=(7, 7))
    M["cargo_dark"] = mat("Pants_Twill_Dark", col(24, 24, 29), rough=0.9, normal="T_TwillNormal", n_strength=0.75, n_scale=(7, 7))
    M["cargo_seam"] = mat("Pants_Seam_Thread", col(70, 70, 78), rough=0.85)
    M["button"] = mat("Pants_Button_Metal", col(120, 120, 128), rough=0.35, metal=0.7)
    # ---- bandana ----
    M["bandana"] = mat("Bandana_Print", col(255, 255, 255), rough=0.74, tex="T_Bandana", tex_scale=(1, 1))
    M["bandana_ring"] = mat("Bandana_Print_Ring", col(255, 255, 255), rough=0.74, tex="T_Bandana", tex_scale=(1, 0.6))
    M["bandana_solid"] = mat("Bandana_Solid_Black", col(20, 20, 23), rough=0.78)
    # ---- sunglasses & eyes ----
    M["lens"] = mat("Glasses_Lens_Dark", col(30, 18, 9), rough=0.05, coat=1.0, coat_rough=0.02, spec=0.95, alpha=0.86, blend=True)
    M["frame"] = mat("Glasses_Frame_Orange", col(246, 124, 20), rough=0.22, coat=0.45, coat_rough=0.08)
    M["eye_white"] = mat("Eye_White", col(250, 248, 242), rough=0.22)
    M["iris"] = mat("Eye_Iris_Amber", col(190, 106, 16), rough=0.26, coat=0.25)
    M["pupil"] = mat("Eye_Pupil", col(9, 7, 6), rough=0.16, coat=0.35)
    M["shine"] = mat("Lens_Highlight", col(255, 240, 215), rough=0.2, emit=0.7)
    # ---- sneakers ----
    M["shoe_orange"] = mat("Sneaker_Leather_Orange", col(240, 108, 20), rough=0.4, coat=0.15, normal="T_LeatherNormal", n_strength=0.35, n_scale=(4, 4))
    M["shoe_white"] = mat("Sneaker_Leather_White", col(247, 244, 237), rough=0.44, coat=0.12, normal="T_LeatherNormal", n_strength=0.35, n_scale=(4, 4))
    M["sole"] = mat("Sneaker_Midsole_Cream", col(240, 234, 222), rough=0.55, normal="T_LeatherNormal", n_strength=0.12, n_scale=(4, 4))
    M["outsole"] = mat("Sneaker_Outsole_Orange", col(232, 90, 16), rough=0.55)
    M["laces"] = mat("Sneaker_Laces_Black", col(22, 22, 26), rough=0.62)
    M["swoosh"] = mat("Sneaker_Swoosh_Black", col(22, 24, 32), rough=0.32, coat=0.35)
    # ---- graphics ----
    M["text"] = mat("Graphics_Navy", col(24, 34, 66), rough=0.72)
    M["text_outline"] = mat("Graphics_Outline_Orange", col(150, 44, 6), rough=0.8)
    return M
