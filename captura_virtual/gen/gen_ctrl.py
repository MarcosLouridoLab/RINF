# -*- coding: utf-8 -*-
"""
Control GEN_ctrl (no se texturiza): ¿el fallo de Marigold se debe al fondo uniforme/blanco?
Para las 6 vistas de prueba: máscara del objeto desde el EXR (Diffuse Color > 0), recorte a la
caja envolvente con un 10 % de margen y fondo gris medio (sRGB 128). Se aplica Marigold con los
mismos ajustes y se mide ΔE00 frente a Diffuse Color en los píxeles del objeto.
Salida: gen/prueba_ctrl/<ilum>/vista_###_{entrada,albedo}.jpg y gen/prueba_ctrl/validacion_ctrl.json
"""
import json
import os

import numpy as np
from PIL import Image

import marigold_gen as m

MARGEN = 0.10
GRIS = 128


def main():
    pipe = m.cargar()
    filas = []
    for ilum in m.ILUMINACIONES:
        dsal = os.path.join(m.AQUI, "prueba_ctrl", ilum)
        os.makedirs(dsal, exist_ok=True)
        for nombre in m.PRUEBA:
            dc = m.diffuse_color(ilum, nombre)
            obj = dc.max(axis=2) > 0
            ys, xs = np.nonzero(obj)
            h, w = obj.shape
            my, mx = int(MARGEN * (ys.max() - ys.min())), int(MARGEN * (xs.max() - xs.min()))
            y0, y1 = max(0, ys.min() - my), min(h, ys.max() + my + 1)
            x0, x1 = max(0, xs.min() - mx), min(w, xs.max() + mx + 1)
            foto = np.asarray(Image.open(os.path.join(m.CAPTURA, ilum, "fotos", nombre)).convert("RGB")).copy()
            foto[~obj] = GRIS
            entrada = Image.fromarray(foto[y0:y1, x0:x1])
            entrada.save(os.path.join(dsal, nombre.replace(".jpg", "_entrada.jpg")), quality=95)
            alb = m.albedo(pipe, os.path.join(dsal, nombre.replace(".jpg", "_entrada.jpg")))
            alb.save(os.path.join(dsal, nombre.replace(".jpg", "_albedo.jpg")), quality=95)
            o = obj[y0:y1, x0:x1]
            ref = m.srgb_a_lab(m.a_srgb(dc[y0:y1, x0:x1][o]))
            gen = np.asarray(alb, np.float64)[o] / 255
            de = m.ciede2000(ref, m.srgb_a_lab(gen))
            fila = {"iluminacion": ilum, "vista": nombre, "recorte": [int(x0), int(y0), int(x1), int(y1)],
                    "dE00_GENctrl_media": round(float(de.mean()), 2),
                    "dE00_GENctrl_mediana": round(float(np.median(de)), 2),
                    "L_ref": round(float(ref[:, 0].mean()), 1),
                    "L_gen": round(float(m.srgb_a_lab(gen)[:, 0].mean()), 1)}
            filas.append(fila)
            print(fila, flush=True)
    with open(os.path.join(m.AQUI, "prueba_ctrl", "validacion_ctrl.json"), "w", encoding="utf-8") as f:
        json.dump({"margen": MARGEN, "gris_srgb": GRIS, "filas": filas}, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
