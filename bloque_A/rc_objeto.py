# -*- coding: utf-8 -*-
"""
Reconstrucción RealityScan (condición RAW) de un objeto del Bloque A, con el mismo procedimiento del piloto
(../captura_virtual/rc_proyecto, como en el piloto):
  - XMP de pose a priori desde captura/poses_camara.csv (convención y conversión de preparar_rc.py del piloto),
    imágenes añadidas con -addImageWithCalibration (sin escribir nada en las carpetas de fotos);
  - coordenadas locales (Local:1), sin corrección de color, alineación única, malla Normal, unwrap 1×8192
    (lo hace el primer calculateTexture), y un texturizado por iluminación activando solo sus fotos;
  - exportación OBJ+PNG por iluminación con su capa de textura (capas 0, 1, 2).
Uso: python rc_objeto.py <id>   ->   objetos/<id>/rc/ (proyecto, xmp, scripts, logs, reconstruccion_<ilum>/)
"""
import csv
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PILOTO_RC = os.path.join(os.path.dirname(AQUI), "captura_virtual", "rc_proyecto")
RS = os.environ.get("REALITYSCAN_EXE", r"C:\Program Files\Epic Games\RealityScan_2.2\RealityScan.exe")
ILUMINACIONES = ["difusa", "direccional", "sol"]
UTF8 = dict(encoding="utf-8", newline="\n")   # .rscmd sin BOM (con BOM, RS no los interpreta)

spec = importlib.util.spec_from_file_location("preparar_rc", os.path.join(PILOTO_RC, "preparar_rc.py"))
prc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prc)


def escribir(ruta, texto):
    with open(ruta, "w", **UTF8) as f:
        f.write(texto)


def main(oid):
    import numpy as np
    base = os.path.join(AQUI, "objetos", oid)
    cap, rc = os.path.join(base, "captura"), os.path.join(base, "rc")
    os.makedirs(os.path.join(rc, "logs"), exist_ok=True)
    filas = list(csv.DictReader(open(os.path.join(cap, "poses_camara.csv"), newline="")))
    flip = np.diag([1.0, -1.0, -1.0])
    lineas = []
    for ilum in ILUMINACIONES:
        dx = os.path.join(rc, "xmp", ilum)
        os.makedirs(dx, exist_ok=True)
        lista = []
        for f in filas:
            R = (prc.rot_xyz(float(f["rot_x_grados"]), float(f["rot_y_grados"]), float(f["rot_z_grados"])) @ flip).T
            C = [float(f["x"]), float(f["y"]), float(f["z"])]
            foc = float(f["focal_mm"]) * 36.0 / float(f["sensor_mm"])
            img = os.path.join(cap, ilum, "fotos", f["imagen"])
            assert os.path.isfile(img), img
            xmp = os.path.join(dx, f["imagen"].replace(".jpg", ".xmp"))
            escribir(xmp, prc.xmp(R, C, foc))
            lineas.append(f'-addImageWithCalibration "{img}" "{xmp}"')
            lista.append(img)
        escribir(os.path.join(rc, f"seleccion_{ilum}.imagelist"), "\n".join(lista) + "\n")
    escribir(os.path.join(rc, "anadir_imagenes.rscmd"), "\n".join(lineas) + "\n")
    for n in ["ajustes_comunes.rscmd", "plantilla_informe.txt", "plantilla_textura.txt",
              "exportar_capa0.xml", "exportar_capa1.xml", "exportar_capa2.xml"]:
        shutil.copy2(os.path.join(PILOTO_RC, n), os.path.join(rc, n))
    escribir(os.path.join(rc, "texturizar.rscmd"),
             "// $(arg1) = iluminacion; $(arg2) = capa de textura del modelo\n"
             "-selectAllImages\n-enableTexturingAndColoring false\n"
             '-importImageSelection "$(cmdStartDir)\\seleccion_$(arg1).imagelist"\n'
             "-enableTexturingAndColoring true\n-deselectAllImages\n"
             '-selectModel "malla_normal"\n-calculateTexture\n'
             '-exportSelectedModel "$(cmdStartDir)\\reconstruccion_$(arg1)\\modelo_$(arg1).obj" '
             '"$(cmdStartDir)\\exportar_capa$(arg2).xml"\n'
             '-exportReport "$(cmdStartDir)\\logs\\informe_textura_$(arg1).txt" "$(cmdStartDir)\\plantilla_textura.txt"\n')
    escribir(os.path.join(rc, "rc_raw.rscmd"),
             "// Alineacion, malla Normal, unwrap 1x8192 y texturas RAW por iluminacion (procedimiento del piloto)\n"
             "-newScene\n"
             '-execRSCMD "$(cmdStartDir)\\ajustes_comunes.rscmd"\n'
             '-execRSCMD "$(cmdStartDir)\\anadir_imagenes.rscmd"\n'
             "-align\n-selectMaximalComponent\n"
             '-exportReport "$(cmdStartDir)\\logs\\informe_alineacion.txt" "$(cmdStartDir)\\plantilla_informe.txt"\n'
             f'-save "$(cmdStartDir)\\{oid}_rc.rsproj"\n'
             "-setReconstructionRegionAuto\n-calculateNormalModel\n"
             '-renameSelectedModel "malla_normal"\n'
             '-execRSCMD "$(cmdStartDir)\\texturizar.rscmd" difusa 0\n'
             '-execRSCMD "$(cmdStartDir)\\texturizar.rscmd" direccional 1\n'
             '-execRSCMD "$(cmdStartDir)\\texturizar.rscmd" sol 2\n'
             "-selectAllImages\n-enableTexturingAndColoring true\n-deselectAllImages\n"
             '-exportReport "$(cmdStartDir)\\logs\\informe_final.txt" "$(cmdStartDir)\\plantilla_textura.txt"\n'
             f'-save "$(cmdStartDir)\\{oid}_rc.rsproj"\n')
    for ilum in ILUMINACIONES:
        os.makedirs(os.path.join(rc, f"reconstruccion_{ilum}"), exist_ok=True)
    with open(os.path.join(rc, "logs", "consola_rc.txt"), "w", encoding="utf-8") as log:
        r = subprocess.run([RS, "-headless", "-silent", os.path.join(rc, "logs", "crash"), "-stdConsole",
                            "-set", "appQuitOnError=true", "-execRSCMD", os.path.join(rc, "rc_raw.rscmd"), "-quit"],
                           stdout=log, stderr=subprocess.STDOUT)
    res = {"id": oid, "codigo_salida": r.returncode}
    txt = open(os.path.join(rc, "logs", "informe_final.txt"), encoding="utf-8").read() \
        if os.path.isfile(os.path.join(rc, "logs", "informe_final.txt")) else ""
    for clave, patron in [("camaras", r"camaras=(\d+)"), ("error_medio_px", r"media_px=([\d.]+)"),
                          ("error_mediana_px", r"mediana_px=([\d.]+)"), ("triangulos", r"MODELO\|malla_normal\|triangulos=(\d+)"),
                          ("textura", r"res=(\d+x\d+)")]:
        m = re.search(patron, txt)
        res[clave] = m.group(1) if m else None
    res["imagenes_total"] = 3 * len(filas)
    res["exportados"] = {i: sorted(os.listdir(os.path.join(rc, f"reconstruccion_{i}"))) for i in ILUMINACIONES}
    json.dump(res, open(os.path.join(rc, "resumen_rc.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
