# -*- coding: utf-8 -*-
"""
Máscaras CANDIDATAS de rasgos sobre la textura GT (UV original, 4096²), para revisión visual.

Tipos (todos cromáticos; ver nota sobre relieve):
  trazo    Trazos finos oscuros del dibujo (contornos, pliegues, rostros): black-hat de la luma con
           elemento circular de 9 px -> estructuras oscuras de menos de ~8 téxeles de ancho.
  pigmento Manchas de cobalto de cierta superficie (rellenos azules): L* < 55 y b* < -12, apertura
           de 7 px; se quedan las componentes medianas.
  detalle  Parches de 96×96 téxeles con mucha energía de alta frecuencia (figuras, alfombra,
           celosías): energía DoG σ=1 local; se eligen los parches con más energía.
Anillo de contexto: corona de 4 a 16 téxeles alrededor del rasgo, dentro de los téxeles válidos y
fuera de la clase del rasgo (para trazo/pigmento: fuera de toda la máscara de esa clase).
Para "detalle" el anillo no aplica (la medida es la energía/correlación dentro del parche).

Selección: se reparte por la textura con una rejilla de 8×8 celdas (máx. 1 por celda y tipo) hasta
N_MAX por tipo, para que los rasgos cubran todo el jarrón y no se concentren.

Relieve: el mapa de normales del modelo es prácticamente plano (desviación ≤ 1,6°, solo ruido de
escaneo; porcelana vidriada), así que este objeto NO tiene rasgos geométricos (incisión/relieve).
Hay que cubrir H1 con otros objetos del Bloque A.

Salida (en rasgos/):
  rasgos_etiquetas.png  (16 bits: 0 = nada, id = rasgo)    anillos_etiquetas.png (16 bits)
  rasgos_candidatos.csv (id, tipo, área, caja, centro, contraste L* en GT)
  revision_rasgos.jpg   (vista general con contornos numerados)  revision_recortes.jpg (recortes)
"""
import csv
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
N_MAX = {"trazo": 40, "pigmento": 30, "detalle": 30}
COLORES = {"trazo": (255, 60, 60), "pigmento": (60, 220, 60), "detalle": (255, 200, 0)}
REJILLA = 8
PARCHE = 96


def srgb_a_lab_img(rgb8):
    lab = cv2.cvtColor(rgb8, cv2.COLOR_RGB2LAB).astype(np.float32)   # 8 bits: L*·255/100, a+128, b+128
    return lab[..., 0] * 100 / 255, lab[..., 1] - 128, lab[..., 2] - 128


PAD = 20  # margen del recorte local (> radio del anillo)


def componentes(binaria, area_min, area_max):
    """Devuelve, para cada componente válida, su máscara en un recorte local (y0, x0, máscara)."""
    n, lab, st, cen = cv2.connectedComponentsWithStats(binaria.astype(np.uint8), connectivity=8)
    tam = binaria.shape[0]
    out = []
    for i in range(1, n):
        if not area_min <= st[i, cv2.CC_STAT_AREA] <= area_max:
            continue
        x, y, w, h = st[i, :4]
        y0, x0 = max(0, y - PAD), max(0, x - PAD)
        y1, x1 = min(tam, y + h + PAD), min(tam, x + w + PAD)
        out.append(((y0, x0, lab[y0:y1, x0:x1] == i), st[i], cen[i]))
    return out


