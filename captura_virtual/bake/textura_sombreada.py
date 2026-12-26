# -*- coding: utf-8 -*-
"""
Condición de referencia SOMB: la textura GT multiplicada por el sombreado exacto de cada iluminación,
sin reconstrucción. Sirve para separar, en el IP de RAW, el enmascaramiento por la sombra horneada
(que ya tiene SOMB) de la pérdida debida a la fotogrametría (resolución, mezcla de vistas, etc.).

  SOMB_lin = g · GT_lin · S,   S = sombreado_GT.exr (difuso directo + indirecto, lineal)
  g: ganancia global (mínimos cuadrados en RGB lineal) que iguala SOMB a RAW en los téxeles válidos,
     es decir, la misma «exposición» que tuvo la captura.
Salida: <ilum>/bake_uv_original/textura_SOMB.png (sRGB, 8 bits). Solo el difuso: sin brillos especulares.
"""
import os

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from medidas import a_lineal, a_srgb  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)

gt = a_lineal(np.asarray(Image.open(os.path.join(AQUI, "textura_original.png")).convert("RGB")).astype(np.float32) / 255)
for ilum in ["difusa", "direccional", "sol"]:
    d = os.path.join(CAPTURA, ilum, "bake_uv_original")
    S = cv2.imread(os.path.join(d, "sombreado_GT.exr"), cv2.IMREAD_UNCHANGED)[..., :3][..., ::-1].astype(np.float32)
    mask = np.asarray(Image.open(os.path.join(d, "mascara_bake.png"))) > 0
    raw = a_lineal(np.asarray(Image.open(os.path.join(d, "textura_RAW.png")).convert("RGB")).astype(np.float32) / 255)
    somb = gt * S
    g = float((raw[mask] * somb[mask]).sum() / (somb[mask] ** 2).sum())
    out = (a_srgb(g * somb) * 255).round().astype(np.uint8)
    Image.fromarray(out).save(os.path.join(d, "textura_SOMB.png"))
    print(f"{ilum}: ganancia {g:.3f}")
