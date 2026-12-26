# -*- coding: utf-8 -*-
"""
Resumen del Bloque A: une las medidas y el IP de todos los objetos.
Uso: python resumen_bloque_A.py RAW SOMB GENREC1536 [SS ATD]
Salida:
  resumen_bloque_A_objetos.csv : una fila por objeto × condición × iluminación (métricas + IP mediano por tipo)
  resumen_bloque_A.csv         : medianas entre objetos por condición × iluminación (y nº de objetos)
  ip_bloque_A_por_rasgo.csv    : todos los rasgos de todos los objetos (para el modelo mixto)
"""
import csv
import glob
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
CONDS = sys.argv[1:] or ["RAW", "SOMB", "GENREC1536"]
SUF = "_".join(CONDS)
COLS = ["dE00_media", "dE00_media_norm", "dL_media", "SR_log_cociente", "HF_ratio_s1_vsRAW", "HF_corr_s1_vsRAW",
        "HF_corr_s4_vsRAW", "SSIM_media"]
TIPOS = ["relieve", "trazo", "mancha", "detalle"]


def leer(ruta):
    return list(csv.DictReader(open(ruta, encoding="utf-8"))) if os.path.isfile(ruta) else []


def ruta_met(base):
    # metricas_* que contenga todas las condiciones pedidas, en el orden que se calculó
    for r in sorted(glob.glob(os.path.join(base, "medidas", "metricas_*.csv")), key=len, reverse=True):
        nombres = os.path.basename(r)[len("metricas_"):-4].split("_")
        if all(c in nombres for c in CONDS):
            return r
    return None


filas, rasgos = [], []
for base in sorted(glob.glob(os.path.join(AQUI, "objetos", "A*"))):
    oid = os.path.basename(base)
    rm = ruta_met(base)
    if not rm:
        print(f"[--] {oid}: sin métricas con {CONDS}")
        continue
    met = leer(rm)
    ipf = leer(os.path.join(base, "medidas", f"ip_por_rasgo_SOMB_RAW_GENREC1536.csv")) if set(CONDS) <= {"RAW", "SOMB", "GENREC1536"} \
        else leer(os.path.join(base, "medidas", f"ip_por_rasgo_{SUF}.csv"))
    rasgos += ipf
    for m in met:
        if m["condicion"] not in CONDS:
            continue
        f = {"objeto": oid, "condicion": m["condicion"], "iluminacion": m["iluminacion"], "texeles": m["texeles"]}
        f.update({c: m.get(c, "") for c in COLS})
        for t in TIPOS:
            v = [float(r["IP"]) for r in ipf if r["condicion"] == m["condicion"] and r["iluminacion"] == m["iluminacion"]
                 and r["tipo"] == t and r["IP"] not in ("", None)]
            f[f"IP_{t}"] = round(float(np.median(v)), 3) if v else ""
        filas.append(f)

with open(os.path.join(AQUI, "resumen_bloque_A_objetos.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
with open(os.path.join(AQUI, "ip_bloque_A_por_rasgo.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rasgos[0]))
    w.writeheader()
    w.writerows(rasgos)

agg = []
for cond in CONDS:
    for ilum in ["difusa", "direccional", "sol"]:
        sel = [f for f in filas if f["condicion"] == cond and f["iluminacion"] == ilum]
        if not sel:
            continue
        a = {"condicion": cond, "iluminacion": ilum, "n_objetos": len(sel)}
        for c in COLS + [f"IP_{t}" for t in TIPOS]:
            v = [float(f[c]) for f in sel if f[c] not in ("", None)]
            a[c] = round(float(np.median(v)), 3) if v else ""
        # IP agregado sobre todos los rasgos (no medianas de medianas)
        for t in TIPOS:
            v = [float(r["IP"]) for r in rasgos if r["condicion"] == cond and r["iluminacion"] == ilum
                 and r["tipo"] == t and r["IP"] not in ("", None)]
            a[f"IP_{t}_todos_rasgos"] = round(float(np.median(v)), 3) if v else ""
            a[f"n_{t}"] = len(v)
        agg.append(a)
with open(os.path.join(AQUI, "resumen_bloque_A.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(agg[0]))
    w.writeheader()
    w.writerows(agg)
for a in agg:
    print(a)
