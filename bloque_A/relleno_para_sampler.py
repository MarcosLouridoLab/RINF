# -*- coding: utf-8 -*-
"""
Variante alternativa para Substance Sampler cuando su filtro de IA (Delight) falla con
«no ha podido calcular el material»: rellena los huecos del atlas UV (téxeles negros, sin datos) por
empuje-tirón (pirámide de medias), para que la imagen parezca una foto continua.
Solo cambia los téxeles vacíos; los téxeles con datos quedan idénticos y la medición usa solo
los téxeles visibles (máscara de RAW), así que el relleno no entra en las medidas.

Uso: python relleno_para_sampler.py <ruta_textura_RAW.png> [...]
     -> <mismo nombre>_relleno.png en la misma carpeta
"""
import sys

import cv2
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def empuje_tiron(img, mask):
    """Rellena los píxeles con mask=False con la media de los niveles más gruesos de la pirámide."""
    if min(img.shape[:2]) <= 1 or mask.all():
        return img
    w = mask.astype(np.float32)[..., None]
    suma = cv2.resize(img * w, (img.shape[1] // 2, img.shape[0] // 2), interpolation=cv2.INTER_AREA)
    peso = cv2.resize(w[..., 0], (img.shape[1] // 2, img.shape[0] // 2), interpolation=cv2.INTER_AREA)[..., None]
    pequena = np.where(peso > 0, suma / np.maximum(peso, 1e-6), 0)
    pequena = empuje_tiron(pequena, peso[..., 0] > 0)
    grande = cv2.resize(pequena, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    return np.where(mask[..., None], img, grande)


for ruta in sys.argv[1:]:
    a = np.asarray(Image.open(ruta).convert("RGB")).astype(np.float32)
    datos = a.max(axis=2) >= 4
    r = empuje_tiron(a, datos)
    salida = ruta[:-4] + "_relleno.png"
    Image.fromarray(np.clip(np.round(r), 0, 255).astype(np.uint8)).save(salida)
    print(f"{salida}: téxeles con datos {100 * datos.mean():.1f} %")
