"""Figuras del artículo.

Lee los CSV de ../resultados (copiados de bloque_A/ y bloque_A/analisis/) y los recortes de articulo/recortes
(generados con recortes.py). Escribe PNG a 300 ppp en articulo/figuras/.
Uso: python3 articulo/figuras.py
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
from matplotlib.ticker import FuncFormatter
from PIL import Image

BASE = os.path.abspath(os.path.dirname(__file__))
DAT = os.path.join(BASE, "..", "resultados")
REC = os.path.join(BASE, "recortes")
OUT = os.path.join(BASE, "figuras")
os.makedirs(OUT, exist_ok=True)

# Paleta: tratamientos en orden fijo (validada: azul, naranja, aqua), referencias en gris
COL = {"RAW": "#52514e", "SOMB": "#a9a8a2", "GEN": "#2a78d6", "SS": "#eb6834", "ATD": "#1baf7a", "GT": "#0b0b0b"}
MRK = {"RAW": "o", "SOMB": "D", "GEN": "s", "SS": "v", "ATD": "^"}
NOM = {"RAW": "Sin tratar", "SOMB": "Solo sombra (ref.)", "GEN": "IA generativa", "SS": "Filtro (Sampler)",
       "ATD": "Guiado por trazos (Agisoft)", "GT": "Albedo verdadero"}
NOM_CORTO = {"GT": "Albedo\nverdadero", "SOMB": "Solo\nsombra", "RAW": "Sin\ntratar", "GEN": "IA\ngenerativa",
             "SS": "Filtro\n(Sampler)", "ATD": "Guiado por\ntrazos"}
LUZ = {"difusa": "Difusa", "direccional": "Direccional", "sol": "Solar"}
# Rampa secuencial (dureza de la luz): difusa clara -> direccional oscura
COL_LUZ = {"difusa": "#a9c6ee", "sol": "#4f8fdc", "direccional": "#1d4f91"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.facecolor": "white",
})
coma = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))


def es(v, d=2):
    return f"{v:.{d}f}".replace(".", ",")


def guardar(fig, nombre):
    fig.savefig(os.path.join(OUT, nombre))
    plt.close(fig)
    print("ok", nombre)


def leer(nombre):
    df = pd.read_csv(os.path.join(DAT, nombre))
    if "condicion" in df:
        df["condicion"] = df["condicion"].replace({"GENREC1536": "GEN"})
    if "tratamiento" in df:
        df["tratamiento"] = df["tratamiento"].replace({"GENREC1536": "GEN"})
    return df


def recortar_objeto(im, umbral=12, margen=20):
    a = np.asarray(im.convert("L")).astype(int)
    fondo = np.median(np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]]))
    ys, xs = np.where(np.abs(a - fondo) > umbral)
    if len(xs) == 0:
        return im
    return im.crop((max(xs.min() - margen, 0), max(ys.min() - margen, 0),
                    min(xs.max() + margen, im.size[0]), min(ys.max() + margen, im.size[1])))


# ---------------------------------------------------------------- Fig. 1 protocolo
def fig_protocolo():
    fig = plt.figure(figsize=(7.2, 3.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(0, 47); ax.axis("off")
    pasos = [
        (1, "1. Referencia", "Escaneo Smithsonian\n(albedo y normales\nconocidos)"),
        (21, "2. Captura virtual", "Blender Cycles\n3 iluminaciones\n288 imágenes/objeto"),
        (41, "3. Reconstrucción", "RealityScan: malla común,\ntextura por iluminación\ny horneado al UV original"),
        (61, "4. De-lighting", "Marigold (IA), sobre las fotos\nAgisoft (trazos) y Sampler\n(filtro), sobre la textura"),
        (81, "5. Medida", "En el UV original: ΔE00,\nsombreado residual e\níndice de preservación"),
    ]
    for x, tit, txt in pasos:
        ax.add_patch(FancyBboxPatch((x, 1.5), 17.5, 44, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    fc="#f6f5f2", ec="#d8d7d2", lw=0.8))
        ax.text(x + 8.75, 42.5, tit, ha="center", va="center", fontsize=8, weight="bold", color=INK)
        ax.text(x + 8.75, 8, txt, ha="center", va="center", fontsize=6.4, color=INK2, linespacing=1.35)
    for x in (19.2, 39.2, 59.2, 79.2):
        ax.add_patch(FancyArrowPatch((x, 26), (x + 1.6, 26), arrowstyle="-|>", mutation_scale=9, color=INK2, lw=1))

    def img(x0, y0, w, h, im, titulo=None, color=INK2):
        sub = fig.add_axes([x0 / 100, y0 / 47, w / 100, h / 47]); sub.imshow(im); sub.axis("off")
        if titulo:
            sub.set_title(titulo, fontsize=6.4, color=color, pad=1.5, weight="bold" if color != INK2 else "normal")
    img(2.5, 15.5, 14.5, 23, Image.open(os.path.join(REC, "A03_direccional_GT.png")), "albedo verdadero (UV)")
    for k, luz in enumerate(("difusa", "direccional", "sol")):
        im = recortar_objeto(Image.open(os.path.join(REC, f"A03_v030_{luz}.jpg")))
        img(21.3 + k * 5.7, 16, 5.4, 22, im, LUZ[luz])
    img(42.5, 15.5, 14.5, 23, Image.open(os.path.join(REC, "A03_direccional_RAW.png")), "textura sin tratar")
    for k, c in enumerate(("ATD", "SS", "GEN")):
        img(61.6 + k * 5.6, 22, 5.2, 11, Image.open(os.path.join(REC, f"A03_direccional_{c}.png")), c, COL[c])
    img(82.5, 15.5, 14.5, 23, Image.open(os.path.join(REC, "A01_revision_recortes.jpg")).crop((1200, 14, 1400, 200)), "rasgo y anillo de contraste")
    guardar(fig, "fig01_protocolo.png")


# ---------------------------------------------------------------- Fig. 2 objetos
def fig_objetos():
    im = Image.open(os.path.join(REC, "control_orientacion_todos.jpg"))
    W, H = im.size; tw = W // 10
    nombres = ["A01 Jarra de Dave\ngres", "A02 Jarra de Commeraw\ngres vidriado", "A03 Fangyi\nbronce",
               "A04 Gong\nbronce", "A05 Xianglu\nbronce con incrustaciones", "A06 Cosmic Buddha\npiedra",
               "A07 Paraíso de Amitabha\npiedra (relieve)", "A08 Abrecartas\nmadera", "A09 Llamador\nmadera pintada",
               "A10 Colmillo de Loango\nmarfil"]
    fig, axs = plt.subplots(2, 5, figsize=(7.2, 4.0))
    for k, ax in enumerate(axs.flat):
        t = im.crop((k * tw, 22, (k + 1) * tw, int(H * 0.5)))
        t = recortar_objeto(t, umbral=18, margen=8)
        ax.imshow(t); ax.set_facecolor("black"); ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_xlabel(nombres[k], fontsize=6.6, color=INK, linespacing=1.2)
        ax.grid(False)
    fig.subplots_adjust(wspace=0.08, hspace=0.35)
    guardar(fig, "fig02_objetos.png")


# ---------------------------------------------------------------- Fig. 3 rasgos
def fig_rasgos():
    im = Image.open(os.path.join(REC, "A01_revision_recortes.jpg"))
    sel = [(6, "Relieve (incisión)"), (1, "Relieve puntual"), (18, "Trazo"), (37, "Mancha"), (40, "Parche de detalle")]
    fig, axs = plt.subplots(1, 5, figsize=(7.2, 1.9))
    for ax, (i, t) in zip(axs, sel):
        r, c = divmod(i, 10)
        ax.imshow(im.crop((c * 200, r * 200 + 14, c * 200 + 200, r * 200 + 200)))
        ax.set_title(t, fontsize=8, color=INK); ax.axis("off")
    guardar(fig, "fig03_rasgos.png")


# ---------------------------------------------------------------- Fig. 4 y 5 recortes comparativos
def tira(axs, pref, conds, titulos=True, etiqueta=None):
    for j, (ax, c) in enumerate(zip(axs, conds)):
        ax.imshow(Image.open(os.path.join(REC, f"{pref}_{c}.png"))); ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
        for s in ax.spines.values():
            s.set_edgecolor(COL.get(c, INK2) if c in ("GEN", "SS", "ATD") else "#c9c8c2"); s.set_linewidth(1.6 if c in ("GEN", "SS", "ATD") else 0.6)
            s.set_visible(True)
        if titulos:
            ax.set_title(NOM_CORTO[c], fontsize=7.6, color=INK, linespacing=1.15)
    if etiqueta:
        axs[0].set_ylabel(etiqueta, fontsize=7.6, color=INK, labelpad=4, linespacing=1.2)


def fig_comparativa():
    conds = ["GT", "SOMB", "RAW", "GEN", "SS", "ATD"]
    filas = [("A01_direccional", "A01 Jarra de Dave\n(incisiones, gres)"), ("A03_direccional", "A03 Fangyi\n(decoración, bronce)"),
             ("A04_direccional", "A04 Gong\n(relieve, bronce)"), ("A07_direccional", "A07 Amitabha\n(relieve, piedra)")]
    fig, axs = plt.subplots(len(filas), 6, figsize=(7.2, 5.3))
    for i, (p, e) in enumerate(filas):
        tira(axs[i], p, conds, titulos=(i == 0), etiqueta=e)
    fig.subplots_adjust(wspace=0.04, hspace=0.06)
    guardar(fig, "fig04_comparativa_direccional.png")


def fig_luces():
    conds = ["GT", "SOMB", "RAW", "GEN", "SS", "ATD"]
    fig, axs = plt.subplots(3, 6, figsize=(7.2, 4.0))
    for i, luz in enumerate(("difusa", "sol", "direccional")):
        tira(axs[i], f"A01_{luz}", conds, titulos=(i == 0), etiqueta=f"Luz {LUZ[luz].lower()}")
    axs[0, 5].text(0.5, 0.06, "= sin tratar*", transform=axs[0, 5].transAxes, ha="center", fontsize=6.5, color="white",
                   bbox=dict(fc="#00000088", ec="none", pad=1.5))
    fig.subplots_adjust(wspace=0.04, hspace=0.06)
    guardar(fig, "fig07_luz_de_captura_A01.png")


# ---------------------------------------------------------------- Fig. 6 dónde se pierde la evidencia
def fig_cascada():
    m = leer("medianas_RAW_SOMB_GENREC1536_SS_ATD.csv")
    m = m[m["tipo"] != "detalle"].groupby(["condicion", "iluminacion"])["mediana"].mean()
    fig, ax = plt.subplots(figsize=(7.2, 2.5))
    luces = ["difusa", "sol", "direccional"]
    for k, luz in enumerate(luces):
        y = 2 - k
        somb, raw = m[("SOMB", luz)], m[("RAW", luz)]
        ax.plot([1, somb], [y, y], color="#d8d7d2", lw=7, solid_capstyle="round", zorder=1)
        ax.plot([somb, raw], [y, y], color=COL["RAW"], lw=7, solid_capstyle="round", alpha=0.35, zorder=1)
        ax.scatter([1], [y], s=60, color=COL["GT"], zorder=3)
        ax.scatter([somb], [y], s=60, marker="D", color=COL["SOMB"], ec="white", lw=1.5, zorder=3)
        ax.scatter([raw], [y], s=60, color=COL["RAW"], ec="white", lw=1.5, zorder=3)
        ax.text(raw - 0.03, y + 0.22, f"sin tratar {es(raw)}", ha="right" if raw < somb else "left", fontsize=7.2, color=INK2)
        ax.text(somb + 0.03 if somb > 1 else somb + 0.03, y + 0.22, f"solo sombra {es(somb)}", ha="left", fontsize=7.2, color=INK2)
    ax.set_yticks([2, 1, 0]); ax.set_yticklabels([f"Luz {LUZ[l].lower()}" for l in luces])
    ax.set_xlim(0, 1.38); ax.set_ylim(-0.6, 2.6); ax.xaxis.set_major_formatter(coma)
    ax.axvline(1, color=INK, lw=0.8, ls=(0, (2, 2)))
    ax.text(1.01, 2.45, "albedo verdadero = 1", fontsize=7, color=INK)
    ax.set_xlabel("Índice de preservación (mediana de relieve, trazo y mancha)")
    ax.grid(axis="y", visible=False)
    guardar(fig, "fig06_enmascaramiento_por_sombra.png")


# ---------------------------------------------------------------- Fig. 7 limpio no es fiel
def fig_limpio_fiel():
    r = leer("resumen_bloque_A.csv")
    r["IP"] = r[["IP_relieve", "IP_trazo", "IP_mancha"]].mean(axis=1)
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    luces = {"difusa": "dif.", "direccional": "dir.", "sol": "sol."}
    for luz in ("direccional", "sol"):
        raw = r[(r.condicion == "RAW") & (r.iluminacion == luz)].iloc[0]
        for c in ("GEN", "SS", "ATD"):
            t = r[(r.condicion == c) & (r.iluminacion == luz)].iloc[0]
            ax.annotate("", xy=(t.dE00_media, t.IP), xytext=(raw.dE00_media, raw.IP),
                        arrowprops=dict(arrowstyle="-|>", color=COL[c], lw=0.9, alpha=0.55, shrinkA=6, shrinkB=6))
    desp = {("RAW", "difusa"): (6, 4), ("RAW", "direccional"): (-16, -17), ("RAW", "sol"): (6, 4),
            ("SOMB", "difusa"): (6, -3), ("SOMB", "direccional"): (6, 4), ("SOMB", "sol"): (6, 4),
            ("GEN", "difusa"): (-42, -8), ("GEN", "direccional"): (4, -13), ("GEN", "sol"): (-38, 4),
            ("SS", "difusa"): (6, 4), ("SS", "direccional"): (6, -8), ("SS", "sol"): (6, 4),
            ("ATD", "direccional"): (-36, 3), ("ATD", "sol"): (6, 4)}
    for c in ("SOMB", "RAW", "GEN", "SS", "ATD"):
        d = r[r.condicion == c]
        ax.scatter(d.dE00_media, d.IP, s=58, marker=MRK[c], color=COL[c] if c != "SOMB" else "white",
                   ec=COL[c] if c == "SOMB" else "white", lw=1.4, zorder=3, label=NOM[c])
        for _, f in d.iterrows():
            dx, dy = desp.get((c, f.iluminacion), (6, 4))
            ax.annotate(f"{c} {luces[f.iluminacion]}", (f.dE00_media, f.IP), xytext=(dx, dy), textcoords="offset points",
                        fontsize=6.6, color=INK)
    ax.set_xlim(0, 29); ax.set_ylim(-0.05, 1.25)
    ax.xaxis.set_major_formatter(coma); ax.yaxis.set_major_formatter(coma)
    ax.set_xlabel("Error de color frente al albedo verdadero (ΔE00 medio; menor = color más fiel)")
    ax.set_ylabel("Índice de preservación de rasgos\n(mayor = más evidencia conservada)")
    ax.legend(loc="upper right", bbox_to_anchor=(1, 0.93), fontsize=7, frameon=False, ncol=1)
    guardar(fig, "fig05_limpio_no_es_fiel.png")


# ---------------------------------------------------------------- Fig. 8 IP por tratamiento, luz y tipo
def fig_ip_tipos():
    m = leer("medianas_RAW_SOMB_GENREC1536_SS_ATD.csv")
    tipos = [("relieve", "Relieve (geométrico)"), ("trazo", "Trazo (cromático)"), ("mancha", "Mancha (cromático)"),
             ("detalle", "Detalle fino (correlación)")]
    conds = ["SOMB", "RAW", "GEN", "SS", "ATD"]
    luces = ["difusa", "sol", "direccional"]
    fig, axs = plt.subplots(1, 4, figsize=(7.2, 3.0), sharey=True)
    for ax, (t, tt) in zip(axs, tipos):
        for i, c in enumerate(conds):
            for k, luz in enumerate(luces):
                f = m[(m.condicion == c) & (m.iluminacion == luz) & (m.tipo == t)]
                if f.empty:
                    continue
                f = f.iloc[0]; x = i + (k - 1) * 0.24
                ax.plot([x, x], [f.q1, f.q3], color=COL_LUZ[luz], lw=1.4, alpha=0.6)
                ax.scatter([x], [f.mediana], s=18, color=COL_LUZ[luz], ec="white", lw=0.6, zorder=3,
                           label=f"Luz {LUZ[luz].lower()}" if (i == 0 and t == "relieve") else None)
        ax.set_xticks(range(len(conds)))
        ax.set_xticklabels(conds, fontsize=6.8)
        for tl, c in zip(ax.get_xticklabels(), conds):
            if c in ("GEN", "SS", "ATD"):
                tl.set_color(COL[c]); tl.set_weight("bold")
        ax.axhline(1, color=INK, lw=0.6, ls=(0, (2, 2)))
        ax.set_title(tt, fontsize=7.8); ax.set_ylim(-0.05, 1.4); ax.yaxis.set_major_formatter(coma)
        ax.grid(axis="x", visible=False)
    axs[0].set_ylabel("Índice de preservación (mediana y RIC)")
    axs[0].legend(loc="upper left", bbox_to_anchor=(0, -0.2), ncol=3, fontsize=7, frameon=False)
    fig.subplots_adjust(wspace=0.08)
    guardar(fig, "fig08_preservacion_por_tipo.png")


# ---------------------------------------------------------------- Fig. 9 compromiso limpiar / conservar
def fig_compromiso():
    h = leer("h3_RAW_SOMB_GENREC1536_SS_ATD.csv")
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.7), sharey=True, sharex=True)
    for ax, c in zip(axs, ("GEN", "SS", "ATD")):
        d = h[h.tratamiento == c].dropna(subset=["dSR_limpieza", "dIP"])
        ax.axhline(0, color=INK2, lw=0.7)
        ax.scatter(d.dSR_limpieza, d.dIP, s=20, marker=MRK[c], color=COL[c], ec="white", lw=0.5, zorder=3)
        rho = d[["dSR_limpieza", "dIP"]].corr(method="spearman").iloc[0, 1]
        ax.set_title(f"{NOM[c]}", fontsize=8, color=INK)
        ax.text(0.97, 0.04, f"ρ = {es(rho)}\nmediana ΔIP = {es(d.dIP.median())}", transform=ax.transAxes, va="bottom", ha="right", fontsize=7, color=INK)
        ax.xaxis.set_major_formatter(coma); ax.yaxis.set_major_formatter(coma)
        ax.set_xlabel("Sombreado eliminado (ΔSR)")
    axs[0].set_ylabel("Cambio en preservación (ΔIP)")
    fig.subplots_adjust(wspace=0.08)
    guardar(fig, "fig10_compromiso_limpiar_conservar.png")


# ---------------------------------------------------------------- Fig. 10 rasgos invertidos
def fig_invertidos():
    e = leer("exagerados_RAW_SOMB_GENREC1536_SS_ATD.csv")
    conds = ["RAW", "GEN", "SS", "ATD"]; luces = ["difusa", "sol", "direccional"]
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    w = 0.25
    for k, luz in enumerate(luces):
        for i, c in enumerate(conds):
            f = e[(e.condicion == c) & (e.iluminacion == luz)]
            if f.empty:
                ax.text(i + (k - 1) * w, 0.4, "= sin\ntratar", ha="center", fontsize=5.6, color=INK2)
                continue
            v = f.iloc[0].pct_IP_negativo
            ax.bar(i + (k - 1) * w, v, w - 0.03, color=COL_LUZ[luz], label=f"Luz {LUZ[luz].lower()}" if i == 0 else None)
            ax.text(i + (k - 1) * w, v + 0.4, es(v, 0) if v >= 10 else es(v, 1), ha="center", fontsize=6.4, color=INK)
    ax.set_xticks(range(len(conds))); ax.set_xticklabels(["Sin tratar", "IA generativa", "Filtro\n(Sampler)", "Guiado por trazos\n(Agisoft)"])
    for tl, c in zip(ax.get_xticklabels(), conds):
        if c != "RAW":
            tl.set_color(COL[c]); tl.set_weight("bold")
    ax.set_ylabel("Rasgos invertidos (%)"); ax.yaxis.set_major_formatter(coma)
    ax.legend(fontsize=7, frameon=False, ncol=3, loc="upper left"); ax.grid(axis="x", visible=False); ax.set_ylim(0, 22)
    guardar(fig, "fig11_rasgos_invertidos.png")


# ---------------------------------------------------------------- Fig. 11 mecanismo de la IA generativa
def fig_mecanismo_gen():
    v = leer("verificacion_gen.csv")
    g = v.groupby("objeto")[["detalle_foto_vs_DiffCol", "detalle_GEN_vs_DiffCol"]].mean()
    r = leer("resumen_bloque_A_objetos.csv")
    r = r[r.condicion.isin(["GEN"])].groupby("objeto")["IP_detalle"].mean()
    g["final"] = r
    g = g.sort_values("detalle_GEN_vs_DiffCol")
    nombres = {"A01_dave_jar": "A01 Jarra de Dave", "A02_commeraw_jug": "A02 Commeraw", "A03_fangyi": "A03 Fangyi",
               "A04_gong_ewer": "A04 Gong", "A05_xianglu": "A05 Xianglu", "A06_cosmic_buddha": "A06 Cosmic Buddha",
               "A07_amitabha_paradise": "A07 Amitabha", "A08_letter_opener": "A08 Abrecartas",
               "A09_table_knocker": "A09 Llamador", "A10_loango_tusk": "A10 Colmillo"}
    fig, ax = plt.subplots(figsize=(7.2, 3.5))
    y = np.arange(len(g))
    for yi, (_, f) in zip(y, g.iterrows()):
        ax.plot([f.detalle_GEN_vs_DiffCol, f.detalle_foto_vs_DiffCol], [yi, yi], color="#d8d7d2", lw=2, zorder=1)
    ax.scatter(g.detalle_foto_vs_DiffCol, y, s=36, color=COL["RAW"], label="Fotografía de captura", zorder=3)
    ax.scatter(g.detalle_GEN_vs_DiffCol, y, s=36, marker="s", color=COL["GEN"], label="Albedo estimado por Marigold (misma imagen)", zorder=3)
    ax.set_yticks(y); ax.set_yticklabels([nombres.get(o, o) for o in g.index])
    ax.set_xlim(-0.05, 1.05); ax.xaxis.set_major_formatter(coma)
    ax.set_xlabel("Correlación del detalle fino con el albedo verdadero (por imagen)")
    ax.legend(fontsize=7, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2); ax.grid(axis="y", visible=False)
    guardar(fig, "fig09_mecanismo_ia_generativa.png")


# ---------------------------------------------------------------- Fig. 12 guía de decisión
def fig_guia():
    fig = plt.figure(figsize=(7.2, 3.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(0, 50); ax.axis("off")
    ax.add_patch(FancyBboxPatch((32, 42), 36, 6, boxstyle="round,pad=0.3,rounding_size=1.5", fc=INK, ec="none"))
    ax.text(50, 45, "¿Para qué se va a usar el modelo?", ha="center", va="center", color="white", fontsize=9, weight="bold")
    cols = [
        ("Documentación e\ninvestigación", "#1d4f91", "Capturar con luz difusa", "Sin de-lighting o solo\nguiado por trazos",
         "IP en rasgos clave\ny rasgos invertidos"),
        ("Divulgación con\nreiluminación", "#4f8fdc", "Difusa preferible", "Luz difusa: ninguno\nLuz dura: guiado por trazos",
         "ΔE00, sombreado\nresidual e IP"),
        ("Tiempo real / videojuego\n(solo apariencia)", "#8a8984", "Cualquiera", "Luz difusa: ninguno\nLuz dura: IA o trazos; filtro\nsolo corrigiendo exposición",
         "ΔE00 y sombreado;\nguardar máster sin tratar"),
        ("Máster de\narchivo", "#0b0b0b", "Difusa", "Ninguno",
         "Conservar textura sin\ntratar y metadatos"),
    ]
    filas = [("Captura", 21), ("De-lighting", 11), ("Qué comprobar", 1)]
    for fnom, y in filas:
        ax.text(0.5, y + 4, fnom.replace("Qué ", "Qué\n"), fontsize=7.5, color=INK2, va="center", weight="bold")
    for k, (t, c, cap, dl, chk) in enumerate(cols):
        x = 12 + k * 22
        ax.add_patch(FancyArrowPatch((50, 42), (x + 10, 37.5), arrowstyle="-|>", mutation_scale=8, color="#a9a8a2", lw=0.8,
                                     connectionstyle="arc3,rad=0"))
        ax.add_patch(FancyBboxPatch((x, 31.5), 20, 6, boxstyle="round,pad=0.3,rounding_size=1.2", fc=c, ec="none"))
        ax.text(x + 10, 34.5, t, ha="center", va="center", color="white", fontsize=7.2, weight="bold", linespacing=1.15)
        for (fnom, y), txt in zip(filas, (cap, dl, chk)):
            ax.add_patch(FancyBboxPatch((x, y + 0.5), 20, 7, boxstyle="round,pad=0.25,rounding_size=1", fc="#f3f2ef", ec="#d8d7d2", lw=0.6))
            ax.text(x + 10, y + 4, txt, ha="center", va="center", fontsize=6.8, color=INK, linespacing=1.2)
    guardar(fig, "fig12_guia_de_decision.png")


if __name__ == "__main__":
    fig_protocolo(); fig_objetos(); fig_rasgos(); fig_comparativa(); fig_luces(); fig_cascada()
    fig_limpio_fiel(); fig_ip_tipos(); fig_compromiso(); fig_invertidos(); fig_mecanismo_gen(); fig_guia()
