# -*- coding: utf-8 -*-
"""
Índice de preservación (IP) por rasgo para un objeto del Bloque A (generaliza captura_virtual/rasgos/ip.py a
varias piezas y añade el tipo «relieve»).

Uso: python ip_objeto.py <id> COND [COND ...]     (usa los rasgos con aceptado != "no")
  - relieve / trazo / mancha: C = L*(rasgo) − L*(anillo). IP = C_variante / C_GT si |C_GT| ≥ 2 L*
    (si el rasgo apenas tiene contraste en la GT, el IP no se define y queda C_var como «contraste añadido»).
  - detalle: IP = correlación de la banda DoG σ=1 de la luma variante vs GT en el parche; energia_rel = razón de energía.
Salida: objetos/<id>/medidas/ip_por_rasgo_<conds>.csv y ip_resumen_<conds>.csv (mediana e IQR por condición,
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
ILUMINACIONES = ["difusa", "direccional", "sol"]
TIPOS = ["relieve", "trazo", "mancha", "detalle"]
UMBRAL_C_GT = 2.0


def L(rgb8):
    return cv2.cvtColor(rgb8, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32) * 100 / 255


def banda(rgb8):
    y = cv2.cvtColor(rgb8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    return cv2.GaussianBlur(y, (0, 0), 1) - cv2.GaussianBlur(y, (0, 0), 2)


def ruta(base, cond, ilum, p, n_piezas):
    r = os.path.join(base, "bake", ilum, p, f"textura_{cond}.png")
    if os.path.isfile(r):
        return r
    r = os.path.join(base, "tratamientos", cond, f"textura_{cond}_{ilum}{'' if n_piezas == 1 else '_' + p}.png")
    return r if os.path.isfile(r) else None


def main():
    oid, conds = sys.argv[1], sys.argv[2:]
    base = os.path.join(AQUI, "objetos", oid)
    rasgos = [f for f in csv.DictReader(open(os.path.join(base, "rasgos", "rasgos_candidatos.csv"), encoding="utf-8"))
              if f["aceptado"].strip().lower() not in ("no", "n", "0")]
    piezas = sorted({f["pieza"] for f in rasgos})
    filas = []
    for p in piezas:
        et = np.asarray(Image.open(os.path.join(base, "rasgos", p, "rasgos_etiquetas.png")))
        an = np.asarray(Image.open(os.path.join(base, "rasgos", p, "anillos_etiquetas.png")))
        gt = np.asarray(Image.open(os.path.join(base, "bake", "gt", p, "textura_original.png")).convert("RGB"))
        Lg, Bg = L(gt), banda(gt)
        for cond in conds:
            for ilum in ILUMINACIONES:
                rv = ruta(base, cond, ilum, p, len(piezas))
                if rv is None:
                    continue
                var = np.asarray(Image.open(rv).convert("RGB"))
                Lv, Bv = L(var), banda(var)
                for r in [r for r in rasgos if r["pieza"] == p]:
                    i = int(r["id"])
                    x, y, w, h = (int(r[k]) for k in ("x", "y", "w", "h"))
                    sl = (slice(max(0, y - 20), y + h + 20), slice(max(0, x - 20), x + w + 20))
                    m, a = et[sl] == i, an[sl] == i
                    fila = {"objeto": oid, "condicion": cond, "iluminacion": ilum, "id": i, "pieza": p, "tipo": r["tipo"]}
                    if r["tipo"] == "detalle":
                        g, v = Bg[sl][m].astype(np.float64), Bv[sl][m].astype(np.float64)
                        gc, vc = g - g.mean(), v - v.mean()
                        fila["IP"] = round(float((gc * vc).sum() / np.sqrt((gc ** 2).sum() * (vc ** 2).sum())), 3)
                        fila["energia_rel"] = round(float((v ** 2).sum() / (g ** 2).sum()), 3)
                    else:
                        cg = float(Lg[sl][m].mean() - Lg[sl][a].mean())
                        cv = float(Lv[sl][m].mean() - Lv[sl][a].mean())
                        fila.update({"C_GT": round(cg, 2), "C_var": round(cv, 2),
                                     "IP": round(cv / cg, 3) if abs(cg) >= UMBRAL_C_GT else ""})
                    filas.append(fila)
    suf = "_".join(conds)
    os.makedirs(os.path.join(base, "medidas"), exist_ok=True)
    campos = ["objeto", "condicion", "iluminacion", "id", "pieza", "tipo", "IP", "C_GT", "C_var", "energia_rel"]
    with open(os.path.join(base, "medidas", f"ip_por_rasgo_{suf}.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    resumen = []
    for cond in conds:
        for ilum in ILUMINACIONES:
            for tipo in TIPOS:
                sel = [f for f in filas if f["condicion"] == cond and f["iluminacion"] == ilum and f["tipo"] == tipo]
                v = np.array([f["IP"] for f in sel if f["IP"] != ""], float)
                if not sel:
                    continue
                fila = {"objeto": oid, "condicion": cond, "iluminacion": ilum, "tipo": tipo, "n_rasgos": len(sel), "n_IP": len(v)}
                if len(v):
                    q1, med, q3 = np.percentile(v, [25, 50, 75])
                    fila.update({"IP_mediana": round(med, 3), "IP_q1": round(q1, 3), "IP_q3": round(q3, 3)})
                resumen.append(fila)
    with open(os.path.join(base, "medidas", f"ip_resumen_{suf}.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["objeto", "condicion", "iluminacion", "tipo", "n_rasgos", "n_IP",
                                           "IP_mediana", "IP_q1", "IP_q3"])
        w.writeheader()
        w.writerows(resumen)
    for r in resumen:
        print(r)


if __name__ == "__main__":
    main()
