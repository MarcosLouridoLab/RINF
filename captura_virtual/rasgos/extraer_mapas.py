# -*- coding: utf-8 -*-
"""Extrae de la copia de la escena el mapa de normales (Image_2) y el ORM (Image_1) a PNG, y comprueba
si las capas UV que los usan (UVMap.001 / UVMap.002) coinciden con UVMap.
Uso: blender -b --factory-startup ../bake/escena_original_copia.blend --python extraer_mapas.py"""
import os

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
for nombre, archivo in [("Image_2", "normal_GT.png"), ("Image_1", "orm_GT.png")]:
    im = bpy.data.images[nombre]
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    np.save(os.path.join(AQUI, archivo.replace(".png", ".npy")), (px.reshape(h, w, 4)[::-1, :, :3] * 255).round().astype(np.uint8))
for n in ["Object_4", "Object_5"]:
    uv = bpy.data.objects[n].data.uv_layers
    base = np.empty(len(uv["UVMap"].data) * 2, np.float32)
    uv["UVMap"].data.foreach_get("uv", base)
    for otra in ["UVMap.001", "UVMap.002"]:
        x = np.empty_like(base)
        uv[otra].data.foreach_get("uv", x)
        print(f"[UV] {n} {otra}: max |diferencia| con UVMap = {np.abs(x - base).max():.6f}")
print("[MAPAS] hecho")
