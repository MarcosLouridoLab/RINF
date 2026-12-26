# -*- coding: utf-8 -*-
"""
Bake de la textura reconstruida (RealityScan) sobre el UV del modelo original.

Uso (Blender en background, sobre la COPIA de la escena):
  blender -b --factory-startup escena_original_copia.blend --python bake_textura.py -- <iluminacion> [<iluminacion> ...]

- Original: Object_4 + Object_5 (glTF de Sketchfab, matriz mundo identidad), UV "UVMap",
  textura base Image_0 (4096², sRGB). Se unen en un objeto activo solo en memoria.
- Reconstrucción: captura_virtual/<ilum>/reconstruccion_rc/modelo_<ilum>.obj, importado sin
  cambio de ejes (RS exporta en el sistema local de Blender, Z arriba).
- Bake Cycles tipo EMIT, selected-to-active: la reconstrucción emite su PNG leído como
  Non-Color y la imagen destino es float Non-Color, así que los valores del PNG pasan sin
  ninguna conversión de color (quedan codificados en sRGB, igual que Image_0).
- Salida intermedia: <ilum>/bake_uv_original/bake_<margen>.npy (RGBA float, origen arriba-izq.).
  comparar_bake.py escribe los PNG y las métricas.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
ORIGINALES = ["Object_4", "Object_5"]
TEXTURA_ORIGINAL = "Image_0"
UV = "UVMap"
EXTRUSION_REL = 0.01     # cage: 1 % del radio de la esfera envolvente
DISTANCIA_REL = 0.02     # distancia máxima del rayo: 2 % del radio
MARGEN_PX = 16
MUESTRAS = 16


def a_numpy(img):
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(h, w, 4)[::-1].copy()   # Blender guarda de abajo arriba


def preparar_original():
    objs = [bpy.data.objects[n] for n in ORIGINALES]
    for o in objs:
        assert all(abs(a - b) < 1e-6 for fila_a, fila_b in zip(o.matrix_world, np.eye(4)) for a, b in zip(fila_a, fila_b)), o.name
        o.data.uv_layers.active = o.data.uv_layers[UV]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    activo = bpy.context.view_layer.objects.active
    pts = [v.co for v in activo.data.vertices]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centro = (mn + mx) / 2
    radio = max((p - centro).length for p in pts)
    return activo, radio, (tuple(mn), tuple(mx))


def importar_reconstruccion(ilum, cond="RAW"):
    if cond == "RAW":
        ruta = os.path.join(CAPTURA, ilum, "reconstruccion_rc", f"modelo_{ilum}.obj")
    else:
        ruta = os.path.join(CAPTURA, ilum, f"reconstruccion_rc_{cond.lower()}", f"modelo_{ilum}_{cond.lower()}.obj")
    antes = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=ruta, forward_axis="Y", up_axis="Z")
    nuevos = [o for o in bpy.data.objects if o not in antes and o.type == "MESH"]
    assert len(nuevos) == 1, nuevos
    rec = nuevos[0]
    # Material de emisión con la textura reconstruida, leída como Non-Color (valores crudos).
    png = [l.split(None, 1)[1].strip() for l in open(ruta.replace(".obj", ".mtl"), encoding="utf-8") if l.startswith("map_Kd")][0]
    img = bpy.data.images.load(os.path.join(os.path.dirname(ruta), png))
    img.colorspace_settings.name = "Non-Color"
    mat = bpy.data.materials.new(f"emision_{ilum}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    rec.data.materials.clear()
    rec.data.materials.append(mat)
    pts = [v.co for v in rec.data.vertices]
    caja = (tuple(min(p[i] for p in pts) for i in range(3)), tuple(max(p[i] for p in pts) for i in range(3)))
    return rec, img.size[:], caja


def preparar_destino(activo, tam):
    img = bpy.data.images.new("bake_destino", width=tam[0], height=tam[1], alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    for slot in activo.material_slots:
        nt = slot.material.node_tree
        nodo = nt.nodes.new("ShaderNodeTexImage")
        nodo.image = img
        nt.nodes.active = nodo
    return img


def configurar_cycles():
    esc = bpy.context.scene
    esc.render.engine = "CYCLES"
    esc.cycles.samples = MUESTRAS
    esc.cycles.use_denoising = False
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for tipo in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = tipo
                prefs.get_devices()
                if any(d.type != "CPU" for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type != "CPU"
                    esc.cycles.device = "GPU"
                    break
            except TypeError:
                continue
    except Exception:
        esc.cycles.device = "CPU"


def hornear(activo, rec, destino, radio, margen):
    destino.generated_color = (0, 0, 0, 0)
    destino.source = "GENERATED"
    destino.generated_type = "BLANK"
    bpy.ops.object.select_all(action="DESELECT")
    rec.select_set(True)
    activo.select_set(True)
    bpy.context.view_layer.objects.active = activo
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=True,
                        cage_extrusion=EXTRUSION_REL * radio,
                        max_ray_distance=DISTANCIA_REL * radio,
                        margin=margen, margin_type="EXTEND", use_clear=True,
                        target="IMAGE_TEXTURES")
    return a_numpy(destino)


def main():
    # Argumentos: <ilum> (condición RAW) o <ilum>:<COND> (p. ej. difusa:GEN).
    trabajos = [(a.split(":") + ["RAW"])[:2] for a in sys.argv[sys.argv.index("--") + 1:]]
    configurar_cycles()
    original = bpy.data.images[TEXTURA_ORIGINAL]
    if any(cond == "RAW" for _, cond in trabajos):
        np.save(os.path.join(AQUI, "textura_original.npy"), a_numpy(original))
    activo, radio, caja_o = preparar_original()
    print(f"[BAKE] radio={radio:.4f} caja_original={caja_o}")
    destino = preparar_destino(activo, original.size[:])
    for ilum, cond in trabajos:
        rec, tam_rec, caja_r = importar_reconstruccion(ilum, cond)
        print(f"[BAKE] {ilum}/{cond}: textura reconstruida {tam_rec}, caja={caja_r}")
        dsal = os.path.join(CAPTURA, ilum, "bake_uv_original")
        os.makedirs(dsal, exist_ok=True)
        prefijo = "bake" if cond == "RAW" else f"bake_{cond}"
        for margen in (0, MARGEN_PX):
            np.save(os.path.join(dsal, f"{prefijo}_m{margen}.npy"), hornear(activo, rec, destino, radio, margen))
        bpy.data.objects.remove(rec, do_unlink=True)
        print(f"[BAKE] {ilum}: hecho")


main()
