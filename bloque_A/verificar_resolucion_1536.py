# -*- coding: utf-8 -*-
"""
¿Explica la resolución de proceso de Marigold (1536 px) la pérdida de detalle de la condición generativa?
Recorta el objeto de la fotografía con el margen del 10 % que usa gen_objeto.py, lo remuestrea a 1536 px de lado
mayor (bilineal, área o Lanczos), lo devuelve a su tamaño y mide la correlación
de la banda fina (DoG, sigma 1 y 2 px) con la fotografía original, dentro del objeto. Como referencia, repite la medida
con el albedo generativo de la misma vista.
Checks whether the processing resolution explains the loss of fine detail in the generative condition.

Uso (desde bloque_A/): python verificar_resolucion_1536.py [vista]      (por defecto vista_048.jpg, luz difusa)
Salida: verificacion_resolucion_1536.csv
"""
import os
import sys

import cv2
import numpy as np
import pandas as pd

VISTA = sys.argv[1] if len(sys.argv) > 1 else "vista_048.jpg"
OBJ = os.environ.get("OBJETOS_DIR", "objetos")


def banda(x):
    return cv2.GaussianBlur(x, (0, 0), 1) - cv2.GaussianBlur(x, (0, 0), 2)


def corr(a, b, m):
    a, b = a[m] - a[m].mean(), b[m] - b[m].mean()
    return float((a * b).sum() / np.sqrt((a ** 2).sum() * (b ** 2).sum()))


filas = []
for oid in sorted(os.listdir(OBJ)):
    f = os.path.join(OBJ, oid, "captura", "difusa", "fotos", VISTA)
    g = os.path.join(OBJ, oid, "tratamientos", "GEN", "difusa", VISTA)
    if not os.path.isfile(f):
        continue
    foto = cv2.imread(f)
    obj = (np.abs(foto.astype(int) - foto[2, 2].astype(int)).max(2) > 8).astype(np.uint8)      # fondo uniforme
    obj = cv2.morphologyEx(obj, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    ys, xs = np.where(obj)
    my, mx = int(0.10 * (ys.max() - ys.min())), int(0.10 * (xs.max() - xs.min()))
    caja = (slice(max(0, ys.min() - my), min(foto.shape[0], ys.max() + my + 1)),
            slice(max(0, xs.min() - mx), min(foto.shape[1], xs.max() + mx + 1)))
    m = cv2.erode(obj, np.ones((17, 17), np.uint8))[caja] > 0
    y = cv2.cvtColor(foto, cv2.COLOR_BGR2GRAY)[caja].astype(np.float32)
    k = 1536 / max(y.shape)
    fila = {"objeto": oid, "vista": VISTA, "lado_mayor_recorte": max(y.shape)}
    for nom, ida, vta in (("bilineal", cv2.INTER_LINEAR, cv2.INTER_LINEAR), ("area", cv2.INTER_AREA, cv2.INTER_CUBIC),
                          ("lanczos", cv2.INTER_LANCZOS4, cv2.INTER_LANCZOS4)):
        v = cv2.resize(cv2.resize(y, None, fx=k, fy=k, interpolation=ida), y.shape[::-1], interpolation=vta)
        fila[f"corr_foto_a_1536_{nom}"] = round(corr(banda(y), banda(v), m), 3)
    if os.path.isfile(g):
        gen = cv2.imread(g)
        if gen.shape == foto.shape:
            fila["corr_albedo_GEN"] = round(corr(banda(y), banda(cv2.cvtColor(gen, cv2.COLOR_BGR2GRAY)[caja].astype(np.float32)), m), 3)
    filas.append(fila)
t = pd.DataFrame(filas)
t.to_csv("verificacion_resolucion_1536.csv", index=False)
print(t.to_string(index=False))
