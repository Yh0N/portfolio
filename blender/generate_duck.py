import bpy
import math

# 1. Limpiar escena predeterminada
bpy.ops.wm.read_factory_settings(use_empty=True)

# Crear coleccion para el pato
duck_collection = bpy.data.collections.new("StreetwearDuck")
bpy.context.scene.collection.children.link(duck_collection)

def make_material(name, color_hex, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        # Convertir hex a sRGB float
        r = int(color_hex[1:3], 16) / 255.0
        g = int(color_hex[3:5], 16) / 255.0
        b = int(color_hex[5:7], 16) / 255.0
        bsdf.inputs['Base Color'].default_value = (r, g, b, 1.0)
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

# Materiales basados en el personaje
mat_white_feathers = make_material("WhiteFeathers", "#F8F8F8", roughness=0.6)
mat_orange_hoodie = make_material("OrangeHoodie", "#E04902", roughness=0.8)
mat_beak_orange = make_material("OrangeBeak", "#FFA000", roughness=0.3)
mat_black_pants = make_material("BlackCargoPants", "#18181B", roughness=0.7)
mat_dark_glasses = make_material("DarkSunglasses", "#0A0A0A", roughness=0.1, metallic=0.2)
mat_orange_glasses_frame = make_material("GlassesFrame", "#E04902", roughness=0.3)
mat_sneakers_orange = make_material("SneakersOrange", "#E04902", roughness=0.4)
mat_sneakers_white = make_material("SneakersWhite", "#FFFFFF", roughness=0.3)
mat_sneakers_black = make_material("SneakersBlack", "#111111", roughness=0.4)

# Jerarquía: Raíz (Pato completo)
bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
duck_root = bpy.context.active_object
duck_root.name = "Duck_Root"

# 2. CUERPO (Sudadera Streetwear Naranja)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=0.75, location=(0, 0, 1.45))
hoodie = bpy.context.active_object
hoodie.name = "Duck_Hoodie"
hoodie.scale = (1.05, 0.95, 1.15)
hoodie.data.materials.append(mat_orange_hoodie)
hoodie.parent = duck_root

# Dobladillo inferior de la sudadera
bpy.ops.mesh.primitive_torus_add(major_radius=0.72, minor_radius=0.12, location=(0, 0, 0.72))
hoodie_bottom = bpy.context.active_object
hoodie_bottom.name = "Hoodie_Bottom_Rib"
hoodie_bottom.data.materials.append(mat_orange_hoodie)
hoodie_bottom.parent = duck_root

# 3. PANTALONES CARGO (Negros oscuros)
# Pierna izquierda
bpy.ops.mesh.primitive_cylinder_add(radius=0.26, depth=0.8, location=(-0.32, 0, 0.45))
leg_l = bpy.context.active_object
leg_l.name = "Duck_Leg_L"
leg_l.data.materials.append(mat_black_pants)
leg_l.parent = duck_root

# Pierna derecha
bpy.ops.mesh.primitive_cylinder_add(radius=0.26, depth=0.8, location=(0.32, 0, 0.45))
leg_r = bpy.context.active_object
leg_r.name = "Duck_Leg_R"
leg_r.data.materials.append(mat_black_pants)
leg_r.parent = duck_root

# Bolsillos cargo laterales
bpy.ops.mesh.primitive_cube_add(size=0.22, location=(-0.56, 0.04, 0.42))
pocket_l = bpy.context.active_object
pocket_l.scale = (0.4, 0.9, 1.1)
pocket_l.data.materials.append(mat_black_pants)
pocket_l.parent = leg_l

bpy.ops.mesh.primitive_cube_add(size=0.22, location=(0.56, 0.04, 0.42))
pocket_r = bpy.context.active_object
pocket_r.scale = (0.4, 0.9, 1.1)
pocket_r.data.materials.append(mat_black_pants)
pocket_r.parent = leg_r

# 4. ZAPATILLAS SNEAKERS (Estilo Jordan 1 Naranja/Negro/Blanco)
def create_sneaker(name, x_pos):
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(x_pos, 0.08, 0.08))
    sole = bpy.context.active_object
    sole.name = f"{name}_Sole"
    sole.scale = (0.85, 1.7, 0.35)
    sole.data.materials.append(mat_sneakers_white)
    sole.parent = duck_root

    bpy.ops.mesh.primitive_cube_add(size=0.28, location=(x_pos, 0.06, 0.22))
    upper = bpy.context.active_object
    upper.name = f"{name}_Upper"
    upper.scale = (0.8, 1.5, 0.6)
    upper.data.materials.append(mat_sneakers_orange)
    upper.parent = sole
    return sole

create_sneaker("Sneaker_L", -0.34)
create_sneaker("Sneaker_R", 0.34)

# 5. BRAZOS METIDOS EN LOS BOLSILLOS (Estilo relajado del pato)
bpy.ops.mesh.primitive_torus_add(major_radius=0.45, minor_radius=0.15, location=(-0.65, 0.1, 1.25), rotation=(0.4, -0.6, 0.2))
arm_l = bpy.context.active_object
arm_l.name = "Duck_Arm_L"
arm_l.scale = (0.7, 0.9, 1.3)
arm_l.data.materials.append(mat_orange_hoodie)
arm_l.parent = duck_root

