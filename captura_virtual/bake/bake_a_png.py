# -*- coding: utf-8 -*-
"""
Convierte los .npy de bake_textura.py (condiciones distintas de RAW) en PNG y borra los .npy.

Uso: python bake_a_png.py <COND> [ilum ...]
  <ilum>/bake_uv_original/bake_<COND>_m16.npy -> textura_<COND>.png (RGB 8 bits, sin conversión)
  <ilum>/bake_uv_original/bake_<COND>_m0.npy  -> mascara_<COND>.png (UV original & impacto del rayo)
"""
import os
import sys

import numpy as np
from PIL import Image

from comparar_bake import a_byte, mascara_uv

AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)

cond = sys.argv[1]
uv = mascara_uv(4096)
for ilum in sys.argv[2:] or ["difusa", "direccional", "sol"]:
    d = os.path.join(CAPTURA, ilum, "bake_uv_original")
    m0 = np.load(os.path.join(d, f"bake_{cond}_m0.npy"))
    m16 = np.load(os.path.join(d, f"bake_{cond}_m16.npy"))
    mask = uv & (m0[..., :3].max(axis=2) > 0)
    Image.fromarray(a_byte(m16[..., :3])).save(os.path.join(d, f"textura_{cond}.png"))
    Image.fromarray((mask * 255).astype(np.uint8)).save(os.path.join(d, f"mascara_{cond}.png"))
    print(f"{ilum}/{cond}: válidos {mask.sum()} ({100 * mask.sum() / uv.sum():.2f} % del UV)")
    for m in ("m0", "m16"):
        os.remove(os.path.join(d, f"bake_{cond}_{m}.npy"))
