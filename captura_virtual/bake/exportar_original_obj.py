# -*- coding: utf-8 -*-
"""Exporta el modelo original (Object_4 + Object_5, UV 'UVMap') a tratamientos_manuales/modelo_original.obj.
Sin cambio de ejes (Z arriba, como en Blender y en RealityScan). Uso:
  blender -b --factory-startup escena_original_copia.blend --python exportar_original_obj.py"""
import os

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(os.path.dirname(AQUI), "tratamientos_manuales")
os.makedirs(SALIDA, exist_ok=True)
bpy.ops.object.select_all(action="DESELECT")
for n in ["Object_4", "Object_5"]:
    o = bpy.data.objects[n]
    o.data.uv_layers.active = o.data.uv_layers["UVMap"]
    o.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects["Object_4"]
bpy.ops.wm.obj_export(filepath=os.path.join(SALIDA, "modelo_original.obj"), export_selected_objects=True,
                      forward_axis="Y", up_axis="Z", export_uv=True, export_normals=True,
                      export_materials=False, apply_modifiers=True)
print("[OBJ] exportado")
