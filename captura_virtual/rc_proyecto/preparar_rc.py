"""Prepara la reconstrucción en RealityScan de la captura virtual.

- Convierte poses_camara.csv (Blender, euler XYZ, cámara mirando a -Z con +Y arriba)
  en XMP de RealityScan (rotación mundo->cámara, ejes x derecha, y abajo, z adelante),
  uno por imagen e iluminación, en rc_proyecto/xmp/<iluminacion>/.
  Las carpetas de fotos no se tocan: las imágenes se añaden con -addImageWithCalibration.
- Escribe 01_alinear.rscmd con los ajustes comunes y la importación de las 216 imágenes.
"""
import csv
import math
import os

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
ILUMINACIONES = ["difusa", "direccional", "sol"]


def rot_xyz(rx, ry, rz):
    rx, ry, rz = map(math.radians, (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx  # Blender 'XYZ': cámara -> mundo


def xmp(R, C, focal35):
    rot = " ".join(f"{v:.12f}" for v in R.flatten())
    pos = " ".join(f"{v:.9f}" for v in C)
    return f"""<x:xmpmeta xmlns:x="adobe:ns:meta/">
  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
    <rdf:Description xmlns:xcr="http://www.capturingreality.com/ns/xcr/1.1#"
       xcr:Version="3" xcr:PosePrior="initial" xcr:Coordinates="absolute"
       xcr:DistortionModel="brown3" xcr:FocalLength35mm="{focal35:.6f}" xcr:Skew="0"
       xcr:AspectRatio="1" xcr:PrincipalPointU="0" xcr:PrincipalPointV="0"
       xcr:CalibrationPrior="exact" xcr:CalibrationGroup="1" xcr:DistortionGroup="1"
       xcr:InTexturing="1" xcr:InMeshing="1">
      <xcr:Rotation>{rot}</xcr:Rotation>
      <xcr:Position>{pos}</xcr:Position>
      <xcr:DistortionCoeficients>0 0 0 0 0 0</xcr:DistortionCoeficients>
    </rdf:Description>
  </rdf:RDF>
</x:xmpmeta>
"""


def main():
    flip = np.diag([1.0, -1.0, -1.0])  # ejes cámara Blender -> ejes cámara RS
    with open(os.path.join(CAPTURA, "poses_camara.csv"), newline="") as f:
        filas = list(csv.DictReader(f))

    lineas_add = []
    for ilum in ILUMINACIONES:
        dxmp = os.path.join(AQUI, "xmp", ilum)
        os.makedirs(dxmp, exist_ok=True)
        for fila in filas:
            R_cw = rot_xyz(float(fila["rot_x_grados"]), float(fila["rot_y_grados"]), float(fila["rot_z_grados"]))
            R_rs = (R_cw @ flip).T  # mundo -> cámara
            C = [float(fila["x"]), float(fila["y"]), float(fila["z"])]
            # Focal equivalente 35 mm: RS la normaliza al lado mayor (36 mm).
            focal35 = float(fila["focal_mm"]) * 36.0 / float(fila["sensor_mm"])
            base = os.path.splitext(fila["imagen"])[0]
            ruta_xmp = os.path.join(dxmp, base + ".xmp")
            with open(ruta_xmp, "w", encoding="utf-8") as g:
                g.write(xmp(R_rs, C, focal35))
            ruta_img = os.path.join(CAPTURA, ilum, "fotos", fila["imagen"])
            assert os.path.isfile(ruta_img), ruta_img
            lineas_add.append(f'-addImageWithCalibration "{ruta_img}" "{ruta_xmp}"')

    ajustes = [
        '-set "appQuitOnError=true"',
        "-setProjectCoordinateSystem Local:1",
        "-setOutputCoordinateSystem Local:1",
        '-set "sfmEnableCameraPrior=true"',
        '-set "sfmCameraPriorAccuracyX=0.001"',
        '-set "sfmCameraPriorAccuracyY=0.001"',
        '-set "sfmCameraPriorAccuracyZ=0.001"',
        '-set "sfmCameraPriorAccuracyYaw=0.1"',
        '-set "sfmCameraPriorAccuracyPitch=0.1"',
        '-set "sfmCameraPriorAccuracyRoll=0.1"',
        '-set "sfmMergeGeoreferencedComponents=true"',
        '-set "MvsDoCorrectColors=false"',
        '-set "MvsIgnoreCorrectColors=true"',
        '-set "unwrapStyle=MaxTexturesCount"',
        '-set "unwrapMaximalTexCount=1"',
        '-set "unwrapMinTexResolution=8192"',
        '-set "unwrapMaxTexResolution=8192"',
        '-set "txtImageDownscaleTexture=1"',
        '-set "txtFillInUntextoredParts=true"',
    ]
    with open(os.path.join(AQUI, "ajustes_comunes.rscmd"), "w", encoding="utf-8") as g:
        g.write("\n".join(ajustes) + "\n")
    with open(os.path.join(AQUI, "anadir_imagenes.rscmd"), "w", encoding="utf-8") as g:
        g.write("\n".join(lineas_add) + "\n")
    print(f"{len(lineas_add)} imágenes con XMP")


if __name__ == "__main__":
    main()
