# -*- coding: utf-8 -*-
"""
Condición GEN_REC: Marigold sobre la foto recortada a la caja del objeto (+10 % de margen) con el
fondo sustituido por gris medio (sRGB 128); el albedo se reinserta en un lienzo gris de 3000×2000
en su posición original, así que pose y calibración de la foto siguen valiendo.
Máscara del objeto: Diffuse Color > 0 en el EXR de la misma vista (verdad de render; en una captura
real haría falta una máscara de segmentación; anotarlo como limitación).
Mismos ajustes y semilla que GEN (marigold_gen.py).
Salida: captura_virtual/<ilum>/fotos_genrec/vista_###.jpg (processing_resolution 768, como GEN)
        captura_virtual/<ilum>/fotos_genrec1536/vista_###.jpg con --res 1536 (condición GEN_REC_1536)
Uso: python marigold_genrec.py [--res N] [ilum ...]
"""
import os
import sys

import numpy as np
from PIL import Image

import marigold_gen as m

MARGEN = 0.10
GRIS = 128


def recorte(obj):
    ys, xs = np.nonzero(obj)
    h, w = obj.shape
    my, mx = int(MARGEN * (ys.max() - ys.min())), int(MARGEN * (xs.max() - xs.min()))
    return max(0, ys.min() - my), min(h, ys.max() + my + 1), max(0, xs.min() - mx), min(w, xs.max() + mx + 1)


def main():
    args = sys.argv[1:]
    sufijo = ""
    if "--res" in args:
        i = args.index("--res")
        res = int(args[i + 1])
        del args[i:i + 2]
        m.AJUSTES["processing_resolution"] = res
        sufijo = "" if res == 768 else str(res)
    pipe = m.cargar()
    tmp = os.path.join(m.AQUI, f"tmp_genrec{sufijo}.png")
    for ilum in args or m.ILUMINACIONES:
        dsal = os.path.join(m.CAPTURA, ilum, f"fotos_genrec{sufijo}")
        os.makedirs(dsal, exist_ok=True)
        fotos = sorted(n for n in os.listdir(os.path.join(m.CAPTURA, ilum, "fotos")) if n.endswith(".jpg"))
        for i, nombre in enumerate(fotos):
            destino = os.path.join(dsal, nombre)
            if os.path.isfile(destino):
                continue
            obj = m.diffuse_color(ilum, nombre).max(axis=2) > 0
            y0, y1, x0, x1 = recorte(obj)
            foto = np.asarray(Image.open(os.path.join(m.CAPTURA, ilum, "fotos", nombre)).convert("RGB")).copy()
            foto[~obj] = GRIS
            Image.fromarray(foto[y0:y1, x0:x1]).save(tmp)
            alb = np.asarray(m.albedo(pipe, tmp))
            lienzo = np.full_like(foto, GRIS)
            lienzo[y0:y1, x0:x1] = alb
            Image.fromarray(lienzo).save(destino, quality=95)
            print(f"[GENREC] {ilum} {i + 1}/{len(fotos)}", flush=True)
    if os.path.isfile(tmp):
        os.remove(tmp)


if __name__ == "__main__":
    main()
