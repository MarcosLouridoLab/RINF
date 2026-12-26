# -*- coding: utf-8 -*-
"""Sensibilidad del IP: contraste en L* (como ip_objeto.py) frente a contraste de Weber y log sobre luminancia lineal.
Uso (desde bloque_A/): python ip_weber.py  -> ../resultados/ip_weber_por_rasgo.csv; después, analisis/bootstrap_weber.py
Mismos rasgos, máscaras, anillos y umbral |C_GT| >= 2 L* que el análisis principal.
Weber: (Y_rasgo - Y_anillo) / Y_anillo, con Y = luminancia lineal (sRGB -> lineal, Rec. 709)."""
import csv, os
import cv2, numpy as np, pandas as pd
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
OBJ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "objetos")
CONDS=['SOMB','RAW','GENREC1536','SS','ATD']; ILUMS=['difusa','direccional','sol']
def Lstar(rgb8): return cv2.cvtColor(rgb8, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32) * 100 / 255
LUT = np.array([((i/255)/12.92 if i/255 <= 0.04045 else ((i/255+0.055)/1.055)**2.4) for i in range(256)], np.float32)
def Ylin(rgb8):
    l = LUT[rgb8]; return 0.2126*l[..., 0] + 0.7152*l[..., 1] + 0.0722*l[..., 2]
def ruta(base, cond, ilum, p, npz):
    r = os.path.join(base, "bake", ilum, p, f"textura_{cond}.png")
    if os.path.isfile(r): return r
    r = os.path.join(base, "tratamientos", cond, f"textura_{cond}_{ilum}{'' if npz == 1 else '_' + p}.png")
    return r if os.path.isfile(r) else None
rows = []
for oid in sorted(os.listdir(OBJ)):
    base = os.path.join(OBJ, oid)
    ras = [f for f in csv.DictReader(open(os.path.join(base, "rasgos", "rasgos_candidatos.csv"), encoding="utf-8"))
           if f["aceptado"].strip().lower() not in ("no", "n", "0") and f["tipo"] != "detalle"]
    piezas = sorted({f["pieza"] for f in ras})
    for p in piezas:
        et = np.asarray(Image.open(os.path.join(base, "rasgos", p, "rasgos_etiquetas.png")))
        an = np.asarray(Image.open(os.path.join(base, "rasgos", p, "anillos_etiquetas.png")))
        gt = np.asarray(Image.open(os.path.join(base, "bake", "gt", p, "textura_original.png")).convert("RGB"))
        Lg, Yg = Lstar(gt), Ylin(gt)
        for cond in CONDS:
            for ilum in ILUMS:
                rv = ruta(base, cond, ilum, p, len(piezas))
                if rv is None: continue
                var = np.asarray(Image.open(rv).convert("RGB")); Lv, Yv = Lstar(var), Ylin(var)
                for r in [r for r in ras if r["pieza"] == p]:
                    i = int(r["id"]); x, y, w, h = (int(r[k]) for k in ("x", "y", "w", "h"))
                    sl = (slice(max(0, y-20), y+h+20), slice(max(0, x-20), x+w+20)); m, a = et[sl] == i, an[sl] == i
                    cg = float(Lg[sl][m].mean() - Lg[sl][a].mean()); cv = float(Lv[sl][m].mean() - Lv[sl][a].mean())
                    yfg, yrg, yfv, yrv = (float(Yg[sl][m].mean()), float(Yg[sl][a].mean()), float(Yv[sl][m].mean()), float(Yv[sl][a].mean()))
                    wg, wv = (yfg-yrg)/max(yrg, 1e-4), (yfv-yrv)/max(yrv, 1e-4)
                    lg, lv = np.log(max(yfg, 1e-4)/max(yrg, 1e-4)), np.log(max(yfv, 1e-4)/max(yrv, 1e-4))
                    ok = abs(cg) >= 2
                    rows.append(dict(objeto=oid, condicion=cond, iluminacion=ilum, id=i, pieza=p, tipo=r["tipo"], C_GT=cg, C_var=cv,
                                     IP_L=cv/cg if ok else np.nan, IP_W=wv/wg if ok else np.nan, IP_log=lv/lg if ok else np.nan))
pd.DataFrame(rows).to_csv(os.path.join(os.path.dirname(OBJ), "..", "resultados", "ip_weber_por_rasgo.csv"), index=False)
