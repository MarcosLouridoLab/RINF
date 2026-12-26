# -*- coding: utf-8 -*-
"""
Comprobación complementaria: ¿el albedo de Marigold reinsertado en el lienzo está desplazado respecto a la foto?
Para 3 vistas por objeto (difusa): correlación de fase entre el paso alto de la luma del albedo GEN y el de la capa
Diffuse Color del EXR, en el recorte del objeto, y correlación del detalle antes/después de compensar ese
desplazamiento. Un desplazamiento sistemático de varios píxeles indicaría un fallo de reinserción (artefacto);
uno ≈0 con correlación baja indica pérdida real del modelo.
Uso (venv de gen): python verificar_gen_desplazamiento.py  -> bloque_A/verificacion_gen_desplazamiento.csv
"""
import csv
import glob
import os

import cv2
import numpy as np
from PIL import Image

from verificar_gen import a_srgb, banda, corr, diffuse_color, gris

AQUI = os.path.dirname(os.path.abspath(__file__))
filas = []
for base in sorted(glob.glob(os.path.join(AQUI, "objetos", "A*"))):
    oid = os.path.basename(base)
    for v in (24, 48, 72):
        dc = diffuse_color(os.path.join(base, "captura", "difusa", "pases", f"vista_{v:03d}.exr"))
        obj = dc.max(axis=2) > 0
        ys, xs = np.nonzero(obj)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        ref = gris((a_srgb(dc) * 255).astype(np.uint8))[y0:y1, x0:x1]
        alb = gris(np.asarray(Image.open(os.path.join(base, "tratamientos", "GEN", "difusa", f"vista_{v:03d}.jpg")).convert("RGB")))[y0:y1, x0:x1]
        foto = gris(np.asarray(Image.open(os.path.join(base, "captura", "difusa", "fotos", f"vista_{v:03d}.jpg")).convert("RGB")))[y0:y1, x0:x1]
        h, w = ref.shape
        win = cv2.createHanningWindow((w, h), cv2.CV_32F)
        (dx, dy), pico = cv2.phaseCorrelate(banda(ref), banda(alb), win)
        (fx, fy), _ = cv2.phaseCorrelate(banda(ref), banda(foto), win)
        m = cv2.erode(obj[y0:y1, x0:x1].astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        M = np.float32([[1, 0, -dx], [0, 1, -dy]])
        alb_c = cv2.warpAffine(alb, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        filas.append({"objeto": oid, "vista": v, "desplaz_GEN_px": round(float(np.hypot(dx, dy)), 2), "pico_GEN": round(float(pico), 3),
                      "desplaz_foto_px": round(float(np.hypot(fx, fy)), 2),
                      "corr_detalle_GEN": round(corr(banda(ref)[m], banda(alb)[m]), 3),
                      "corr_detalle_GEN_compensado": round(corr(banda(ref)[m], banda(alb_c)[m]), 3),
                      "corr_detalle_foto": round(corr(banda(ref)[m], banda(foto)[m]), 3)})
        print(filas[-1], flush=True)
with open(os.path.join(AQUI, "verificacion_gen_desplazamiento.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
