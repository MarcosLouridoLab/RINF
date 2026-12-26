# -*- coding: utf-8 -*-
"""
Índice de preservación (IP) por rasgo, con las máscaras de rasgos_etiquetas.png / anillos_etiquetas.png.

Uso: python ip.py RAW GEN GENREC ...     (usa solo los rasgos con aceptado != "no" en rasgos_candidatos.csv)
- trazo / pigmento: contraste C = L*(rasgo) − L*(anillo) (medias). IP = C_variante / C_GT.
  IP ≈ 1 conserva; < 1 atenúa; ≈ 0 borra; < 0 invierte.
- detalle (parches): IP = correlación de la banda DoG σ=1 de la luma variante vs GT en el parche,
  y además la razón de energía de esa banda.
Salida: rasgos/ip_por_rasgo_<conds>.csv y rasgos/ip_resumen_<conds>.csv (mediana e IQR por condición,
iluminación y tipo).
"""
import csv
import os
import sys

import cv2
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
ILUMINACIONES = ["difusa", "direccional", "sol"]


def lab_L(rgb8):
    return cv2.cvtColor(rgb8, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32) * 100 / 255


def banda(rgb8):
    y = cv2.cvtColor(rgb8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    return cv2.GaussianBlur(y, (0, 0), 1) - cv2.GaussianBlur(y, (0, 0), 2)


def main():
    conds = sys.argv[1:] or ["RAW"]
    rasgos = [f for f in csv.DictReader(open(os.path.join(AQUI, "rasgos_candidatos.csv"), encoding="utf-8"))
              if f["aceptado"].strip().lower() not in ("no", "n", "0")]
    et = np.asarray(Image.open(os.path.join(AQUI, "rasgos_etiquetas.png")))
    an = np.asarray(Image.open(os.path.join(AQUI, "anillos_etiquetas.png")))
    gt = np.asarray(Image.open(os.path.join(CAPTURA, "bake", "textura_original.png")).convert("RGB"))
    Lg, Bg = lab_L(gt), banda(gt)
    filas = []
    for cond in conds:
        for ilum in ILUMINACIONES:
            ruta = os.path.join(CAPTURA, ilum, "bake_uv_original", f"textura_{cond}.png")
            if not os.path.isfile(ruta):
                ruta = os.path.join(CAPTURA, "tratamientos_manuales", f"textura_{cond}_{ilum}.png")
            if not os.path.isfile(ruta):
                continue
            var = np.asarray(Image.open(ruta).convert("RGB"))
            Lv, Bv = lab_L(var), banda(var)
            for r in rasgos:
                i = int(r["id"])
                x, y, w, h = (int(r[k]) for k in ("x", "y", "w", "h"))
                sl = (slice(max(0, y - 20), y + h + 20), slice(max(0, x - 20), x + w + 20))
                m, a = et[sl] == i, an[sl] == i
                fila = {"condicion": cond, "iluminacion": ilum, "id": i, "tipo": r["tipo"]}
                if r["tipo"] == "detalle":
                    g, v = Bg[sl][m].astype(np.float64), Bv[sl][m].astype(np.float64)
                    gc, vc = g - g.mean(), v - v.mean()
                    fila["IP"] = round(float((gc * vc).sum() / np.sqrt((gc ** 2).sum() * (vc ** 2).sum())), 3)
                    fila["energia_rel"] = round(float((v ** 2).sum() / (g ** 2).sum()), 3)
                else:
                    cg = float(Lg[sl][m].mean() - Lg[sl][a].mean())
                    cv = float(Lv[sl][m].mean() - Lv[sl][a].mean())
                    fila.update({"C_GT": round(cg, 2), "C_var": round(cv, 2), "IP": round(cv / cg, 3) if abs(cg) > 1e-6 else ""})
                filas.append(fila)
    sufijo = "_".join(conds)
    campos = ["condicion", "iluminacion", "id", "tipo", "IP", "C_GT", "C_var", "energia_rel"]
    with open(os.path.join(AQUI, f"ip_por_rasgo_{sufijo}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    resumen = []
    for cond in conds:
        for ilum in ILUMINACIONES:
            for tipo in ("trazo", "pigmento", "detalle"):
                v = np.array([f["IP"] for f in filas if f["condicion"] == cond and f["iluminacion"] == ilum
                              and f["tipo"] == tipo and f["IP"] != ""], float)
                if len(v):
                    q1, med, q3 = np.percentile(v, [25, 50, 75])
                    resumen.append({"condicion": cond, "iluminacion": ilum, "tipo": tipo, "n": len(v),
                                    "IP_mediana": round(med, 3), "IP_q1": round(q1, 3), "IP_q3": round(q3, 3)})
    with open(os.path.join(AQUI, f"ip_resumen_{sufijo}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(resumen[0]))
        w.writeheader()
        w.writerows(resumen)
    for r in resumen:
        print(r)


if __name__ == "__main__":
    main()
