# -*- coding: utf-8 -*-
"""
Captura virtual del Bloque A reutilizando ../captura_virtual.py (piloto) sin modificarlo.

Uso (un objeto por proceso de Blender):
  blender -b objetos/<id>/captura/escena_normalizada.blend --python captura_bloque_A.py -- <id>

Cambios respecto al piloto:
  - 4 anillos de cámaras: -15° (para ver la base), 10°, 35° y 60° × 24 posiciones = 96 fotos por iluminación.
  - A07 (relieve en panel): órbita solo frontal, acimut de -160° a -20° (cara del relieve hacia -Y).
Mismas tres iluminaciones, cámara (50 mm, 36 mm), resolución 3000×2000, 256 muestras y pases EXR.
Salida en objetos/<id>/captura/: <iluminación>/fotos, <iluminación>/pases, poses_camara.csv y captura.json.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
PILOTO = os.path.join(os.path.dirname(AQUI), "captura_virtual.py")
oid = sys.argv[sys.argv.index("--") + 1]

ELEVACIONES = [-15, 10, 35, 60]
ACIMUT = {"A07_amitabha_paradise": (-160.0, -20.0)}   # grados; por defecto 360° completos

# Carga las funciones del piloto sin ejecutar su main() (última línea del script).
fuente = open(PILOTO, encoding="utf-8").read()
assert fuente.rstrip().endswith("main()")
ns = {"__name__": "captura_piloto", "__file__": PILOTO}
exec(compile(fuente.rstrip()[: -len("main()")], PILOTO, "exec"), ns)

ns["MODELO"] = ""
ns["SALIDA"] = os.path.join(AQUI, "objetos", oid, "captura")
ns["ELEVACIONES_GRADOS"] = ELEVACIONES
rango = ACIMUT.get(oid)


def poses_orbita(centro, distancia):
    poses = []
    n = ns["VISTAS_POR_ANILLO"]
    for e in ns["ELEVACIONES_GRADOS"]:
        for i in range(n):
            if rango:
                a = math.radians(rango[0] + (rango[1] - rango[0]) * i / (n - 1))
            else:
                a = 2 * math.pi * i / n
            el = math.radians(e)
            pos = centro + distancia * Vector((math.cos(el) * math.cos(a), math.cos(el) * math.sin(a), math.sin(el)))
            poses.append((pos, (centro - pos).to_track_quat("-Z", "Y").to_euler()))
    return poses


ns["poses_orbita"] = poses_orbita

# Selecciona las piezas del objeto (el piloto usa la selección cuando MODELO está vacío).
bpy.ops.object.select_all(action="DESELECT")
for o in bpy.data.objects:
    if o.type == "MESH":
        o.select_set(True)
        bpy.context.view_layer.objects.active = o

os.makedirs(ns["SALIDA"], exist_ok=True)
with open(os.path.join(ns["SALIDA"], "captura.json"), "w", encoding="utf-8") as f:
    json.dump({"objeto": oid, "script_base": "captura_virtual.py (piloto)", "elevaciones": ELEVACIONES,
               "vistas_por_anillo": ns["VISTAS_POR_ANILLO"], "acimut_rango": rango, "focal_mm": ns["FOCAL_MM"],
               "sensor_mm": ns["SENSOR_MM"], "resolucion": ns["RESOLUCION"], "muestras": ns["MUESTRAS"],
               "iluminaciones": ns["ILUMINACIONES"], "luz_direccional": [ns["LUZ_ACIMUT"], ns["LUZ_ELEVACION"]],
               "sol": [ns["SOL_ACIMUT"], ns["SOL_ELEVACION"]], "blender": bpy.app.version_string}, f, indent=2)
ns["main"]()
