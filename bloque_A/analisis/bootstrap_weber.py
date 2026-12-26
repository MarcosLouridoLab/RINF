# -*- coding: utf-8 -*-
"""
Bootstrap por objeto de los contrastes principales con tres medidas de contraste: L* (análisis principal), Weber y
logaritmo sobre luminancia lineal. Mismo esquema y semilla que bootstrap_objetos.py: IP recortado a [-1, 2], media de
medias de celda (condición × iluminación × tipo), 4000 réplicas, percentiles 2,5 y 97,5.
Object bootstrap of the main contrasts with L*, Weber and log contrast (Weber column of Table 3 in the paper).

Uso: python bootstrap_weber.py [B]
Entrada: ../../resultados/ip_weber_por_rasgo.csv (la escribe ip_weber.py)
Salida:  ../../resultados/bootstrap_contrastes_L_weber_log.csv
"""
import os
import sys

import numpy as np
import pandas as pd

RES = os.environ.get("RESULTS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "resultados"))
B = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
TIPOS, TODAS, DS = ["relieve", "trazo", "mancha"], ["difusa", "direccional", "sol"], ["direccional", "sol"]
C = {
    "ATD - RAW | dir+sol": ("ATD", DS, "RAW", DS),
    "ATD - RAW | direccional": ("ATD", DS[:1], "RAW", DS[:1]),
    "ATD - RAW | sol": ("ATD", DS[1:], "RAW", DS[1:]),
    "ATD - SS | dir+sol": ("ATD", DS, "SS", DS),
    "ATD - GEN | dir+sol": ("ATD", DS, "GENREC1536", DS),
    "GEN - RAW | todas": ("GENREC1536", TODAS, "RAW", TODAS),
    "SS - RAW | todas": ("SS", TODAS, "RAW", TODAS),
    "SOMB - RAW | todas": ("SOMB", TODAS, "RAW", TODAS),
    "H2 RAW dir - dif": ("RAW", DS[:1], "RAW", TODAS[:1]),
    "H2 RAW sol - dif": ("RAW", DS[1:], "RAW", TODAS[:1]),
    "ATD - SOMB | direccional": ("ATD", DS[:1], "SOMB", DS[:1]),
    "SOMB dir - SOMB dif": ("SOMB", DS[:1], "SOMB", TODAS[:1]),
}
r = pd.read_csv(os.path.join(RES, "ip_weber_por_rasgo.csv"))
r = r[r.IP_L.notna()]
objetos = sorted(r.objeto.unique())
muestras = np.random.default_rng(2026).integers(0, len(objetos), (B, len(objetos)))
pesos = np.vstack([np.ones(len(objetos)), np.apply_along_axis(np.bincount, 1, muestras, minlength=len(objetos))])

salida = {k: {"contraste": k} for k in C}
for m in ("IP_L", "IP_W", "IP_log"):
    y = r.assign(y=r[m].clip(-1, 2)).groupby(["condicion", "iluminacion", "tipo", "objeto"]).y.agg(["sum", "count"])
    s, n = (y[c].unstack("objeto").reindex(columns=objetos).fillna(0) for c in ("sum", "count"))
    with np.errstate(invalid="ignore"):
        celdas = pd.DataFrame((s.values @ pesos.T) / (n.values @ pesos.T), index=s.index)   # columna 0 = estimación
    media = lambda c, ils: celdas.loc[[(c, i, t) for i in ils for t in TIPOS]].mean().values
    for k, (a, ia, b, ib) in C.items():
        d = media(a, ia) - media(b, ib)
        x, e = d[1:][~np.isnan(d[1:])], m[3:]
        salida[k].update({f"{e}_estimacion": d[0], f"{e}_ic_inf": np.percentile(x, 2.5), f"{e}_ic_sup": np.percentile(x, 97.5)})
        if m != "IP_L":
            salida[k][f"{e}_p"] = min(1.0, 2 * min((x <= 0).mean(), (x >= 0).mean()))
t = pd.DataFrame(salida.values())
t.round({c: (4 if c.endswith("_p") else 3) for c in t.columns if c != "contraste"}).to_csv(
    os.path.join(os.environ.get("OUT_DIR", RES), "bootstrap_contrastes_L_weber_log.csv"), index=False)
print(t.round(3).to_string(index=False))
