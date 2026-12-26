# -*- coding: utf-8 -*-
"""
Normaliza cada objeto del Bloque A para la captura virtual y guarda
objetos/<id>/captura/escena_normalizada.blend (+ vistas de control en captura/control_orientacion.png).

Pasos por objeto:
  1. Importa todas las piezas (GLB) en una escena vacía. El importador glTF de Blender ya pasa de Y arriba a Z arriba.
  2. Aplica la orientación de visualización de Voyager de cada pieza (rotation/translation de document.json,
     definidas en el sistema glTF Y-arriba): M_blender = C · T(t) · R(q) · C⁻¹, con C = giro de +90° en X.
  3. Pasa a metros. Unidad efectiva: la declarada en document.json, salvo que la geometría mida más de 10
     unidades en su lado mayor, en cuyo caso se toma como mm (caso A10). Se anota en normalizacion.csv.
  4. Centra el conjunto en el origen (centro de la caja envolvente) sin cambiar la escala relativa entre piezas.
No se tocan los GLB originales. Uso: blender -b --factory-startup --python normalizar_objetos.py [-- A01 A05 ...]
"""
import csv
import glob
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
UNIDAD = {"m": 1.0, "cm": 0.01, "mm": 0.001, "in": 0.0254, "ft": 0.3048}
C = Matrix.Rotation(math.radians(90), 4, "X")   # glTF (Y arriba) -> Blender (Z arriba)
# Correcciones manuales de orientación tras revisar control_orientacion_todos.jpg (eje, grados).
# A04: tras la transformación de Voyager el aguamanil queda tumbado de lado; -90° en X lo pone de pie.
CORRECCION = {"A04_gong_ewer": ("X", -90)}


def caja(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    mn = Vector([min(p[i] for p in pts) for i in range(3)])
    mx = Vector([max(p[i] for p in pts) for i in range(3)])
    return mn, mx


def vistas_control(ruta_png, objs):
    """Render rápido (Workbench) desde el frente (-Y) y el lateral (+X) para comprobar que el objeto queda de pie."""
    esc = bpy.context.scene
    esc.render.engine = "BLENDER_WORKBENCH"
    esc.display.shading.light = "STUDIO"
    esc.display.shading.color_type = "TEXTURE"
    esc.render.resolution_x, esc.render.resolution_y = 512, 512
    mn, mx = caja(objs)
    r = (mx - mn).length / 2
    cam = bpy.data.objects.new("cam_control", bpy.data.cameras.new("cam_control"))
    esc.collection.objects.link(cam)
    esc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.2 * r
    salidas = []
    for nombre, pos in (("frente", Vector((0, -4 * r, 0))), ("lado", Vector((4 * r, 0, 0)))):
        cam.location = pos
        cam.rotation_euler = (-pos).to_track_quat("-Z", "Y").to_euler()
        esc.render.filepath = ruta_png.replace(".png", f"_{nombre}.png")
        bpy.ops.render.render(write_still=True)
        salidas.append(esc.render.filepath)
    bpy.data.objects.remove(cam, do_unlink=True)
    return salidas


def normalizar(dir_obj):
    oid = os.path.basename(dir_obj)
    fuente = json.load(open(os.path.join(dir_obj, "original", "fuente.json"), encoding="utf-8"))
    modelos = fuente["document_json_models"]
    glbs = sorted(glob.glob(os.path.join(dir_obj, "original", "*.glb")))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    piezas = []
    for i, ruta in enumerate(glbs):
        antes = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=ruta)
        nuevos = [o for o in bpy.data.objects if o not in antes]
        # Hornea la jerarquía del glTF en las mallas y elimina los vacíos.
        mallas = [o for o in nuevos if o.type == "MESH"]
        for o in mallas:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
        for o in nuevos:
            if o.type != "MESH":
                bpy.data.objects.remove(o, do_unlink=True)
        mdl = modelos[i] if i < len(modelos) else modelos[0]
        t = Vector(mdl.get("translation") or (0, 0, 0))
        q = mdl.get("rotation") or (0, 0, 0, 1)
        M = C @ Matrix.Translation(t) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4() @ C.inverted()
        for o in mallas:
            o.matrix_world = M @ o.matrix_world
            o.name = f"{oid}_pieza{i + 1:02d}"
        piezas += mallas
    if oid in CORRECCION:
        eje, grados = CORRECCION[oid]
        R = Matrix.Rotation(math.radians(grados), 4, eje)
        for o in piezas:
            o.matrix_world = R @ o.matrix_world
    mn, mx = caja(piezas)
    lado = max(mx - mn)
    declarada = (modelos[0].get("units") or "m").lower()
    unidad = declarada
    if UNIDAD.get(declarada, 1.0) == 1.0 and lado > 10:
        unidad = "mm"
    s = UNIDAD.get(unidad, 1.0)
    for o in piezas:
        o.matrix_world = Matrix.Scale(s, 4) @ o.matrix_world
    mn, mx = caja(piezas)
    centro = (mn + mx) / 2
    for o in piezas:
        o.matrix_world = Matrix.Translation(-centro) @ o.matrix_world
    bpy.context.view_layer.update()
    for o in piezas:   # transformaciones aplicadas a la malla: escena limpia para captura_virtual.py
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    mn, mx = caja(piezas)
    dcap = os.path.join(dir_obj, "captura")
    os.makedirs(dcap, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(dcap, "escena_normalizada.blend"), compress=True)
    vistas = vistas_control(os.path.join(dcap, "control_orientacion.png"), piezas)
    dims = mx - mn
    return {"id": oid, "piezas": len(piezas), "unidad_declarada": declarada, "unidad_usada": unidad,
            "dim_x_m": round(dims.x, 4), "dim_y_m": round(dims.y, 4), "dim_z_m": round(dims.z, 4),
            "escena": f"objetos/{oid}/captura/escena_normalizada.blend",
            "control": " ".join(os.path.relpath(v, AQUI) for v in vistas)}


def main():
    sel = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    filas = []
    for d in sorted(glob.glob(os.path.join(AQUI, "objetos", "A*"))):
        if sel and not any(os.path.basename(d).startswith(s) for s in sel):
            continue
        fila = normalizar(d)
        filas.append(fila)
        print("[NORM]", fila, flush=True)
    ruta = os.path.join(AQUI, "normalizacion.csv")
    previas = {}
    if os.path.isfile(ruta):
        previas = {f["id"]: f for f in csv.DictReader(open(ruta, encoding="utf-8"))}
    previas.update({f["id"]: f for f in filas})
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(previas[k] for k in sorted(previas))


main()
