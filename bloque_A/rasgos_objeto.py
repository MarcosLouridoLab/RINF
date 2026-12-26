# -*- coding: utf-8 -*-
"""
Rasgos CANDIDATOS de un objeto del Bloque A sobre su textura GT (UV original), pieza a pieza.
Generaliza captura_virtual/rasgos/candidatos.py del piloto y añade rasgos geométricos (mapa de normales).

Tipos:
  relieve  (geométrico) Incisiones, relieve bajo, marcas estampadas: desviación de la normal del mapa de normales
           respecto a su versión suavizada (σ = 8 téxeles), percentil 95 en los téxeles válidos.
  trazo    (cromático) Trazos/líneas oscuras finas: black-hat de la luma (elemento circular 9 px), percentil 92.
  mancha   (cromático) Manchas de pigmento, pátina, suciedad o desgaste: ΔE (CIE76) entre el téxel y la mediana
           local (ventana 51 px) > 8, apertura 5 px.
  detalle  Parches de 96×96 téxeles con más energía de alta frecuencia (DoG σ = 1).
Anillo de contexto: corona de 4 a 16 téxeles fuera de la clase del rasgo, dentro de los téxeles válidos
(máscara de evaluación de RAW con luz difusa, erosionada 8 px).
Reparto: rejilla 8×8 por pieza, máx. 1 rasgo por celda y tipo; N por tipo y objeto repartido entre piezas.

Salida en objetos/<id>/rasgos/:
  <pieza>/rasgos_etiquetas.png, <pieza>/anillos_etiquetas.png (16 bits; id global del objeto)
  rasgos_candidatos.csv (id, pieza, tipo, área, caja, centro, contraste L* en GT, aceptado, comentario)
  revision_rasgos_<pieza>.jpg y revision_recortes.jpg
Uso: python rasgos_objeto.py <id> [<id> ...]
"""
import csv
import glob
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
N_OBJETO = {"relieve": 15, "trazo": 15, "mancha": 10, "detalle": 10}
COLORES = {"relieve": (60, 160, 255), "trazo": (255, 60, 60), "mancha": (60, 220, 60), "detalle": (255, 200, 0)}
AREAS = {"relieve": (150, 20000), "trazo": (100, 6000), "mancha": (1000, 60000)}
REJILLA, PARCHE, PAD = 8, 96, 20


def lab(rgb8):
    l = cv2.cvtColor(rgb8, cv2.COLOR_RGB2LAB).astype(np.float32)
    return np.stack([l[..., 0] * 100 / 255, l[..., 1] - 128, l[..., 2] - 128], -1)


def componentes(binaria, amin, amax):
    n, et, st, cen = cv2.connectedComponentsWithStats(binaria.astype(np.uint8), connectivity=8)
    h, w = binaria.shape
    out = []
    for i in range(1, n):
        if amin <= st[i, cv2.CC_STAT_AREA] <= amax:
            x, y, ww, hh = st[i, :4]
            y0, x0, y1, x1 = max(0, y - PAD), max(0, x - PAD), min(h, y + hh + PAD), min(w, x + ww + PAD)
            out.append(((slice(y0, y1), slice(x0, x1)), et[y0:y1, x0:x1] == i, st[i], cen[i]))
    return out


