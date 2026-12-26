# -*- coding: utf-8 -*-
"""Importa cada GLB del Bloque A en Blender (escena vacía) y anota dimensiones (m, Z arriba tras el
importador glTF), número de objetos de malla, materiales y si la textura base y la de normales
quedan conectadas. Salida: bloque_A/inspeccion_blender.csv
Uso: blender -b --factory-startup --python inspeccionar_glb_blender.py"""
import csv
import glob
import os

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
filas = []
for ruta in sorted(glob.glob(os.path.join(AQUI, "objetos", "*", "original", "*.glb"))):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=ruta)
    mallas = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in mallas for v in o.data.vertices]
    mn = [min(p[i] for p in pts) for i in range(3)]
    mx = [max(p[i] for p in pts) for i in range(3)]
    base = normal = False
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        for l in m.node_tree.links:
            if l.to_socket.name == "Base Color" and l.from_node.type == "TEX_IMAGE":
                base = True
            if l.to_node.type == "NORMAL_MAP" and l.from_node.type == "TEX_IMAGE":
                normal = True
    filas.append({"id": ruta.split(os.sep)[-3], "pieza": os.path.basename(ruta), "objetos_malla": len(mallas),
                  "vertices": sum(len(o.data.vertices) for o in mallas),
                  "dim_x_m": round(mx[0] - mn[0], 4), "dim_y_m": round(mx[1] - mn[1], 4), "dim_z_m": round(mx[2] - mn[2], 4),
                  "centro": " ".join(f"{(a + b) / 2:.4f}" for a, b in zip(mn, mx)),
                  "materiales": len([m for m in bpy.data.materials if m.users]),
                  "base_conectada": base, "normal_conectada": normal})
    print("[GLB]", filas[-1], flush=True)
with open(os.path.join(AQUI, "inspeccion_blender.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
