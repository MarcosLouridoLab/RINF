# -*- coding: utf-8 -*-
"""
Bootstrap por objeto (Bloque A): remuestreo de los objetos con reemplazo (B réplicas), que respeta la dependencia
de los rasgos dentro de cada objeto. Para cada réplica se recalculan:
  - Contrastes (IP de contraste recortado a [-1, 2], como el modelo mixto): media de medias de celda
    (condición × iluminación × tipo), igual ponderación por celda:
      ATD−RAW (dir+sol, dir, sol), ATD−SS (dir+sol), ATD−GEN (dir+sol), GEN−RAW, SS−RAW (dir+sol y todas),
      SOMB−RAW, H2 (RAW direccional−difusa, sol−difusa), y los mismos para el detalle.
  - H1 por tratamiento: media de ΔIP (trat − RAW, pareado por rasgo) en relieve − media en cromáticos.
  - Medianas de la Tabla 2 (IP por condición × iluminación × tipo, mediana de todos los rasgos de la réplica).
IC 95 % por percentiles (2,5 y 97,5). Semilla fija.
Uso: python bootstrap_objetos.py [B]       (por defecto B = 4000)
Salida: bootstrap_contrastes.csv, bootstrap_h1.csv, bootstrap_medianas.csv
"""
import os
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
B = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
SEMILLA = 2026
CONTRASTE = ["relieve", "trazo", "mancha"]
ILUMS = ["difusa", "direccional", "sol"]
DS = ["direccional", "sol"]

r = pd.read_csv(os.path.join(os.path.dirname(AQUI), "ip_bloque_A_por_rasgo.csv"))
r = r[r.IP.notna()].copy()
r["y"] = np.where(r.tipo.isin(CONTRASTE), r.IP.clip(-1, 2), r.IP)
objetos = sorted(r.objeto.unique())
rng = np.random.default_rng(SEMILLA)

# Sumas y recuentos por objeto y celda (para recalcular medias de celda rápido)
agg = r.groupby(["objeto", "condicion", "iluminacion", "tipo"]).y.agg(["sum", "count"])


def medias_celda(muestra):
    """Media por celda agregando los objetos de la muestra (con repeticiones)."""
    sub = agg.loc[agg.index.get_level_values(0).isin(set(muestra))]
    pesos = pd.Series(muestra).value_counts()
    w = sub.index.get_level_values(0).map(pesos).values
    s = (sub["sum"] * w).groupby(level=[1, 2, 3]).sum()
    n = (sub["count"] * w).groupby(level=[1, 2, 3]).sum()
    return s / n


def media(mc, cond, ils, tipos):
    v = [mc.get((cond, il, t), np.nan) for il in ils for t in tipos]
    return float(np.nanmean(v)) if not all(np.isnan(v)) else np.nan


CONTRASTES = {
    "ATD - RAW | dir+sol": (("ATD", DS), ("RAW", DS)),
    "ATD - RAW | direccional": (("ATD", ["direccional"]), ("RAW", ["direccional"])),
    "ATD - RAW | sol": (("ATD", ["sol"]), ("RAW", ["sol"])),
    "ATD - SS | dir+sol": (("ATD", DS), ("SS", DS)),
    "ATD - GENREC1536 | dir+sol": (("ATD", DS), ("GENREC1536", DS)),
    "GENREC1536 - RAW | todas": (("GENREC1536", ILUMS), ("RAW", ILUMS)),
    "GENREC1536 - RAW | dir+sol": (("GENREC1536", DS), ("RAW", DS)),
    "SS - RAW | todas": (("SS", ILUMS), ("RAW", ILUMS)),
    "SS - RAW | dir+sol": (("SS", DS), ("RAW", DS)),
    "SOMB - RAW | todas": (("SOMB", ILUMS), ("RAW", ILUMS)),
    "H2 RAW direccional - difusa": (("RAW", ["direccional"]), ("RAW", ["difusa"])),
    "H2 RAW sol - difusa": (("RAW", ["sol"]), ("RAW", ["difusa"])),
}


def contrastes(mc):
    out = {}
    for grupo, tipos in (("contraste", CONTRASTE), ("detalle", ["detalle"])):
        for nom, ((a, ia), (b, ib)) in CONTRASTES.items():
            out[f"{grupo} | {nom}"] = media(mc, a, ia, tipos) - media(mc, b, ib, tipos)
    out["contraste | H1 RAW relieve - cromaticos"] = media(mc, "RAW", ILUMS, ["relieve"]) - media(mc, "RAW", ILUMS, ["trazo", "mancha"])
    return out


# H1 por tratamiento: ΔIP pareado por rasgo
w = r[r.tipo.isin(CONTRASTE)].pivot_table(index=["objeto", "id", "tipo", "iluminacion"], columns="condicion", values="y").reset_index()


def h1(muestra):
    pesos = pd.Series(muestra).value_counts()
    out = {}
    for t in ("GENREC1536", "SS", "ATD"):
        d = w.dropna(subset=["RAW", t])
        d = d[d.objeto.isin(pesos.index)]
        k = d.objeto.map(pesos).values
        dip = (d[t] - d["RAW"]).values
        geo = (d.tipo == "relieve").values
        out[f"H1 {t}: dIP relieve - cromaticos"] = np.average(dip[geo], weights=k[geo]) - np.average(dip[~geo], weights=k[~geo])
    return out


def medianas(muestra):
    pesos = pd.Series(muestra).value_counts()
    out = {}
    for (c, il, t), g in r.groupby(["condicion", "iluminacion", "tipo"]):
        g = g[g.objeto.isin(pesos.index)]
        if len(g):
            out[(c, il, t)] = float(np.median(np.repeat(g.IP.values, g.objeto.map(pesos).values)))
    return out


def resumen(est, reps, nombre_col):
    filas = []
    for k, v in est.items():
        x = np.array([rp[k] for rp in reps if k in rp and not np.isnan(rp[k])])
        lo, hi = np.percentile(x, [2.5, 97.5]) if len(x) else (np.nan, np.nan)
        fila = dict(zip(nombre_col, k if isinstance(k, tuple) else (k,)))
        fila.update({"estimacion": round(v, 3), "ic95_inf": round(lo, 3), "ic95_sup": round(hi, 3),
                     "p_boot_2colas": round(min(1.0, 2 * min((x <= 0).mean(), (x >= 0).mean())), 4) if len(x) else np.nan,
                     "B_validas": len(x)})
        filas.append(fila)
    return pd.DataFrame(filas)


est_c, est_h, est_m = contrastes(medias_celda(objetos)), h1(objetos), medianas(objetos)
rc, rh, rm = [], [], []
for b in range(B):
    m = list(rng.choice(objetos, size=len(objetos), replace=True))
    rc.append(contrastes(medias_celda(m)))
    rh.append(h1(m))
    rm.append(medianas(m))
    if (b + 1) % 500 == 0:
        print(f"{b + 1}/{B}", flush=True)
resumen(est_c, rc, ["contraste"]).to_csv(os.path.join(AQUI, "bootstrap_contrastes.csv"), index=False)
resumen(est_h, rh, ["contraste"]).to_csv(os.path.join(AQUI, "bootstrap_h1.csv"), index=False)
mm = resumen(est_m, rm, ["condicion", "iluminacion", "tipo"])
mm.drop(columns=["p_boot_2colas"]).to_csv(os.path.join(AQUI, "bootstrap_medianas.csv"), index=False)
print(pd.read_csv(os.path.join(AQUI, "bootstrap_contrastes.csv")).to_string(index=False))
print(pd.read_csv(os.path.join(AQUI, "bootstrap_h1.csv")).to_string(index=False))
