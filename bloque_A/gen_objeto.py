# -*- coding: utf-8 -*-
"""
Condición GEN_REC_1536 (condición generativa principal del estudio) para un objeto del Bloque A.
Mismo procedimiento que captura_virtual/gen/marigold_genrec.py: Marigold-IID-Lighting v1.1 (fp16, 4 pasos,
ensemble 5, semilla 2026) sobre la foto recortada a la caja del objeto (+10 %) con fondo gris medio,
processing_resolution 1536; el albedo se reinserta en un lienzo gris del tamaño de la foto.
Máscara del objeto: Diffuse Color > 0 del EXR de la misma vista.

Uso (con el entorno de ../captura_virtual/gen/entorno.ps1):  python gen_objeto.py <id> [<id> ...]
Salida: objetos/<id>/tratamientos/GEN/<ilum>/vista_###.jpg  y  tratamientos/GEN/registro_gen.json
"""
import json
import os
import sys

import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "captura_virtual", "gen"))
import marigold_gen as m  # noqa: E402
from marigold_genrec import GRIS, recorte  # noqa: E402

import OpenEXR  # noqa: E402

m.AJUSTES["processing_resolution"] = 1536


def diffuse_color(ruta_exr):
    f = OpenEXR.File(ruta_exr)
    parte = f.parts[[p.name() for p in f.parts].index("ViewLayer.Diffuse Color")]
    return np.asarray(parte.channels["ViewLayer.Diffuse Color"].pixels, dtype=np.float64)[..., :3]


def main():
    pipe = m.cargar()
    for oid in sys.argv[1:]:
        base = os.path.join(AQUI, "objetos", oid)
        dgen = os.path.join(base, "tratamientos", "GEN")
        tmp = os.path.join(dgen, "tmp.png")
        for ilum in m.ILUMINACIONES:
            dsal = os.path.join(dgen, ilum)
            os.makedirs(dsal, exist_ok=True)
            fotos = sorted(n for n in os.listdir(os.path.join(base, "captura", ilum, "fotos")) if n.endswith(".jpg"))
            for i, nombre in enumerate(fotos):
                destino = os.path.join(dsal, nombre)
                if os.path.isfile(destino):
                    continue
                obj = diffuse_color(os.path.join(base, "captura", ilum, "pases", nombre.replace(".jpg", ".exr"))).max(axis=2) > 0
                y0, y1, x0, x1 = recorte(obj)
                foto = np.asarray(Image.open(os.path.join(base, "captura", ilum, "fotos", nombre)).convert("RGB")).copy()
                foto[~obj] = GRIS
                Image.fromarray(foto[y0:y1, x0:x1]).save(tmp)
                alb = np.asarray(m.albedo(pipe, tmp))
                lienzo = np.full_like(foto, GRIS)
                lienzo[y0:y1, x0:x1] = alb
                Image.fromarray(lienzo).save(destino, quality=95)
                if (i + 1) % 24 == 0:
                    print(f"[GEN] {oid} {ilum} {i + 1}/{len(fotos)}", flush=True)
        if os.path.isfile(tmp):
            os.remove(tmp)
        json.dump({"condicion": "GEN_REC_1536", "modelo": m.MODELO, "ajustes": m.AJUSTES, "semilla": m.SEMILLA,
                   "recorte_margen": 0.10, "fondo_gris_srgb": GRIS,
                   "mascara": "Diffuse Color > 0 del EXR de la misma vista"},
                  open(os.path.join(dgen, "registro_gen.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print(f"[GEN] {oid} hecho", flush=True)


if __name__ == "__main__":
    main()
