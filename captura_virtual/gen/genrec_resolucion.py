# -*- coding: utf-8 -*-
"""
Prueba: ¿la pérdida de detalle de GEN_REC se debe a procesar a 768 px?
Mismas 6 vistas que gen_ctrl.py (recorte + fondo gris), mismos ajustes y semilla, variando
processing_resolution: 768 (actual), 1536 y 0 (resolución nativa del recorte, ≈ 1850 px de lado mayor).
Medidas frente a Diffuse Color del EXR, en los píxeles del objeto (erosionados 8 px para el detalle):
  ΔE00 medio; HF_ratio_s1/s2 y HF_corr_s1/s2 (bandas DoG σ=1,2 sobre la luma, como en bake/medidas.py).
Además, la foto original (sin tratar) como referencia de detalle alcanzable.
Salida: gen/prueba_resolucion/resultados.json y las imágenes de albedo.
"""
import json
import os
import time

import cv2
import numpy as np
import torch
from PIL import Image

import marigold_gen as m
from gen_ctrl import GRIS, MARGEN  # noqa: F401  (mismos parámetros de recorte)
from marigold_genrec import recorte

RESOLUCIONES = [768, 1536, 0]


def bandas(a, b, mk):
    out = {}
    for s in (1, 2):
        ba = cv2.GaussianBlur(a, (0, 0), s) - cv2.GaussianBlur(a, (0, 0), 2 * s)
        bb = cv2.GaussianBlur(b, (0, 0), s) - cv2.GaussianBlur(b, (0, 0), 2 * s)
        x, y = ba[mk].astype(np.float64), bb[mk].astype(np.float64)
        out[f"HF_ratio_s{s}"] = round(float((y ** 2).sum() / (x ** 2).sum()), 3)
        xc, yc = x - x.mean(), y - y.mean()
        out[f"HF_corr_s{s}"] = round(float((xc * yc).sum() / np.sqrt((xc ** 2).sum() * (yc ** 2).sum())), 3)
    return out


def luma(x):
    return (x @ np.array([0.299, 0.587, 0.114])).astype(np.float32)


def main():
    pipe = m.cargar()
    dsal = os.path.join(m.AQUI, "prueba_resolucion")
    os.makedirs(dsal, exist_ok=True)
    tmp = os.path.join(dsal, "tmp.png")
    filas = []
    for ilum in m.ILUMINACIONES:
        for nombre in m.PRUEBA:
            dc = m.diffuse_color(ilum, nombre)
            obj = dc.max(axis=2) > 0
            y0, y1, x0, x1 = recorte(obj)
            foto = np.asarray(Image.open(os.path.join(m.CAPTURA, ilum, "fotos", nombre)).convert("RGB")).copy()
            o = obj[y0:y1, x0:x1]
            mk = cv2.erode(o.astype(np.uint8), np.ones((17, 17), np.uint8)) > 0
            ref = m.a_srgb(dc[y0:y1, x0:x1])
            lab_ref = m.srgb_a_lab(ref[o])
            f_rec = foto[y0:y1, x0:x1].astype(np.float64) / 255
            fila_foto = {"iluminacion": ilum, "vista": nombre, "resolucion": "foto"}
            fila_foto["dE00_media"] = round(float(m.ciede2000(lab_ref, m.srgb_a_lab(f_rec[o])).mean()), 2)
            fila_foto.update(bandas(luma(ref), luma(f_rec), mk))
            filas.append(fila_foto)
            print(fila_foto, flush=True)
            entrada = foto.copy()
            entrada[~obj] = GRIS
            Image.fromarray(entrada[y0:y1, x0:x1]).save(tmp)
            for res in RESOLUCIONES:
                m.AJUSTES["processing_resolution"] = res
                torch.cuda.reset_peak_memory_stats()
                t = time.time()
                alb = m.albedo(pipe, tmp)
                seg = time.time() - t
                alb.save(os.path.join(dsal, f"{ilum}_{nombre[:-4]}_r{res}.jpg"), quality=95)
                a = np.asarray(alb, np.float64) / 255
                fila = {"iluminacion": ilum, "vista": nombre, "resolucion": res,
                        "dE00_media": round(float(m.ciede2000(lab_ref, m.srgb_a_lab(a[o])).mean()), 2),
                        "segundos": round(seg, 1),
                        "vram_pico_GB": round(torch.cuda.max_memory_allocated() / 1e9, 1)}
                fila.update(bandas(luma(ref), luma(a), mk))
                filas.append(fila)
                print(fila, flush=True)
    os.remove(tmp)
    with open(os.path.join(dsal, "resultados.json"), "w", encoding="utf-8") as f:
        json.dump({"ajustes_base": {k: v for k, v in m.AJUSTES.items() if k != "processing_resolution"},
                   "semilla": m.SEMILLA, "filas": filas}, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
