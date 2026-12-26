# -*- coding: utf-8 -*-
"""
Bake de un objeto del Bloque A al UV original, pieza a pieza (generaliza captura_virtual/bake/*.py del piloto).

Uso: blender -b objetos/<id>/captura/escena_normalizada.blend --python bake_objeto.py -- <id> <tarea> [...]
  tareas:
    gt                 -> bake/gt/<pieza>/textura_original.png, uv_triangulos.npy (+ normal_GT.png si hay)
    sombreado          -> bake/<ilum>/<pieza>/sombreado_GT.exr   (difuso directo+indirecto, luces de la captura)
    <COND>             -> bake/<ilum>/<pieza>/bake_<COND>_m0.npy y _m16.npy desde la reconstrucción de esa condición
                          (RAW: rc/reconstruccion_<ilum>/modelo_<ilum>.obj; otras: rc/reconstruccion_<ilum>_<cond>/...)
Igual que el piloto:
  - Bake EMIT selected-to-active; la reconstrucción emite su PNG leído como Non-Color y el destino es float
    Non-Color del tamaño de la textura base de la pieza (los valores sRGB pasan sin conversión).
  - Cage de extrusión del 1 % y distancia máxima de rayo del 2 % del radio de la esfera envolvente del objeto.
  - Márgenes 0 (medida) y 16 px (textura publicable). Muestras: 16 (EMIT) y 256 (sombreado).
Las piezas se hornean de una en una (activa = pieza; seleccionados = reconstrucción).
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
PILOTO = os.path.join(os.path.dirname(AQUI), "captura_virtual.py")
ILUMINACIONES = ["difusa", "direccional", "sol"]
EXTRUSION_REL, DISTANCIA_REL, MARGEN_PX = 0.01, 0.02, 16

args = sys.argv[sys.argv.index("--") + 1:]
oid, tareas = args[0], args[1:]
BASE = os.path.join(AQUI, "objetos", oid)
BAKE = os.path.join(BASE, "bake")
piezas = sorted([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: o.name)

# Funciones de luz del piloto (sin ejecutar su main)
fuente = open(PILOTO, encoding="utf-8").read().rstrip()
ns = {"__name__": "captura_piloto", "__file__": PILOTO}
exec(compile(fuente[: -len("main()")], PILOTO, "exec"), ns)


def a_numpy(img):
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(h, w, 4)[::-1].copy()


def textura_base(o):
    for slot in o.material_slots:
        m = slot.material
        if not m or not m.node_tree:
            continue
        for l in m.node_tree.links:
            if l.to_socket.name == "Base Color" and l.from_node.type == "TEX_IMAGE":
                return l.from_node.image
    raise RuntimeError(f"{o.name}: sin textura base")


def textura_normal(o):
    for slot in o.material_slots:
        m = slot.material
        for l in (m.node_tree.links if m and m.node_tree else []):
            if l.to_node.type == "NORMAL_MAP" and l.from_node.type == "TEX_IMAGE":
                return l.from_node.image
    return None


def esfera():
    pts = [o.matrix_world @ v.co for o in piezas for v in o.data.vertices]
    mn = Vector([min(p[i] for p in pts) for i in range(3)])
    mx = Vector([max(p[i] for p in pts) for i in range(3)])
    c = (mn + mx) / 2
    return c, max((p - c).length for p in pts)


def configurar_cycles(muestras):
    esc = bpy.context.scene
    esc.render.engine = "CYCLES"
    esc.cycles.samples = muestras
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


def destino(o, nombre, float_buffer=True):
    tam = textura_base(o).size[:]
    img = bpy.data.images.new(nombre, tam[0], tam[1], alpha=True, float_buffer=float_buffer)
    img.colorspace_settings.name = "Non-Color"
    for slot in o.material_slots:
        nt = slot.material.node_tree
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        nt.nodes.active = n
    return img


def limpiar_destino(img, rgba):
    img.generated_color = rgba
    img.source = "GENERATED"
    img.generated_type = "BLANK"


def tarea_gt():
    for o in piezas:
        d = os.path.join(BAKE, "gt", o.name)
        os.makedirs(d, exist_ok=True)
        for img, nombre in ((textura_base(o), "textura_original.png"), (textura_normal(o), "normal_GT.png")):
            if img is None:
                continue
            copia = img.copy()
            copia.filepath_raw = os.path.join(d, nombre)
            copia.file_format = "PNG"
            copia.save()
        m = o.data
        m.calc_loop_triangles()
        uv = m.uv_layers.active.data
        tris = np.array([[tuple(uv[l].uv) for l in t.loops] for t in m.loop_triangles], np.float32)
        np.save(os.path.join(d, "uv_triangulos.npy"), tris)
        print(f"[GT] {o.name}: textura {textura_base(o).size[:]}, {len(tris)} triángulos UV")


def tarea_sombreado():
    configurar_cycles(256)
    centro, radio = ns["esfera_envolvente"](piezas)
    for ilum in ILUMINACIONES:
        ns["preparar_iluminacion"](ilum, centro, radio)
        bake = bpy.context.scene.render.bake
        bake.use_pass_direct, bake.use_pass_indirect, bake.use_pass_color = True, True, False
        for o in piezas:
            img = destino(o, f"sombra_{o.name}_{ilum}")
            limpiar_destino(img, (0, 0, 0, 1))
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=0, use_clear=True,
                                target="IMAGE_TEXTURES")
            d = os.path.join(BAKE, ilum, o.name)
            os.makedirs(d, exist_ok=True)
            img.filepath_raw = os.path.join(d, "sombreado_GT.exr")
            img.file_format = "OPEN_EXR"
            img.save()
            print(f"[SOMBRA] {ilum}/{o.name}")


def importar_rec(ilum, cond):
    sub = f"reconstruccion_{ilum}" if cond == "RAW" else f"reconstruccion_{ilum}_{cond.lower()}"
    nombre = f"modelo_{ilum}" if cond == "RAW" else f"modelo_{ilum}_{cond.lower()}"
    ruta = os.path.join(BASE, "rc", sub, nombre + ".obj")
    antes = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=ruta, forward_axis="Y", up_axis="Z")
    rec = [o for o in bpy.data.objects if o not in antes and o.type == "MESH"][0]
    png = [l.split(None, 1)[1].strip() for l in open(ruta.replace(".obj", ".mtl"), encoding="utf-8")
           if l.startswith("map_Kd")][0]
    img = bpy.data.images.load(os.path.join(os.path.dirname(ruta), png))
    img.colorspace_settings.name = "Non-Color"
    mat = bpy.data.materials.new(f"emision_{ilum}_{cond}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    tex, em, out = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    tex.image, tex.interpolation = img, "Linear"
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    rec.data.materials.clear()
    rec.data.materials.append(mat)
    return rec


def tarea_condicion(cond):
    configurar_cycles(16)
    _, radio = esfera()
    for ilum in ILUMINACIONES:
        rec = importar_rec(ilum, cond)
        for o in piezas:
            img = destino(o, f"bake_{o.name}_{ilum}_{cond}")
            d = os.path.join(BAKE, ilum, o.name)
            os.makedirs(d, exist_ok=True)
            pref = "bake" if cond == "RAW" else f"bake_{cond}"
            for margen in (0, MARGEN_PX):
                limpiar_destino(img, (0, 0, 0, 0))
                bpy.ops.object.select_all(action="DESELECT")
                rec.select_set(True)
                o.select_set(True)
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.bake(type="EMIT", use_selected_to_active=True, cage_extrusion=EXTRUSION_REL * radio,
                                    max_ray_distance=DISTANCIA_REL * radio, margin=margen, margin_type="EXTEND",
                                    use_clear=True, target="IMAGE_TEXTURES")
                np.save(os.path.join(d, f"{pref}_m{margen}.npy"), a_numpy(img))
            print(f"[BAKE] {cond} {ilum}/{o.name}")
        bpy.data.objects.remove(rec, do_unlink=True)


for t in tareas:
    if t == "gt":
        tarea_gt()
    elif t == "sombreado":
        tarea_sombreado()
    else:
        tarea_condicion(t)
