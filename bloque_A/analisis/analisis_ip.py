# -*- coding: utf-8 -*-
"""
Análisis estadístico del índice de preservación (IP) en el Bloque A.

Uso (venv del proyecto, captura_virtual/gen/venv):  python analisis_ip.py [COND ...]
  por defecto: RAW SOMB GENREC1536  (cuando lleguen SS/ATD: python analisis_ip.py RAW SOMB GENREC1536 SS ATD)
Entrada: ../ip_bloque_A_por_rasgo.csv (regenerar antes con ../resumen_bloque_A.py <conds>)

Modelo (rasgos de contraste: relieve, trazo, mancha):
  IP_c ~ 0 + celda + (1 | objeto) + (1 | rasgo dentro de objeto)
  celda = condición × iluminación × tipo (codificación de medias de celda; los contrastes son combinaciones lineales).
  IP_c = IP recortado a [-1, 2] (los cocientes con C_GT pequeño pueden dispararse); sensibilidad sin recorte.
  Ajuste: statsmodels MixedLM (REML), objeto como grupo y rasgo como componente de varianza.
Contrastes:
  H1  relieve − media(trazo, mancha) en RAW, por iluminación y global (¿lo geométrico se pierde más?)
  H2  iluminación dura − difusa en RAW (direccional, sol), media de tipos
  H4  GEN_REC_1536 − RAW, por tipo y global
  ENM SOMB − RAW (cuánto añade la reconstrucción a la pérdida por sombra), global
  y, si están, SS − RAW y ATD − RAW.
Los «detalle» (IP = correlación de banda fina, otra escala) se analizan aparte con el mismo esquema.
Sensibilidad: sin A08/A09 (registro dudoso) y sin recorte del IP.
Salida en esta carpeta: contrastes_<conds>.csv, medianas_<conds>.csv, modelo_<conds>.txt, fig_*.png
"""
import os
import sys
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402

warnings.filterwarnings("ignore")
AQUI = os.path.dirname(os.path.abspath(__file__))
CONDS = sys.argv[1:] or ["RAW", "SOMB", "GENREC1536"]
SUF = "_".join(CONDS)
ILUMS = ["difusa", "direccional", "sol"]
CONTRASTE = ["relieve", "trazo", "mancha"]
EXCLUIR_SENS = ["A08_letter_opener", "A09_table_knocker"]


def cargar():
    d = pd.read_csv(os.path.join(os.path.dirname(AQUI), "ip_bloque_A_por_rasgo.csv"))
    d = d[d["condicion"].isin(CONDS) & d["IP"].notna()].copy()
    d["rasgo"] = d["objeto"] + "#" + d["id"].astype(str)
    d["celda"] = d["condicion"] + ":" + d["iluminacion"] + ":" + d["tipo"]
    return d


def ajustar(d, recorte=True):
    d = d.copy()
    d["y"] = d["IP"].clip(-1, 2) if recorte else d["IP"]
    m = smf.mixedlm("y ~ 0 + C(celda)", d, groups="objeto", re_formula="1",
                    vc_formula={"rasgo": "0 + C(rasgo)"}).fit(reml=True, method="lbfgs")
    return m


def vector(m, pesos):
    """pesos: dict celda -> peso. Devuelve estimación, IC95 y p de la combinación lineal."""
    nombres = list(m.fe_params.index)
    L = np.zeros((1, len(nombres)))   # solo efectos fijos (k_fe columnas)
    for c, w in pesos.items():
        k = f"C(celda)[{c}]"
        if k not in nombres:
            return None
        L[0, nombres.index(k)] = w
    t = m.t_test(L)
    est, ic = float(t.effect[0]), t.conf_int()[0]
    return est, float(ic[0]), float(ic[1]), float(t.pvalue)


def celdas(cond, ilums, tipos):
    cs = [f"{cond}:{i}:{t}" for i in ilums for t in tipos]
    return {c: 1 / len(cs) for c in cs}


def resta(a, b):
    r = dict(a)
    for k, v in b.items():
        r[k] = r.get(k, 0) - v
    return r


def contrastes(m, tipos):
    filas = []

    def add(nombre, pesos):
        v = vector(m, pesos)
        if v:
            filas.append({"contraste": nombre, "estimacion": round(v[0], 3), "ic95_inf": round(v[1], 3),
                          "ic95_sup": round(v[2], 3), "p": v[3]})
    if set(tipos) == set(CONTRASTE):
        for il in ILUMS + ["todas"]:
            ils = ILUMS if il == "todas" else [il]
            add(f"H1 relieve - cromaticos | RAW | {il}", resta(celdas("RAW", ils, ["relieve"]), celdas("RAW", ils, ["trazo", "mancha"])))
    for il in ["direccional", "sol"]:
        add(f"H2 {il} - difusa | RAW", resta(celdas("RAW", [il], tipos), celdas("RAW", ["difusa"], tipos)))
    disp = {k[len("C(celda)["):-1] for k in m.fe_params.index}

    def ilums_de(*conds):
        """Iluminaciones con todas las celdas presentes para esas condiciones (p. ej., ATD no tiene difusa)."""
        return [il for il in ILUMS if all(f"{c}:{il}:{t}" in disp for c in conds for t in tipos)]

    for cond in [c for c in CONDS if c != "RAW"]:
        etiqueta = {"SOMB": "ENM SOMB - RAW", "GENREC1536": "H4 GEN_REC_1536 - RAW"}.get(cond, f"{cond} - RAW")
        ils = ilums_de(cond, "RAW")
        nom = "todas" if ils == ILUMS else "+".join(ils)
        add(f"{etiqueta} | {nom}", resta(celdas(cond, ils, tipos), celdas("RAW", ils, tipos)))
        for t in tipos:
            add(f"{etiqueta} | {t} ({nom})", resta(celdas(cond, ils, [t]), celdas("RAW", ils, [t])))
        for il in ils:
            add(f"{etiqueta} | {il}", resta(celdas(cond, [il], tipos), celdas("RAW", [il], tipos)))
    # Comparaciones entre tratamientos, en las iluminaciones comunes
    trats = [c for c in ("ATD", "SS", "GENREC1536") if c in CONDS]
    for i, a in enumerate(trats):
        for b in trats[i + 1:]:
            ils = ilums_de(a, b)
            if ils:
                add(f"{a} - {b} | {'+'.join(ils)}", resta(celdas(a, ils, tipos), celdas(b, ils, tipos)))
                for t in tipos:
                    add(f"{a} - {b} | {t} ({'+'.join(ils)})", resta(celdas(a, ils, [t]), celdas(b, ils, [t])))
    return pd.DataFrame(filas)


