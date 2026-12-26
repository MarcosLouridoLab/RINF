# -*- coding: utf-8 -*-
"""
Sombreado exacto de cada iluminación de captura, horneado sobre el UV original.

Uso: blender -b --factory-startup escena_original_copia.blend --python bake_sombreado.py -- <ilum> [...]

Reproduce las luces de captura_virtual.py (mismas constantes, mismo centro y radio, calculados
como allí a partir de Object_4, que era el objeto seleccionado) y hornea con Cycles un bake
DIFFUSE con solo DIRECT + INDIRECT (sin COLOR). El resultado es el sombreado difuso
(irradiancia/π relativa) por téxel, sin albedo, en lineal.
Salida: <ilum>/bake_uv_original/sombreado_GT.exr (float, 4096², Non-Color; téxeles fuera del UV a 0).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
ORIGINALES = ["Object_4", "Object_5"]
UV = "UVMap"
MUESTRAS = 256
# Constantes de captura_virtual.py
LUZ_ACIMUT, LUZ_ELEVACION = 45.0, 45.0
SOL_ACIMUT, SOL_ELEVACION = 120.0, 35.0


def esfera_envolvente(o):
    puntos = [o.matrix_world @ v.co for v in o.data.vertices]
    mn = Vector((min(p.x for p in puntos), min(p.y for p in puntos), min(p.z for p in puntos)))
    mx = Vector((max(p.x for p in puntos), max(p.y for p in puntos), max(p.z for p in puntos)))
    centro = (mn + mx) / 2
    return centro, max((p - centro).length for p in puntos)


def direccion(acimut, elevacion):
    a, e = math.radians(acimut), math.radians(elevacion)
    return Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))


def fondo(color, fuerza):
    mundo = bpy.context.scene.world or bpy.data.worlds.new("CV_Mundo")
    bpy.context.scene.world = mundo
    mundo.use_nodes = True
    nodos = mundo.node_tree.nodes
    nodos.clear()
    bg = nodos.new("ShaderNodeBackground")
    out = nodos.new("ShaderNodeOutputWorld")
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = fuerza
    mundo.node_tree.links.new(bg.outputs["Background"], out.inputs["Surface"])


def nueva_luz(nombre, tipo, posicion, objetivo, energia, **extra):
    datos = bpy.data.lights.new(nombre, tipo)
    datos.energy = energia
    for k, v in extra.items():
        setattr(datos, k, v)
    luz = bpy.data.objects.new(nombre, datos)
    bpy.context.scene.collection.objects.link(luz)
    luz.location = posicion
    luz.rotation_euler = (objetivo - posicion).to_track_quat("-Z", "Y").to_euler()


def preparar_iluminacion(nombre, centro, radio):
    for o in list(bpy.data.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)
    if nombre == "difusa":
        fondo((1.0, 1.0, 1.0), 1.0)
    elif nombre == "direccional":
        fondo((1.0, 1.0, 1.0), 0.05)
        pos = centro + direccion(LUZ_ACIMUT, LUZ_ELEVACION) * radio * 4
        nueva_luz("CV_Luz_Foco", "AREA", pos, centro, 400.0 * radio ** 2, size=radio * 0.5)
    elif nombre == "sol":
        fondo((0.55, 0.70, 1.0), 0.3)
        pos = centro + direccion(SOL_ACIMUT, SOL_ELEVACION) * radio * 10
        nueva_luz("CV_Luz_Sol", "SUN", pos, centro, 4.0, angle=math.radians(0.53))
    else:
        raise RuntimeError(nombre)


def configurar_cycles():
    esc = bpy.context.scene
    esc.render.engine = "CYCLES"
    esc.cycles.samples = MUESTRAS
    esc.cycles.use_denoising = False
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = tipo
            prefs.get_devices()
            if any(d.type != "CPU" for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type != "CPU"
                esc.cycles.device = "GPU"
                return
        except TypeError:
            continue


def main():
    ilums = sys.argv[sys.argv.index("--") + 1:]
    configurar_cycles()
    centro, radio = esfera_envolvente(bpy.data.objects["Object_4"])
    print(f"[SOMBRA] centro={tuple(round(c, 4) for c in centro)} radio={radio:.4f}")
    for n in ORIGINALES:
        bpy.data.objects[n].data.uv_layers.active = bpy.data.objects[n].data.uv_layers[UV]
    img = bpy.data.images.new("sombreado", 4096, 4096, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    for mat in {s.material for n in ORIGINALES for s in bpy.data.objects[n].material_slots}:
        nodo = mat.node_tree.nodes.new("ShaderNodeTexImage")
        nodo.image = img
        mat.node_tree.nodes.active = nodo
    bpy.ops.object.select_all(action="DESELECT")
    for n in ORIGINALES:
        bpy.data.objects[n].select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects[ORIGINALES[0]]
    for ilum in ilums:
        preparar_iluminacion(ilum, centro, radio)
        img.generated_color = (0, 0, 0, 1)
        img.source = "GENERATED"
        bake = bpy.context.scene.render.bake
        bake.use_pass_direct, bake.use_pass_indirect, bake.use_pass_color = True, True, False
        # Varios objetos activos a la vez, sin margen para no pisar islas vecinas.
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=0,
                            use_clear=True, target="IMAGE_TEXTURES")
        ruta = os.path.join(CAPTURA, ilum, "bake_uv_original", "sombreado_GT.exr")
        img.filepath_raw = ruta
        img.file_format = "OPEN_EXR"
        bpy.context.scene.render.image_settings.exr_codec = "ZIP"
        img.save()
        print(f"[SOMBRA] {ilum}: {ruta}")


main()
