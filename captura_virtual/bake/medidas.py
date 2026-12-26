# -*- coding: utf-8 -*-
"""
Medidas de una textura en el UV original frente a la verdad (GT = Image_0) y al sombreado exacto.

Uso: python medidas.py [COND ...]      (por defecto: RAW; p. ej. RAW GEN SS ATD MAN)
Busca, para cada iluminación, <ilum>/bake_uv_original/textura_<COND>.png
(o tratamientos_manuales/textura_<COND>_<ilum>.png para las condiciones hechas a mano).

Máscara de evaluación: téxeles del UV original con impacto del bake (<ilum>/bake_uv_original/mascara_bake.png).

Medidas (sobre los téxeles válidos):
- ΔE00 (CIEDE2000, sRGB -> Lab D65) y ΔL* = L*(variante) - L*(GT), en dos versiones:
    * sin normalizar;
    * normalizada: ganancia global g (escalar, en RGB lineal, mínimos cuadrados g = Σ o·b / Σ b·b)
      aplicada a la variante antes de medir, para separar la exposición del resto del error.
- Sombra residual (SR): correlación de Pearson entre log(Y_variante / Y_GT) y log(S), con S la
  luminancia del sombreado exacto horneado (sombreado_GT.exr) e Y en lineal. 0 = sin sombra
  residual; 1 = el cociente sigue al sombreado. También r(Y_variante, S) tal cual (definición
  del protocolo v0.2) y r(Y_GT, S) como línea base (correlación casual albedo-sombreado).
- Detalle sin máscaras (función detalle): HF_ratio / HF_corr por banda DoG y SSIM local; y las mismas
  relativas a RAW (columnas *_vsRAW), porque RAW es el techo de detalle alcanzable con las fotos.
Salida: bake/metricas_<COND...>.csv (una fila por condición e iluminación).
"""
import csv
import os
import sys

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from comparar_bake import ciede2000, srgb_a_lab  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
ILUMINACIONES = ["difusa", "direccional", "sol"]
W_Y = np.array([0.2126, 0.7152, 0.0722])


def a_lineal(s):
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def a_srgb(l):
    l = np.clip(l, 0, 1)
    return np.where(l <= 0.0031308, 12.92 * l, 1.055 * l ** (1 / 2.4) - 0.055)


def leer_rgb(ruta):
    return np.asarray(Image.open(ruta).convert("RGB")).astype(np.float64) / 255


def ruta_variante(cond, ilum):
    for r in (os.path.join(CAPTURA, ilum, "bake_uv_original", f"textura_{cond}.png"),
              os.path.join(CAPTURA, "tratamientos_manuales", f"textura_{cond}_{ilum}.png")):
        if os.path.isfile(r):
            return r
    return None


def resumen_color(lab_o, rgb_v):
    lab_v = srgb_a_lab(rgb_v)
    de = ciede2000(lab_o, lab_v)
    dL = lab_v[:, 0] - lab_o[:, 0]
    return {"dE00_media": de.mean(), "dE00_mediana": np.median(de), "dE00_p95": np.percentile(de, 95),
            "dL_media": dL.mean(), "abs_dL_media": np.abs(dL).mean()}


def pearson(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum()))


