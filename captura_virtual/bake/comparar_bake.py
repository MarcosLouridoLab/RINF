# -*- coding: utf-8 -*-
"""
Escribe las texturas horneadas y las compara con la textura original (Image_0).

Entrada (de bake_textura.py):
  bake/textura_original.npy
  bake/uv_original.npy                  (triángulos UV del original, de exportar_uv.py)
  <ilum>/bake_uv_original/bake_m0.npy   (sin margen)
  <ilum>/bake_uv_original/bake_m16.npy  (con margen de 16 px)
Salida:
  <ilum>/bake_uv_original/textura_RAW.png      RGB 8 bits, valores sin conversión de color (sRGB)
  <ilum>/bake_uv_original/mascara_bake.png     téxeles válidos: dentro del UV original y con impacto del rayo
  bake/textura_original.png, bake/mascara_uv_original.png, bake/comparativa.jpg, bake/metricas_bake.csv
Métricas sobre los téxeles válidos (un téxel del UV sin impacto queda a negro exacto y se excluye): ΔE00 (CIEDE2000, D65, sRGB) y ΔL* = L*(bake) − L*(original).
"""
import csv
import os

import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
ILUMINACIONES = ["difusa", "direccional", "sol"]


def srgb_a_lab(rgb):
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def ciede2000(lab1, lab2):
    L1, a1, b1 = lab1.T
    L2, a2, b2 = lab2.T
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cm = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cm ** 7 / (Cm ** 7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp = L2 - L1
    dCp = C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(C1p * C2p == 0, 0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh) / 2)
    Lm = (L1 + L2) / 2
    Cmp = (C1p + C2p) / 2
    hs = h1p + h2p
    hm = np.where(C1p * C2p == 0, hs,
                  np.where(np.abs(h1p - h2p) <= 180, hs / 2, np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2)))
    T = (1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm))
         + 0.32 * np.cos(np.radians(3 * hm + 6)) - 0.20 * np.cos(np.radians(4 * hm - 63)))
    dtheta = 30 * np.exp(-(((hm - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cmp ** 7 / (Cmp ** 7 + 25.0 ** 7))
    Sl = 1 + 0.015 * (Lm - 50) ** 2 / np.sqrt(20 + (Lm - 50) ** 2)
    Sc = 1 + 0.045 * Cmp
    Sh = 1 + 0.015 * Cmp * T
    Rt = -np.sin(np.radians(2 * dtheta)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def mascara_uv(n):
    tris = np.load(os.path.join(AQUI, "uv_original.npy"))
    im = Image.new("L", (n, n), 0)
    dib = ImageDraw.Draw(im)
    for tri in tris:
        dib.polygon([(u * n, (1 - v) * n) for u, v in tri], fill=255)
    return np.asarray(im) > 0


def a_byte(x):
    return np.clip(np.round(x * 255), 0, 255).astype(np.uint8)


def main():
    orig = np.load(os.path.join(AQUI, "textura_original.npy"))[..., :3]
    orig8 = a_byte(orig)
    Image.fromarray(orig8).save(os.path.join(AQUI, "textura_original.png"))
    lab_o = srgb_a_lab(orig8.astype(np.float64) / 255)
    uv = mascara_uv(orig.shape[0])
    Image.fromarray((uv * 255).astype(np.uint8)).save(os.path.join(AQUI, "mascara_uv_original.png"))

    filas, paneles = [], [("original", orig8)]
    for ilum in ILUMINACIONES:
        d = os.path.join(CAPTURA, ilum, "bake_uv_original")
        m0 = np.load(os.path.join(d, "bake_m0.npy"))
        m16 = np.load(os.path.join(d, "bake_m16.npy"))
        impacto = m0[..., :3].max(axis=2) > 0
        mask = uv & impacto
        raw8 = a_byte(m16[..., :3])
        Image.fromarray(raw8).save(os.path.join(d, "textura_RAW.png"))
        Image.fromarray((mask * 255).astype(np.uint8)).save(os.path.join(d, "mascara_bake.png"))
        b8 = a_byte(m0[..., :3])[mask].astype(np.float64) / 255
        lab_b = srgb_a_lab(b8)
        lo = lab_o[mask]
        de = ciede2000(lo, lab_b)
        dL = lab_b[:, 0] - lo[:, 0]
        filas.append({
            "iluminacion": ilum,
            "texeles_validos": int(mask.sum()),
            "texeles_uv": int(uv.sum()),
            "sin_impacto_pct_uv": round(100 * float((uv & ~impacto).sum()) / uv.sum(), 2),
            "dE00_media": round(float(de.mean()), 2),
            "dE00_mediana": round(float(np.median(de)), 2),
            "dE00_p95": round(float(np.percentile(de, 95)), 2),
            "dL_media": round(float(dL.mean()), 2),
            "abs_dL_media": round(float(np.abs(dL).mean()), 2),
            "L_original_media": round(float(lo[:, 0].mean()), 2),
            "L_bake_media": round(float(lab_b[:, 0].mean()), 2),
        })
        vis = raw8.copy()
        vis[~mask] = (vis[~mask] * 0.35).astype(np.uint8)   # oscurece lo que es solo margen/no cubierto
        paneles.append((ilum, vis))
        print(filas[-1])

    with open(os.path.join(AQUI, "metricas_bake.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

    lado = 1024
    comp = Image.new("RGB", (lado * len(paneles), lado + 40), (30, 30, 30))
    dib = ImageDraw.Draw(comp)
    for i, (nombre, arr) in enumerate(paneles):
        comp.paste(Image.fromarray(arr).resize((lado, lado), Image.LANCZOS), (i * lado, 40))
        extra = "" if nombre == "original" else f"  ΔE00 medio {filas[i - 1]['dE00_media']}  ΔL* {filas[i - 1]['dL_media']}"
        dib.text((i * lado + 12, 12), nombre + extra, fill=(255, 255, 255))
    comp.save(os.path.join(AQUI, "comparativa.jpg"), quality=92)


if __name__ == "__main__":
    main()
