# -*- coding: utf-8 -*-
"""
Cuadrícula visual en el UV original: filas = iluminación; columnas = GT | condiciones.
Uso: python comparativa_condiciones.py RAW GEN GENREC  -> bake/comparativa_RAW_GEN_GENREC.jpg
Los téxeles fuera de la máscara de evaluación salen oscurecidos. Rótulos con ΔE00 medio y SR
leídos de metricas_<conds>.csv.
"""
import csv
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
ILUMINACIONES = ["difusa", "direccional", "sol"]
LADO, CAB = 768, 36

conds = sys.argv[1:] or ["RAW", "GEN", "GENREC"]
met = {}
ruta_met = os.path.join(AQUI, f"metricas_{'_'.join(conds)}.csv")
if os.path.isfile(ruta_met):
    for f in csv.DictReader(open(ruta_met, encoding="utf-8")):
        met[(f["condicion"], f["iluminacion"])] = f

gt = Image.open(os.path.join(AQUI, "textura_original.png")).convert("RGB")
cols = ["GT"] + conds
lienzo = Image.new("RGB", (LADO * len(cols), (LADO + CAB) * len(ILUMINACIONES)), (25, 25, 25))
dib = ImageDraw.Draw(lienzo)
for fi, ilum in enumerate(ILUMINACIONES):
    d = os.path.join(CAPTURA, ilum, "bake_uv_original")
    mask = np.asarray(Image.open(os.path.join(d, "mascara_bake.png"))) > 0
    for ci, cond in enumerate(cols):
        ruta = os.path.join(d, f"textura_{cond}.png")
        if not os.path.isfile(ruta):   # condiciones hechas a mano (SS, ATD, MAN)
            ruta = os.path.join(CAPTURA, "tratamientos_manuales", f"textura_{cond}_{ilum}.png")
        x, y = ci * LADO, fi * (LADO + CAB)
        txt = f"{ilum} · {cond}"
        if cond != "GT" and not os.path.isfile(ruta):
            if cond == "ATD" and ilum == "difusa":       # registrado como ATD = RAW (sin exportación)
                ruta, txt = os.path.join(d, "textura_RAW.png"), txt + " (= RAW, sin cambio)"
            else:
                dib.text((x + 10, y + CAB + LADO // 2), "pendiente / sin textura válida", fill=(200, 200, 200))
                dib.text((x + 10, y + 10), txt, fill=(255, 255, 255))
                continue
        arr = np.asarray(gt if cond == "GT" else Image.open(ruta).convert("RGB")).copy()
        arr[~mask] = (arr[~mask] * 0.3).astype(np.uint8)
        lienzo.paste(Image.fromarray(arr).resize((LADO, LADO), Image.LANCZOS), (x, y + CAB))
        if (cond, ilum) in met:
            m = met[(cond, ilum)]
            txt += f"  ΔE00 {m['dE00_media']}  ΔL* {m['dL_media']}  SR {m['SR_log_cociente']}"
        dib.text((x + 10, y + 10), txt, fill=(255, 255, 255))
salida = os.path.join(AQUI, f"comparativa_{'_'.join(conds)}.jpg")
lienzo.save(salida, quality=90)
print(salida)