bpy.ops.mesh.primitive_torus_add(major_radius=0.45, minor_radius=0.15, location=(0.65, 0.1, 1.25), rotation=(0.4, 0.6, -0.2))
arm_r = bpy.context.active_object
arm_r.name = "Duck_Arm_R"
arm_r.scale = (0.7, 0.9, 1.3)
arm_r.data.materials.append(mat_orange_hoodie)
arm_r.parent = duck_root

# 6. CABEZA INTERACTIVA (Head Root para rotación suave con mouse)
bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 2.3))
head_root = bpy.context.active_object
head_root.name = "Duck_Head_Rotator"
head_root.parent = duck_root

# Cuello
bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.45, location=(0, 0, 2.05))
neck = bpy.context.active_object
neck.name = "Duck_Neck"
neck.data.materials.append(mat_white_feathers)
neck.parent = head_root

# Cabeza de plumas blancas
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=0.55, location=(0, 0, 2.45))
head_mesh = bpy.context.active_object
head_mesh.name = "Duck_Head_Mesh"
head_mesh.scale = (1.0, 1.1, 1.05)
head_mesh.data.materials.append(mat_white_feathers)
head_mesh.parent = head_root

# Pico de pato (Beak)
bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0, 0.52, 2.38))
beak = bpy.context.active_object
beak.name = "Duck_Beak"
beak.scale = (1.3, 1.7, 0.38)
beak.data.materials.append(mat_beak_orange)
beak.parent = head_root

# Cinta de la cabeza naranja (Headband)
bpy.ops.mesh.primitive_torus_add(major_radius=0.53, minor_radius=0.08, location=(0, -0.02, 2.62), rotation=(0.2, 0, 0))
headband = bpy.context.active_object
headband.name = "Duck_Headband"
headband.data.materials.append(mat_orange_hoodie)
headband.parent = head_root

# Gafas de Sol Redondas (Streetwear Sunglasses)
# Lente Izquierda
bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=0.05, location=(-0.25, 0.44, 2.52), rotation=(1.57, 0, 0))
glass_l = bpy.context.active_object
glass_l.name = "Sunglasses_Lens_L"
glass_l.data.materials.append(mat_dark_glasses)
glass_l.parent = head_root

# Lente Derecha
bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=0.05, location=(0.25, 0.44, 2.52), rotation=(1.57, 0, 0))
glass_r = bpy.context.active_object
glass_r.name = "Sunglasses_Lens_R"
glass_r.data.materials.append(mat_dark_glasses)
glass_r.parent = head_root

# Marco/Montura naranja de las gafas
bpy.ops.mesh.primitive_torus_add(major_radius=0.19, minor_radius=0.03, location=(-0.25, 0.45, 2.52), rotation=(1.57, 0, 0))
frame_l = bpy.context.active_object
frame_l.data.materials.append(mat_orange_glasses_frame)
frame_l.parent = head_root

bpy.ops.mesh.primitive_torus_add(major_radius=0.19, minor_radius=0.03, location=(0.25, 0.45, 2.52), rotation=(1.57, 0, 0))
frame_r = bpy.context.active_object
frame_r.data.materials.append(mat_orange_glasses_frame)
frame_r.parent = head_root

# Puente de las gafas
bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=0.15, location=(0, 0.45, 2.52), rotation=(0, 1.57, 0))
frame_bridge = bpy.context.active_object
frame_bridge.data.materials.append(mat_orange_glasses_frame)
frame_bridge.parent = head_root

# Pelo esponjoso superior
for i, pos in enumerate([(-0.15, -0.05, 3.0), (0.0, -0.08, 3.08), (0.16, -0.06, 2.98), (0, 0.1, 2.95)]):
    bpy.ops.mesh.primitive_cone_add(radius1=0.14, depth=0.35, location=pos, rotation=(-0.3, 0.1 * i, 0))
    tuft = bpy.context.active_object
    tuft.name = f"Feather_Tuft_{i}"
    tuft.data.materials.append(mat_white_feathers)
    tuft.parent = head_root

# Suavizado de normales en todas las mallas
for obj in bpy.data.objects:
    if obj.type == 'MESH':
        for poly in obj.data.polygons:
            poly.use_smooth = True

# Guardar archivo .blend
blend_filepath = "C:/Users/jhon1/Desktop/portafolio/portfolio/blender/streetwear_duck.blend"
bpy.ops.wm.save_as_mainfile(filepath=blend_filepath)
print(f"Modelo guardado exitosamente en: {blend_filepath}")

# Exportar modelo a formato optimizado para web GLB (para Three.js)
glb_filepath = "C:/Users/jhon1/Desktop/portafolio/portfolio/public/streetwear_duck.glb"
bpy.ops.export_scene.gltf(
    filepath=glb_filepath,
    export_format='GLB',
    use_selection=False,
    export_apply=True
)
print(f"Modelo GLB web exportado exitosamente en: {glb_filepath}")
