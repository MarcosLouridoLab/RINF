# -*- coding: utf-8 -*-
"""
Captura fotogramétrica virtual con verdad de referencia (Línea 1 · de-lighting)
-------------------------------------------------------------------------------
Uso en Blender (probado en 5.2 LTS):
  1. Abrir un .blend vacío (o con el objeto ya importado y SELECCIONADO).
  2. Pestaña "Scripting" > abrir este archivo > ajustar la CONFIGURACIÓN > ejecutar.

Qué hace:
  - Centra la cámara en el objeto y calcula una órbita (anillos × posiciones).
  - Crea tres iluminaciones de captura: difusa, direccional y sol.
  - Para cada iluminación y cada vista guarda:
      <SALIDA>/<luz>/fotos/vista_###.jpg   -> fotos para RealityCapture
      <SALIDA>/<luz>/pases/vista_###.exr   -> EXR multicapa con DiffCol (albedo
                                              exacto), DiffDir y DiffInd (sombreado)
  - Guarda las poses de cámara en <SALIDA>/poses_camara.csv.

La luz es fija en la escena (no se mueve con la cámara), como en una sesión
de estudio o una campaña con sol: es lo que asume la fotogrametría.
"""

import bpy
import csv
import math
import os
from mathutils import Vector

# ============================== CONFIGURACIÓN ===============================
MODELO = ""          # Ruta a .glb/.gltf/.obj/.fbx/.ply. Vacío = usar los objetos seleccionados.
SALIDA = "//captura_virtual"   # "//" = carpeta del .blend. Usa una ruta absoluta si el .blend no está guardado.

ELEVACIONES_GRADOS = [10, 35, 60]  # un anillo de cámaras por elevación
VISTAS_POR_ANILLO = 24             # 3 × 24 = 72 fotos por iluminación
FOCAL_MM = 50
SENSOR_MM = 36
MARGEN = 1.25                      # >1 deja aire alrededor del objeto en el encuadre

RESOLUCION = (3000, 2000)          # píxeles (1500 × 1000 basta para pruebas)
MUESTRAS = 256                     # muestras de Cycles por píxel
USAR_GPU = True                    # si no hay GPU compatible, usa CPU

ILUMINACIONES = ["difusa", "direccional", "sol"]  # iluminaciones a renderizar
RENDERIZAR = True                  # False = solo monta la escena para revisarla
# Dirección (grados) de la luz direccional y del sol: acimut y elevación
LUZ_ACIMUT, LUZ_ELEVACION = 45.0, 45.0
SOL_ACIMUT, SOL_ELEVACION = 120.0, 35.0
# ============================================================================


def ruta_salida():
    ruta = bpy.path.abspath(SALIDA)
    if ruta.startswith("//"):
        raise RuntimeError("Guarda el .blend o pon una ruta absoluta en SALIDA.")
    os.makedirs(ruta, exist_ok=True)
    return ruta


def objetos_del_modelo():
    if MODELO:
        antes = set(bpy.data.objects)
        ext = os.path.splitext(MODELO)[1].lower()
        if ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=MODELO)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=MODELO)
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=MODELO)
        elif ext == ".ply":
            bpy.ops.wm.ply_import(filepath=MODELO)
        else:
            raise RuntimeError(f"Formato no soportado: {ext}")
        nuevos = [o for o in bpy.data.objects if o not in antes]
    else:
        nuevos = list(bpy.context.selected_objects)
    mallas = [o for o in nuevos if o.type == "MESH"]
    if not mallas:
        raise RuntimeError("No hay mallas: indica MODELO o selecciona el objeto antes de ejecutar.")
    return mallas


