# -*- coding: utf-8 -*-
"""Sombreado residual como cantidad: pendiente de log(Y_var / Y_GT) sobre log(sombreado exacto).
1 = permanece todo el sombreado; 0 = no queda; < 0 = sobrecorrección. Complementa a SR_log_cociente, que es la
correlación de las mismas variables. Agrega las piezas de cada objeto como medir_objeto.py.
En objetos con sombreado casi uniforme (sd_logS pequeña, p. ej. A07) la pendiente no es interpretable.
Uso (desde bloque_A):  python sr_pendiente.py            Requisitos: numpy, pandas, pillow, OpenEXR >= 3.3
Salida: sr_pendiente.csv"""
import os
import numpy as np
import OpenEXR
import pandas as pd
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
OBJ = "objetos"
W = np.array([.2126, .7152, .0722], np.float32)
LUT = np.array([(i / 255) / 12.92 if i / 255 <= 0.04045 else ((i / 255 + 0.055) / 1.055) ** 2.4 for i in range(256)], np.float32)


def lum(ruta):
    return LUT[np.asarray(Image.open(ruta).convert("RGB"))] @ W


def exr(ruta):
    ch = OpenEXR.File(ruta).channels()
    k = "RGB" if "RGB" in ch else "RGBA" if "RGBA" in ch else None
    x = ch[k].pixels if k else np.stack([ch[c].pixels for c in "RGB"], -1)
    return np.asarray(x, np.float32)[..., :3] @ W


filas = []
for oid in sorted(os.listdir(OBJ)):
    base = os.path.join(OBJ, oid)
    piezas = sorted(os.listdir(os.path.join(base, "bake", "gt")))
    for ilum in ("difusa", "direccional", "sol"):
        for cond in ("RAW", "GENREC1536", "SS", "ATD"):
            a, b = [], []
            for p in piezas:
                d = os.path.join(base, "bake", ilum, p)
                suf = "" if len(piezas) == 1 else "_" + p
                r = [os.path.join(d, f"textura_{cond}.png"),
                     os.path.join(base, "tratamientos", cond, f"textura_{cond}_{ilum}{suf}.png")]
                r = [x for x in r if os.path.isfile(x)]
                if not r or not os.path.isfile(os.path.join(d, "sombreado_GT.exr")):
                    a = None
                    break
                m = np.asarray(Image.open(os.path.join(d, "mascara_bake.png"))) > 0
                s, y = exr(os.path.join(d, "sombreado_GT.exr"))[m], lum(r[0])[m]
                y0 = lum(os.path.join(base, "bake", "gt", p, "textura_original.png"))[m]
                k = (s > 1e-4) & (y0 > 1e-4) & (y > 1e-4)
                a.append(np.log(y[k] / y0[k]).astype(float))
                b.append(np.log(s[k]).astype(float))
            if not a:
                continue
            a, b = np.concatenate(a), np.concatenate(b)
            a0, b0 = a - a.mean(), b - b.mean()
            filas.append(dict(objeto=oid, condicion=cond, iluminacion=ilum, SR_correlacion=round((a0 @ b0) / np.sqrt((a0 @ a0) * (b0 @ b0)), 3),
                              SR_pendiente=round((a0 @ b0) / (b0 @ b0), 3), sd_logS=round(b.std(), 3)))
            print(filas[-1], flush=True)
t = pd.DataFrame(filas)
t.to_csv("sr_pendiente.csv", index=False)
print(t.groupby(["condicion", "iluminacion"])[["SR_correlacion", "SR_pendiente"]].median())