def repartir(cands, n_max, tam):
    celda = tam / REJILLA
    elegidos, usadas = [], set()
    for c in sorted(cands, key=lambda c: -c["puntuacion"]):
        k = (int(c["cen"][1] // celda), int(c["cen"][0] // celda))
        if k in usadas:
            continue
        usadas.add(k)
        elegidos.append(c)
        if len(elegidos) >= n_max:
            break
    return elegidos


def clases(gt, normal, valido):
    L = lab(gt)
    luma = cv2.cvtColor(gt, cv2.COLOR_RGB2GRAY).astype(np.float32)
    out = {}
    if normal is not None:
        n = normal.astype(np.float32) / 127.5 - 1
        dev = np.linalg.norm(n[..., :2] - cv2.GaussianBlur(n[..., :2], (0, 0), 8), axis=2)
        out["relieve"] = (dev > np.percentile(dev[valido], 95)) & valido
        out["relieve"] = cv2.morphologyEx(out["relieve"].astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
        out["_puntua_relieve"] = dev
    bh = cv2.morphologyEx(luma, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    out["trazo"] = (bh > np.percentile(bh[valido], 92)) & valido
    out["trazo"] = cv2.morphologyEx(out["trazo"].astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
    med = np.stack([cv2.medianBlur(np.clip(c * (255 / 100 if i == 0 else 1) + (0 if i == 0 else 128), 0, 255)
                                   .astype(np.uint8), 51).astype(np.float32) for i, c in enumerate(np.moveaxis(L, -1, 0))], -1)
    med[..., 0] *= 100 / 255
    med[..., 1:] -= 128
    de = np.linalg.norm(L - med, axis=2)
    out["mancha"] = cv2.morphologyEx(((de > 8) & valido).astype(np.uint8), cv2.MORPH_OPEN,
                                     cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
    out["_L"] = L[..., 0]
    out["_luma"] = luma
    return out


def procesar(oid):
    base = os.path.join(AQUI, "objetos", oid)
    piezas = sorted(os.path.basename(p) for p in glob.glob(os.path.join(base, "bake", "gt", "*")))
    drs = os.path.join(base, "rasgos")
    os.makedirs(drs, exist_ok=True)
    filas, nid, recortes = [], 0, []
    for p in piezas:
        gt = np.asarray(Image.open(os.path.join(base, "bake", "gt", p, "textura_original.png")).convert("RGB"))
        rn = os.path.join(base, "bake", "gt", p, "normal_GT.png")
        normal = np.asarray(Image.open(rn).convert("RGB")) if os.path.isfile(rn) else None
        if normal is not None and normal.shape != gt.shape:
            normal = cv2.resize(normal, gt.shape[1::-1], interpolation=cv2.INTER_AREA)
        valido = np.asarray(Image.open(os.path.join(base, "bake", "difusa", p, "mascara_bake.png"))) > 0
        valido = cv2.erode(valido.astype(np.uint8), np.ones((17, 17), np.uint8)) > 0
        tam = gt.shape[0]
        cl = clases(gt, normal, valido)
        et = np.zeros(gt.shape[:2], np.uint16)
        an = np.zeros(gt.shape[:2], np.uint16)
        cuota = {t: max(1, round(n / len(piezas))) for t, n in N_OBJETO.items()}
        for tipo in ("relieve", "trazo", "mancha"):
            if tipo not in cl:
                continue
            cands = []
            for sl, m, st, cen in componentes(cl[tipo], *AREAS[tipo]):
                d4 = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0
                d16 = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (33, 33))) > 0
                r = d16 & ~d4 & valido[sl] & ~cl[tipo][sl]
                if r.sum() < 200 or (et[sl][m] > 0).mean() > 0.3:
                    continue
                c = float(cl["_L"][sl][m].mean() - cl["_L"][sl][r].mean())
                punt = float(cl["_puntua_relieve"][sl][m].mean()) if tipo == "relieve" else abs(c)
                cands.append({"sl": sl, "m": m, "r": r, "st": st, "cen": cen, "puntuacion": punt, "contraste": c})
            for c in repartir(cands, cuota[tipo], tam):
                nid += 1
                e, a = et[c["sl"]], an[c["sl"]]
                e[c["m"] & (e == 0)] = nid
                a[c["r"] & (a == 0)] = nid
                filas.append({"id": nid, "pieza": p, "tipo": tipo, "area_px": int(c["m"].sum()), "anillo_px": int(c["r"].sum()),
                              "x": int(c["st"][0]), "y": int(c["st"][1]), "w": int(c["st"][2]), "h": int(c["st"][3]),
                              "cx": round(float(c["cen"][0]), 1), "cy": round(float(c["cen"][1]), 1),
                              "contraste_L_GT": round(c["contraste"], 2), "aceptado": "", "comentario": ""})
        dog = cv2.GaussianBlur(cl["_luma"], (0, 0), 1) - cv2.GaussianBlur(cl["_luma"], (0, 0), 2)
        energia = cv2.boxFilter(dog * dog, -1, (PARCHE, PARCHE))
        cands = []
        for y in range(PARCHE // 2, tam - PARCHE // 2, PARCHE // 2):
            for x in range(PARCHE // 2, gt.shape[1] - PARCHE // 2, PARCHE // 2):
                y0, x0 = y - PARCHE // 2, x - PARCHE // 2
                if valido[y0:y0 + PARCHE, x0:x0 + PARCHE].mean() >= 0.98:
                    cands.append({"cen": (x, y), "st": (x0, y0, PARCHE, PARCHE), "puntuacion": float(energia[y, x])})
        for c in repartir(cands, cuota["detalle"], tam):
            x0, y0 = c["st"][0], c["st"][1]
            z = et[y0:y0 + PARCHE, x0:x0 + PARCHE]
            if (z > 0).mean() > 0.5:
                continue
            nid += 1
            z[z == 0] = nid
            filas.append({"id": nid, "pieza": p, "tipo": "detalle", "area_px": int((z == nid).sum()), "anillo_px": 0,
                          "x": int(x0), "y": int(y0), "w": PARCHE, "h": PARCHE, "cx": float(c["cen"][0]), "cy": float(c["cen"][1]),
                          "contraste_L_GT": "", "aceptado": "", "comentario": ""})
        dp = os.path.join(drs, p)
        os.makedirs(dp, exist_ok=True)
        Image.fromarray(et).save(os.path.join(dp, "rasgos_etiquetas.png"))
        Image.fromarray(an).save(os.path.join(dp, "anillos_etiquetas.png"))
        # Revisión: vista general
        esc = 0.5
        vista = Image.fromarray(gt).resize((int(gt.shape[1] * esc), int(gt.shape[0] * esc)), Image.LANCZOS)
        dib = ImageDraw.Draw(vista)
        for f in [f for f in filas if f["pieza"] == p]:
            cs, _ = cv2.findContours((et == f["id"]).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in cs:
                pts = [tuple((q[0] * esc).tolist()) for q in c]
                if len(pts) > 2:
                    dib.line(pts + [pts[0]], fill=COLORES[f["tipo"]], width=2)
            dib.text((f["cx"] * esc + 6, f["cy"] * esc - 6), str(f["id"]), fill=COLORES[f["tipo"]])
        yy = 8
        for t, col in COLORES.items():
            dib.rectangle([8, yy, 24, yy + 12], fill=col)
            dib.text((30, yy), f"{t} ({sum(1 for f in filas if f['pieza'] == p and f['tipo'] == t)})", fill=(255, 255, 255))
            yy += 18
        vista.save(os.path.join(drs, f"revision_rasgos_{p}.jpg"), quality=90)
        for f in [f for f in filas if f["pieza"] == p]:
            cx, cy = int(f["cx"]), int(f["cy"])
            r = max(64, int(max(f["w"], f["h"]) * 0.75))
            y0, y1, x0, x1 = max(0, cy - r), min(gt.shape[0], cy + r), max(0, cx - r), min(gt.shape[1], cx + r)
            rec = gt[y0:y1, x0:x1].copy()
            mr, ma = et[y0:y1, x0:x1] == f["id"], an[y0:y1, x0:x1] == f["id"]
            borde = mr & ~(cv2.erode(mr.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
            rec[borde] = COLORES[f["tipo"]]
            rec[ma] = (0.6 * rec[ma] + 0.4 * np.array([0, 200, 255])).astype(np.uint8)
            recortes.append((f, Image.fromarray(rec).resize((200, 200), Image.NEAREST)))
    lado, cols = 200, 10
    hoja = Image.new("RGB", (lado * cols, lado * max(1, (len(recortes) + cols - 1) // cols)), (20, 20, 20))
    dh = ImageDraw.Draw(hoja)
    for i, (f, im) in enumerate(recortes):
        hoja.paste(im, ((i % cols) * lado, (i // cols) * lado))
        dh.text(((i % cols) * lado + 4, (i // cols) * lado + 4), f"{f['id']} {f['tipo']}", fill=(255, 255, 0))
    hoja.save(os.path.join(drs, "revision_recortes.jpg"), quality=90)
    with open(os.path.join(drs, "rasgos_candidatos.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print(f"[RASGOS] {oid}: {len(filas)} candidatos",
          {t: sum(1 for f in filas if f["tipo"] == t) for t in COLORES}, flush=True)


if __name__ == "__main__":
    for oid in sys.argv[1:]:
        procesar(oid)