def esfera_envolvente(mallas):
    # Vértices reales (más ajustado que la caja envolvente); se submuestrean
    # en mallas muy densas para no tardar.
    puntos = []
    for o in mallas:
        vs = o.data.vertices
        paso = max(1, len(vs) // 200000)
        puntos += [o.matrix_world @ vs[i].co for i in range(0, len(vs), paso)]
    minimo = Vector((min(p.x for p in puntos), min(p.y for p in puntos), min(p.z for p in puntos)))
    maximo = Vector((max(p.x for p in puntos), max(p.y for p in puntos), max(p.z for p in puntos)))
    centro = (minimo + maximo) / 2
    radio = max((p - centro).length for p in puntos)
    return centro, radio


def limpiar_previos():
    for o in list(bpy.data.objects):
        if o.name.startswith("CV_"):
            bpy.data.objects.remove(o, do_unlink=True)


def configurar_render():
    escena = bpy.context.scene
    escena.render.engine = "CYCLES"
    escena.cycles.samples = MUESTRAS
    escena.cycles.use_denoising = True
    escena.render.resolution_x, escena.render.resolution_y = RESOLUCION
    escena.render.resolution_percentage = 100
    escena.render.film_transparent = False
    escena.view_settings.view_transform = "Standard"   # sin curva fílmica: tono predecible
    escena.view_settings.look = "None"
    if USAR_GPU:
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for tipo in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
                try:
                    prefs.compute_device_type = tipo
                    prefs.get_devices()
                    if any(d.type != "CPU" for d in prefs.devices):
                        for d in prefs.devices:
                            d.use = True
                        escena.cycles.device = "GPU"
                        break
                except TypeError:
                    continue
        except Exception:
            escena.cycles.device = "CPU"
    capa = bpy.context.view_layer
    capa.use_pass_diffuse_color = True      # albedo exacto (verdad de referencia)
    capa.use_pass_diffuse_direct = True     # sombreado directo
    capa.use_pass_diffuse_indirect = True   # sombreado indirecto
    capa.use_pass_normal = True


def crear_camara():
    datos = bpy.data.cameras.new("CV_Camara")
    datos.lens = FOCAL_MM
    datos.sensor_width = SENSOR_MM
    datos.sensor_fit = "HORIZONTAL"
    cam = bpy.data.objects.new("CV_Camara", datos)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def distancia_camara(radio):
    ancho, alto = RESOLUCION
    sensor_corto = SENSOR_MM * min(ancho, alto) / max(ancho, alto)
    fov_corto = 2 * math.atan(sensor_corto / (2 * FOCAL_MM))
    return MARGEN * radio / math.sin(fov_corto / 2)


def poses_orbita(centro, distancia):
    poses = []
    for e in ELEVACIONES_GRADOS:
        for i in range(VISTAS_POR_ANILLO):
            a = 2 * math.pi * i / VISTAS_POR_ANILLO
            el = math.radians(e)
            pos = centro + distancia * Vector((math.cos(el) * math.cos(a),
                                               math.cos(el) * math.sin(a),
                                               math.sin(el)))
            rot = (centro - pos).to_track_quat("-Z", "Y").to_euler()
            poses.append((pos, rot))
    return poses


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
    return luz


def preparar_iluminacion(nombre, centro, radio):
    for o in list(bpy.data.objects):
        if o.name.startswith("CV_Luz"):
            bpy.data.objects.remove(o, do_unlink=True)
    if nombre == "difusa":
        # Cúpula uniforme: el caso "fácil", casi sin sombras propias.
        fondo((1.0, 1.0, 1.0), 1.0)
    elif nombre == "direccional":
        # Foco de área a 45°, con un relleno ambiental muy bajo.
        fondo((1.0, 1.0, 1.0), 0.05)
        pos = centro + direccion(LUZ_ACIMUT, LUZ_ELEVACION) * radio * 4
        nueva_luz("CV_Luz_Foco", "AREA", pos, centro, 400.0 * radio ** 2,
                  size=radio * 0.5)
    elif nombre == "sol":
        # Sol duro + cielo azulado: campaña exterior.
        fondo((0.55, 0.70, 1.0), 0.3)
        pos = centro + direccion(SOL_ACIMUT, SOL_ELEVACION) * radio * 10
        nueva_luz("CV_Luz_Sol", "SUN", pos, centro, 4.0, angle=math.radians(0.53))
    else:
        raise RuntimeError(f"Iluminación desconocida: {nombre}")


def guardar(ruta, formato, **ajustes):
    escena = bpy.context.scene
    ims = escena.render.image_settings
    if formato == "OPEN_EXR_MULTILAYER" and hasattr(ims, "media_type"):
        ims.media_type = "MULTI_LAYER_IMAGE"   # Blender 5.x
    elif hasattr(ims, "media_type"):
        ims.media_type = "IMAGE"
    ims.file_format = formato
    for k, v in ajustes.items():
        setattr(ims, k, v)
    bpy.data.images["Render Result"].save_render(filepath=ruta, scene=escena)


def main():
    salida = ruta_salida()
    limpiar_previos()
    mallas = objetos_del_modelo()
    centro, radio = esfera_envolvente(mallas)
    configurar_render()
    cam = crear_camara()
    dist = distancia_camara(radio)
    poses = poses_orbita(centro, dist)

    with open(os.path.join(salida, "poses_camara.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["imagen", "x", "y", "z", "rot_x_grados", "rot_y_grados", "rot_z_grados",
                    "focal_mm", "sensor_mm", "ancho_px", "alto_px"])
        for i, (pos, rot) in enumerate(poses):
            w.writerow([f"vista_{i:03d}.jpg", f"{pos.x:.6f}", f"{pos.y:.6f}", f"{pos.z:.6f}",
                        *(f"{math.degrees(r):.4f}" for r in rot),
                        FOCAL_MM, SENSOR_MM, *RESOLUCION])

    print(f"[CV] Objeto: centro={tuple(round(c, 4) for c in centro)} radio={radio:.4f} "
          f"distancia_camara={dist:.4f} vistas={len(poses)}")

    if not RENDERIZAR:
        preparar_iluminacion(ILUMINACIONES[0], centro, radio)
        cam.location, cam.rotation_euler = poses[0]
        print("[CV] Escena montada sin renderizar.")
        return

    for luz in ILUMINACIONES:
        preparar_iluminacion(luz, centro, radio)
        dir_fotos = os.path.join(salida, luz, "fotos")
        dir_pases = os.path.join(salida, luz, "pases")
        os.makedirs(dir_fotos, exist_ok=True)
        os.makedirs(dir_pases, exist_ok=True)
        for i, (pos, rot) in enumerate(poses):
            cam.location, cam.rotation_euler = pos, rot
            bpy.context.view_layer.update()
            bpy.ops.render.render(write_still=False)
            guardar(os.path.join(dir_fotos, f"vista_{i:03d}.jpg"), "JPEG", quality=95)
            guardar(os.path.join(dir_pases, f"vista_{i:03d}.exr"), "OPEN_EXR_MULTILAYER",
                    color_depth="32", exr_codec="ZIP")
            print(f"[CV] {luz}: {i + 1}/{len(poses)}")
    print(f"[CV] Terminado. Resultados en {salida}")


main()
