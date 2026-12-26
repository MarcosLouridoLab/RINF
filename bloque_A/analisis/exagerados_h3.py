# -*- coding: utf-8 -*-
"""
Complementos al análisis del IP (Bloque A):
  1. Rasgos exagerados / inventados: proporción de rasgos de contraste con IP > 1,25 (contraste mayor que en la GT),
     IP < 0 (contraste invertido) y, en parches de detalle, energía relativa > 1,25 con correlación < 0,5
     (energía de alta frecuencia que no está en la GT), por condición e iluminación.
  2. H3 (compromiso limpiar/conservar): por objeto × iluminación × tratamiento, reducción de sombra residual
     ΔSR = SR(RAW) − SR(trat.) frente a ΔIP = IP(trat.) − IP(RAW) (medianas de rasgos de contraste).
     Correlación de Spearman y figura (el «mapa del compromiso» del protocolo).
Uso: python exagerados_h3.py RAW SOMB GENREC1536 SS [ATD]
Entrada: ../ip_bloque_A_por_rasgo.csv y ../resumen_bloque_A_objetos.csv (regenerar con ../resumen_bloque_A.py)
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)
CONDS = sys.argv[1:] or ["RAW", "SOMB", "GENREC1536", "SS"]
SUF = "_".join(CONDS)
CONTRASTE = ["relieve", "trazo", "mancha"]

r = pd.read_csv(os.path.join(BASE, "ip_bloque_A_por_rasgo.csv"))
r = r[r.condicion.isin(CONDS)]
filas = []
for (c, il), g in r.groupby(["condicion", "iluminacion"]):
    gc = g[g.tipo.isin(CONTRASTE) & g.IP.notna()]
    gd = g[g.tipo == "detalle"]
    filas.append({"condicion": c, "iluminacion": il, "n_contraste": len(gc),
                  "pct_IP_mayor_1_25": round(100 * (gc.IP > 1.25).mean(), 1),
                  "pct_IP_negativo": round(100 * (gc.IP < 0).mean(), 1),
                  "n_detalle": len(gd),
                  "pct_detalle_energia_inventada": round(100 * ((gd.energia_rel > 1.25) & (gd.IP < 0.5)).mean(), 1)})
ex = pd.DataFrame(filas)
ex.to_csv(os.path.join(AQUI, f"exagerados_{SUF}.csv"), index=False)
print(ex.to_string(index=False))

o = pd.read_csv(os.path.join(BASE, "resumen_bloque_A_objetos.csv"))
o = o[o.condicion.isin(CONDS)]
ip = r[r.tipo.isin(CONTRASTE)].groupby(["objeto", "condicion", "iluminacion"]).IP.median().rename("IP_med").reset_index()
o = o.merge(ip, on=["objeto", "condicion", "iluminacion"], how="left")
raw = o[o.condicion == "RAW"].set_index(["objeto", "iluminacion"])
trat = [c for c in CONDS if c not in ("RAW", "SOMB")]
h3 = []
for c in trat:
    for _, f in o[o.condicion == c].iterrows():
        k = (f.objeto, f.iluminacion)
        if k in raw.index:
            h3.append({"tratamiento": c, "objeto": f.objeto, "iluminacion": f.iluminacion,
                       "dSR_limpieza": raw.loc[k, "SR_log_cociente"] - f.SR_log_cociente,
                       "dIP": f.IP_med - raw.loc[k, "IP_med"], "dL": f.dL_media})
h3 = pd.DataFrame(h3)
h3.to_csv(os.path.join(AQUI, f"h3_{SUF}.csv"), index=False)
lineas = []
for c, g in [("todos", h3)] + list(h3.groupby("tratamiento")):
    rho, p = spearmanr(g.dSR_limpieza, g.dIP)
    lineas.append(f"H3 {c}: n={len(g)} Spearman rho(ΔSR limpieza, ΔIP) = {rho:.3f}, p = {p:.3g}; "
                  f"mediana ΔSR = {g.dSR_limpieza.median():.3f}, mediana ΔIP = {g.dIP.median():.3f}")
open(os.path.join(AQUI, f"h3_{SUF}.txt"), "w", encoding="utf-8").write("\n".join(lineas))
print("\n".join(lineas))

col = {"GENREC1536": "#C44E52", "SS": "#55A868", "ATD": "#8172B2"}
mk = {"difusa": "o", "direccional": "^", "sol": "s"}
fig, ax = plt.subplots(figsize=(6.5, 5))
for _, f in h3.iterrows():
    ax.scatter(f.dSR_limpieza, f.dIP, color=col.get(f.tratamiento, "k"), marker=mk[f.iluminacion], alpha=0.8)
for c in trat:
    ax.scatter([], [], color=col.get(c, "k"), label=c)
for il, m in mk.items():
    ax.scatter([], [], color="grey", marker=m, label=il)
ax.axhline(0, color="k", lw=0.6)
ax.axvline(0, color="k", lw=0.6)
ax.set_xlabel("Limpieza de sombra: SR(RAW) − SR(tratamiento)")
ax.set_ylabel("Cambio de preservación: IP(tratamiento) − IP(RAW)")
ax.set_title("Compromiso limpiar / conservar (objeto × iluminación)")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(AQUI, f"fig_h3_compromiso_{SUF}.png"), dpi=150)