def repartir(cands, n_max, tam):
    """cands: lista de (mascara_bool_recorte o None, stats, centro, puntuación). Máx. 1 por celda."""
    celda = tam / REJILLA
    elegidos, usadas = [], set()
    for c in sorted(cands, key=lambda c: -c[3]):
        k = (int(c[2][1] // celda), int(c[2][0] // celda))
        if k in usadas:
            continue
        usadas.add(k)
        elegidos.append(c)
        if len(elegidos) >= n_max:
            break
    return elegidos


def main():
    gt = np.asarray(Image.open(os.path.join(CAPTURA, "bake", "textura_original.png")).convert("RGB"))
    valido = np.asarray(Image.open(os.path.join(CAPTURA, "difusa", "bake_uv_original", "mascara_bake.png"))) > 0
    valido = cv2.erode(valido.astype(np.uint8), np.ones((17, 17), np.uint8)) > 0
    tam = gt.shape[0]
    L, a, b = srgb_a_lab_img(gt)
    luma = cv2.cvtColor(gt, cv2.COLOR_RGB2GRAY).astype(np.float32)

    # Clases
    bh = cv2.morphologyEx(luma, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    clase_trazo = (bh > np.percentile(bh[valido], 92)) & valido
    clase_trazo = cv2.morphologyEx(clase_trazo.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
    clase_pig = (L < 55) & (b < -12) & valido
    clase_pig = cv2.morphologyEx(clase_pig.astype(np.uint8), cv2.MORPH_OPEN,
                                 cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0

    etiquetas = np.zeros((tam, tam), np.uint16)
    anillos = np.zeros((tam, tam), np.uint16)
    filas = []
    nid = 0

    def anillo(loc, clase):
        y0, x0, m = loc
        sl = (slice(y0, y0 + m.shape[0]), slice(x0, x0 + m.shape[1]))
        d4 = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0
        d16 = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (33, 33))) > 0
        return d16 & ~d4 & valido[sl] & ~clase[sl], sl

    for tipo, clase, amin, amax in [("trazo", clase_trazo, 150, 6000), ("pigmento", clase_pig, 3000, 60000)]:
        cands = []
        for loc, st, cen in componentes(clase, amin, amax):
            r, sl = anillo(loc, clase)
            if r.sum() < 200:
                continue
            m = loc[2]
            contraste = float(L[sl][m].mean() - L[sl][r].mean())
            cands.append(((m, r, sl), st, cen, abs(contraste), contraste))
        for (m, r, sl), st, cen, _, contraste in repartir(cands, N_MAX[tipo], tam):
            nid += 1
            et, an = etiquetas[sl], anillos[sl]
            et[m & (et == 0)] = nid
            an[r & (an == 0)] = nid
            filas.append({"id": nid, "tipo": tipo, "area_px": int(m.sum()), "anillo_px": int(r.sum()),
                          "x": int(st[0]), "y": int(st[1]), "w": int(st[2]), "h": int(st[3]),
                          "cx": round(float(cen[0]), 1), "cy": round(float(cen[1]), 1),
                          "contraste_L_GT": round(contraste, 2)})

    # Parches de detalle denso
    dog = cv2.GaussianBlur(luma, (0, 0), 1) - cv2.GaussianBlur(luma, (0, 0), 2)
    energia = cv2.boxFilter(dog * dog, -1, (PARCHE, PARCHE))
    cands = []
    for y in range(PARCHE // 2, tam - PARCHE // 2, PARCHE // 2):
        for x in range(PARCHE // 2, tam - PARCHE // 2, PARCHE // 2):
            y0, x0 = y - PARCHE // 2, x - PARCHE // 2
            if valido[y0:y0 + PARCHE, x0:x0 + PARCHE].mean() < 0.98:
                continue
            cands.append((None, (x0, y0, PARCHE, PARCHE), (x, y), float(energia[y, x])))
    for _, st, cen, e in repartir(cands, N_MAX["detalle"], tam):
        x0, y0 = st[0], st[1]
        if (etiquetas[y0:y0 + PARCHE, x0:x0 + PARCHE] > 0).mean() > 0.5:
            continue
        nid += 1
        zona = etiquetas[y0:y0 + PARCHE, x0:x0 + PARCHE]
        zona[zona == 0] = nid
        filas.append({"id": nid, "tipo": "detalle", "area_px": int((zona == nid).sum()), "anillo_px": 0,
                      "x": int(x0), "y": int(y0), "w": PARCHE, "h": PARCHE, "cx": float(cen[0]), "cy": float(cen[1]),
                      "contraste_L_GT": ""})

    Image.fromarray(etiquetas).save(os.path.join(AQUI, "rasgos_etiquetas.png"))
    Image.fromarray(anillos).save(os.path.join(AQUI, "anillos_etiquetas.png"))
    with open(os.path.join(AQUI, "rasgos_candidatos.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]) + ["aceptado", "comentario"])
        w.writeheader()
        for fila in filas:
            w.writerow({**fila, "aceptado": "", "comentario": ""})

    # Revisión: vista general
    escala = 0.5
    vista = Image.fromarray(gt).resize((int(tam * escala),) * 2, Image.LANCZOS)
    dib = ImageDraw.Draw(vista)
    tipos = {f["id"]: f["tipo"] for f in filas}
    for fila in filas:
        m = (etiquetas == fila["id"]).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cs:
            pts = [tuple((p[0] * escala).tolist()) for p in c]
            if len(pts) > 2:
                dib.line(pts + [pts[0]], fill=COLORES[fila["tipo"]], width=2)
        dib.text((fila["cx"] * escala + 6, fila["cy"] * escala - 6), str(fila["id"]), fill=COLORES[fila["tipo"]])
    y = 8
    for t, col in COLORES.items():
        dib.rectangle([8, y, 24, y + 12], fill=col)
        dib.text((30, y), f"{t} ({sum(1 for v in tipos.values() if v == t)})", fill=(255, 255, 255))
        y += 18
    vista.save(os.path.join(AQUI, "revision_rasgos.jpg"), quality=90)

    # Revisión: recortes (rasgo en color, anillo en cian), 10 por fila
    lado, cols = 200, 10
    hoja = Image.new("RGB", (lado * cols, lado * ((len(filas) + cols - 1) // cols)), (20, 20, 20))
    dh = ImageDraw.Draw(hoja)
    for i, fila in enumerate(filas):
        cx, cy = int(fila["cx"]), int(fila["cy"])
        r = max(64, int(max(fila["w"], fila["h"]) * 0.75))
        x0, y0, x1, y1 = max(0, cx - r), max(0, cy - r), min(tam, cx + r), min(tam, cy + r)
        rec = gt[y0:y1, x0:x1].copy()
        mr = etiquetas[y0:y1, x0:x1] == fila["id"]
        ma = anillos[y0:y1, x0:x1] == fila["id"]
        borde = mr & ~(cv2.erode(mr.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
        rec[borde] = COLORES[fila["tipo"]]
        rec[ma] = (0.6 * rec[ma] + 0.4 * np.array([0, 200, 255])).astype(np.uint8)
        im = Image.fromarray(rec).resize((lado, lado), Image.NEAREST)
        hoja.paste(im, ((i % cols) * lado, (i // cols) * lado))
        dh.text(((i % cols) * lado + 4, (i // cols) * lado + 4), f"{fila['id']} {fila['tipo']}", fill=(255, 255, 0))
    hoja.save(os.path.join(AQUI, "revision_recortes.jpg"), quality=90)
    print(f"{len(filas)} candidatos:", {t: sum(1 for f in filas if f["tipo"] == t) for t in COLORES})


if __name__ == "__main__":
    main()