def figuras(d):
    colores = {"RAW": "#4C72B0", "SOMB": "#999999", "GENREC1536": "#C44E52", "SS": "#55A868", "ATD": "#8172B2",
               "SS2048up": "#8FBC8F"}
    tipos = ["relieve", "trazo", "mancha", "detalle"]
    fig, axs = plt.subplots(1, 4, figsize=(15, 4), sharey=False)
    for ax, t in zip(axs, tipos):
        for j, c in enumerate(CONDS):
            for i, il in enumerate(ILUMS):
                v = d[(d.condicion == c) & (d.iluminacion == il) & (d.tipo == t)]["IP"]
                if len(v) == 0:
                    continue
                q1, med, q3 = np.percentile(v, [25, 50, 75])
                x = i + (j - (len(CONDS) - 1) / 2) * 0.22
                ax.errorbar(x, med, yerr=[[med - q1], [q3 - med]], fmt="o", color=colores.get(c, "k"),
                            label=c if (i == 0) else None, capsize=2)
        ax.axhline(1, color="k", lw=0.6, ls=":")
        ax.axhline(0, color="k", lw=0.4)
        ax.set_xticks(range(3))
        ax.set_xticklabels(ILUMS)
        ax.set_title(t)
        ax.set_ylim(-0.3, 1.5)
    axs[0].set_ylabel("IP (mediana y RIC)")
    axs[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(AQUI, f"fig_ip_condicion_iluminacion_tipo_{SUF}.png"), dpi=150)
    plt.close(fig)
    # Por objeto: RAW frente a cada tratamiento (IP mediano de rasgos de contraste)
    otros = [c for c in CONDS if c not in ("RAW", "SOMB")]
    if otros:
        fig, axs = plt.subplots(1, len(ILUMS), figsize=(13, 4.2), sharey=True)
        dd = d[d.tipo.isin(CONTRASTE)]
        for ax, il in zip(axs, ILUMS):
            med = dd[dd.iluminacion == il].groupby(["objeto", "condicion"])["IP"].median().unstack()
            for c in otros:
                if c in med and "RAW" in med:
                    ax.scatter(med["RAW"], med[c], color=colores.get(c, "k"), label=c)
                    for o in med.index:
                        ax.annotate(o[:3], (med.loc[o, "RAW"], med.loc[o, c]), fontsize=7)
            ax.plot([-0.2, 1.2], [-0.2, 1.2], "k:", lw=0.7)
            ax.set_title(il)
            ax.set_xlabel("IP RAW (mediana por objeto)")
        axs[0].set_ylabel("IP tratamiento")
        axs[0].legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(os.path.join(AQUI, f"fig_ip_por_objeto_{SUF}.png"), dpi=150)
        plt.close(fig)


def main():
    d = cargar()
    med = d.groupby(["condicion", "iluminacion", "tipo"])["IP"].agg(
        n="count", mediana="median", q1=lambda s: s.quantile(.25), q3=lambda s: s.quantile(.75)).round(3).reset_index()
    med.to_csv(os.path.join(AQUI, f"medianas_{SUF}.csv"), index=False)
    salida, tablas = [], []
    for nombre, dd, tipos, rec in [
        ("principal (relieve/trazo/mancha, IP recortado [-1,2])", d[d.tipo.isin(CONTRASTE)], CONTRASTE, True),
        ("sensibilidad sin A08/A09", d[d.tipo.isin(CONTRASTE) & ~d.objeto.isin(EXCLUIR_SENS)], CONTRASTE, True),
        ("sensibilidad sin recorte", d[d.tipo.isin(CONTRASTE)], CONTRASTE, False),
        ("detalle (correlación de banda fina)", d[d.tipo == "detalle"], ["detalle"], False),
    ]:
        m = ajustar(dd, rec)
        c = contrastes(m, tipos)
        c.insert(0, "analisis", nombre)
        tablas.append(c)
        salida.append(f"=== {nombre} ===\nN={len(dd)} observaciones, {dd.rasgo.nunique()} rasgos, {dd.objeto.nunique()} objetos\n"
                      f"Varianza objeto={float(m.cov_re.iloc[0, 0]):.4f}; rasgo={float(m.vcomp[0]):.4f}; residual={m.scale:.4f}\n"
                      f"{c.to_string(index=False)}\n")
    pd.concat(tablas).to_csv(os.path.join(AQUI, f"contrastes_{SUF}.csv"), index=False)
    open(os.path.join(AQUI, f"modelo_{SUF}.txt"), "w", encoding="utf-8").write("\n".join(salida))
    print("\n".join(salida))
    figuras(d)


if __name__ == "__main__":
    main()