def detalle(gt, var, mask):
    """Preservación de detalle sin máscaras de rasgos, sobre la luma sRGB (0-1).
    - Bandas DoG G(σ) − G(2σ) con σ = 1, 2, 4 téxeles (≈ detalle de 2-4, 4-8 y 8-16 px):
        HF_ratio_σ = Σ banda_var² / Σ banda_GT²   (1 = misma energía; <1 detalle perdido; >1 añadido)
        HF_corr_σ  = correlación banda_var vs banda_GT (¿el detalle presente es el de la GT?)
    - SSIM local (ventana gaussiana σ = 1,5, constantes estándar) promediado.
    Se evalúa en la máscara erosionada 8 px para que los bordes de isla UV no cuenten."""
    luma = lambda x: (x @ np.array([0.299, 0.587, 0.114])).astype(np.float32)
    a, b = luma(gt), luma(var)
    m = cv2.erode(mask.astype(np.uint8), np.ones((17, 17), np.uint8)) > 0
    out = {}
    for s in (1, 2, 4):
        ba = cv2.GaussianBlur(a, (0, 0), s) - cv2.GaussianBlur(a, (0, 0), 2 * s)
        bb = cv2.GaussianBlur(b, (0, 0), s) - cv2.GaussianBlur(b, (0, 0), 2 * s)
        out[f"HF_ratio_s{s}"] = round(float((bb[m].astype(np.float64) ** 2).sum() / (ba[m].astype(np.float64) ** 2).sum()), 3)
        out[f"HF_corr_s{s}"] = round(pearson(ba[m].astype(np.float64), bb[m].astype(np.float64)), 3)
    g = lambda x: cv2.GaussianBlur(x, (0, 0), 1.5)
    C1, C2 = 0.01 ** 2, 0.03 ** 2
    ma, mb = g(a), g(b)
    va, vb, cab = g(a * a) - ma * ma, g(b * b) - mb * mb, g(a * b) - ma * mb
    ssim = ((2 * ma * mb + C1) * (2 * cab + C2)) / ((ma ** 2 + mb ** 2 + C1) * (va + vb + C2))
    out["SSIM_media"] = round(float(ssim[m].mean()), 3)
    out["texeles_detalle"] = int(m.sum())
    return out


def main():
    conds = sys.argv[1:] or ["RAW"]
    gt = leer_rgb(os.path.join(AQUI, "textura_original.png"))
    filas = []
    for cond in conds:
        for ilum in ILUMINACIONES:
            rv = ruta_variante(cond, ilum)
            if rv is None:
                print(f"[--] falta {cond}/{ilum}")
                continue
            d = os.path.join(CAPTURA, ilum, "bake_uv_original")
            mask = np.asarray(Image.open(os.path.join(d, "mascara_bake.png"))) > 0
            var = leer_rgb(rv)
            sh = cv2.imread(os.path.join(d, "sombreado_GT.exr"), cv2.IMREAD_UNCHANGED)[..., :3][..., ::-1]
            o, v = gt[mask], var[mask]
            lab_o = srgb_a_lab(o)
            ol, vl = a_lineal(o), a_lineal(v)
            g = float((ol * vl).sum() / (vl * vl).sum())
            sin = resumen_color(lab_o, v)
            nor = resumen_color(lab_o, a_srgb(g * vl))
            S = (sh[mask].astype(np.float64) @ W_Y)
            Yo, Yv = ol @ W_Y, vl @ W_Y
            ok = (S > 1e-4) & (Yo > 1e-4) & (Yv > 1e-4)
            fila = {"condicion": cond, "iluminacion": ilum, "texeles": int(mask.sum()),
                    "ganancia_lineal": round(g, 4)}
            fila.update({k: round(float(x), 2) for k, x in sin.items()})
            fila.update({k + "_norm": round(float(x), 2) for k, x in nor.items()})
            fila.update({
                "SR_log_cociente": round(pearson(np.log(Yv[ok] / Yo[ok]), np.log(S[ok])), 3),
                "r_Yvar_S": round(pearson(Yv[ok], S[ok]), 3),
                "r_YGT_S_base": round(pearson(Yo[ok], S[ok]), 3),
                "S_cv": round(float(S[ok].std() / S[ok].mean()), 3),
            })
            fila.update(detalle(gt, var, mask))
            filas.append(fila)
            print(fila)
    # Detalle relativo a RAW (techo alcanzable con estas fotos): variante / RAW de la misma iluminación.
    raw = {f["iluminacion"]: f for f in filas if f["condicion"] == "RAW"}
    for f in filas:
        r = raw.get(f["iluminacion"])
        for k in ("HF_ratio_s1", "HF_corr_s1", "HF_ratio_s2", "HF_corr_s2", "HF_ratio_s4", "HF_corr_s4", "SSIM_media"):
            f[k + "_vsRAW"] = round(f[k] / r[k], 3) if r and r[k] else ""
    if filas:
        salida = os.path.join(AQUI, f"metricas_{'_'.join(conds)}.csv")
        with open(salida, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0]))
            w.writeheader()
            w.writerows(filas)
        print(salida)


if __name__ == "__main__":
    main()
