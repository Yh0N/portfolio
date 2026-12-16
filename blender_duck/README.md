# Streetwear Duck · Personaje 3D en Blender

Pato antropomórfico original de estética urbana, generado 100 % por código con **Blender 4.5**
(Python + `bpy`), sin modelos externos ni servicios de red.

![Render de estudio](renders/duck_studio_1920x1080.png)

## Contenido

```
blender_duck/
├─ create_duck.py              # Script principal (ejecuta todo el pipeline)
├─ duck_character.blend        # Archivo Blender editable
├─ scripts/                    # Módulos del generador
│  ├─ duck_config.py           # Rutas y constantes
│  ├─ duck_utils.py            # Helpers de modelado (bmesh, plumas, telas, UVs)
│  ├─ duck_textures.py         # Texturas procedurales (numpy) → textures/*.png
│  ├─ duck_materials.py        # Materiales PBR (Principled BSDF + normal maps)
│  ├─ duck_model.py            # Geometría del personaje
│  ├─ duck_rig.py              # Armature, skinning, control de mirada, colecciones
│  ├─ duck_anim.py             # Acciones: LookAround, Idle, Walk, Wave
│  ├─ duck_studio.py           # Estudio naranja, luces, cámara 16:9, renders
│  ├─ duck_export.py           # Exportación GLB, .blend y manifiestos
│  └─ verify_project.py        # Validación automática del .blend
├─ models/duck_character.glb   # GLB completo (personaje + animaciones)
├─ exports/streetwear_duck.glb # GLB para web (Three.js / React Three Fiber)
├─ exports/duck_manifest.json  # Metadatos del pipeline
├─ exports/validation_report.json
├─ textures/                   # T_Bandana.png + 5 mapas de normales
├─ renders/                    # Render 1920×1080 + vistas de control
└─ animations/                 # actions.json, contact sheet y vídeo de vista previa
```

## Uso

```bash
# Pipeline completo (texturas, modelo, rig, animaciones, estudio, renders, GLB y .blend)
blender --background --python create_duck.py

# Modo rápido (sin vídeo, 32 muestras)
blender --background --python create_duck.py -- --fast

# Solo construir + exportar (sin renders)
blender --background --python create_duck.py -- --no-render

# Validar el .blend generado
blender --background duck_character.blend --python scripts/verify_project.py
```

También se puede abrir `create_duck.py` en el workspace *Scripting* de Blender y pulsar **Run Script**.

## Personaje

- **291 piezas** de malla independientes con materiales PBR, UVs y nombres descriptivos.
- **Plumaje**: cráneo, mejillas esponjosas, ~75 mechones de pelo en 3 capas + flyaways, plumas de
  mejilla/sien/nuca generadas con curvas bézier ahusadas.
- **Cara**: pico superior e inferior independientes (mandíbula), fosas nasales, lengua, ojos con
  iris/pupila, gafas redondas naranjas con lentes oscuros semitransparentes.
- **Vestuario**: diadema de punto naranja con nudo, pañuelo negro con calavera y paisley (textura
  procedural 1024²), **chaqueta polar naranja** con cremallera, bolsillo canguro, capucha, puños y
  bajo acanalados y **“1934”** en la manga derecha; pantalones cargo negros holgados con bolsillo,
  botón, costuras y cordones; zapatillas high-top naranja/blanco/negro con cordones, swoosh y suela.
- **Texturas**: `T_Bandana` (sRGB) + mapas de normales de punto, polar, sarga, cuero y plumas.

## Rig (22 huesos)

`root → hips → spine → chest → neck → gaze_ctrl → head → {jaw, eye.L, eye.R}` más
`upper_arm / forearm / hand` y `thigh / shin / foot` en `.L` y `.R`.

| Control | Uso |
|---|---|
| `head` + `neck` | Giro de cabeza independiente del cuerpo (las gafas y el pelo están rígidamente ligados a `head`) |
| `jaw` | Pico inferior / boca (animaciones faciales futuras) |
| `eye.L`, `eye.R` | Ojos |
| `gaze_ctrl` + propiedades `gaze_yaw`, `gaze_pitch` | **Control paramétrico de la mirada** mediante drivers |

### Controlar la mirada por parámetro

En Blender, selecciona `Duck_Rig` → *Object Properties → Custom Properties*:

- `gaze_yaw` ∈ [-1, 1]: `+1` gira la mirada a la **izquierda del pato**, `-1` a su derecha.
- `gaze_pitch` ∈ [-1, 1]: `+1` mira hacia **arriba**, `-1` hacia abajo.

Desde Python:

```python
rig = bpy.data.objects["Duck_Rig"]
rig["gaze_yaw"] = 0.6      # +0.8 rad ≈ 46° (el rango total se reparte entre cuello y cabeza)
rig["gaze_pitch"] = 0.2
rig.update_tag()           # necesario al asignar desde script
```

En Three.js / React Three Fiber el GLB expone los huesos `gaze_ctrl`, `head`, `neck`, `jaw`,
`eye.L` y `eye.R`, de modo que puedes rotar `gaze_ctrl`/`head` en tiempo de ejecución o reproducir
el clip `LookAround`.

## Animaciones (`animations/actions.json`)

| Acción | Duración | Bucle | Descripción |
|---|---|---|---|
| **LookAround** | 10 s (240 f @ 24 fps) | Sí | Exploración visual: centro → izquierda → centro → derecha → centro, con micro-movimientos de cabeza/cuello, ojos y mandíbula. El cuerpo permanece totalmente inmóvil y las proporciones no cambian. |
| Idle | 4 s | Sí | Respiración y balanceo sutil con las manos en los bolsillos. |
| Walk | 1 s | Sí | Ciclo de caminata en el sitio. |
| Wave | 3 s | No | Saludo con la mano. |

`LookAround` es la acción activa del `.blend`; el fotograma 240 coincide con el 0 para un bucle sin saltos.

## Estudio y render

- Colección **Studio**: cámara `Studio_Camera` (58 mm, encuadre 16:9, vista 3/4) y 4 luces de área
  suaves (`Studio_Key`, `Studio_Fill`, `Studio_Rim`, `Studio_Top`). Sin objetos decorativos.
- Fondo naranja plano + suelo del mismo tono con **sombra de contacto suave** bajo los zapatos,
  compuesto en numpy sobre el render transparente (EEVEE Next).
- El personaje ocupa el **70.0 %** de la altura del encuadre (comprobado automáticamente).
- Render principal: `renders/duck_studio_1920x1080.png` (1920×1080).
- `animations/look_around_contact_sheet.png` y `animations/look_around_preview.mp4` muestran la animación.
