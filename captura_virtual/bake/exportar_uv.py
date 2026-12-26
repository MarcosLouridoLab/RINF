# -*- coding: utf-8 -*-
"""Guarda los triángulos UV (UVMap) del modelo original en bake/uv_original.npy (N×3×2, origen abajo-izq.).
Uso: blender -b --factory-startup escena_original_copia.blend --python exportar_uv.py"""
import os

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
tris = []
for nombre in ["Object_4", "Object_5"]:
    m = bpy.data.objects[nombre].data
    m.calc_loop_triangles()
    uv = m.uv_layers["UVMap"].data
    for t in m.loop_triangles:
        tris.append([tuple(uv[l].uv) for l in t.loops])
np.save(os.path.join(AQUI, "uv_original.npy"), np.array(tris, dtype=np.float32))
print(f"[UV] {len(tris)} triángulos")
