# -*- coding: utf-8 -*-
"""
Post-proceso y medidas de un objeto del Bloque A (generaliza captura_virtual/bake/{bake_a_png,
textura_sombreada,medidas}.py del piloto a objetos con varias piezas).

Uso: python medir_objeto.py <id> [COND ...]      (por defecto RAW)
  1. bake/<ilum>/<pieza>/bake[_<COND>]_m{0,16}.npy -> textura_<COND>.png (margen 16) y mascara_<COND>.png
     (UV original ∩ impacto del rayo, margen 0); borra los .npy. La máscara de RAW es la de evaluación (mascara_bake.png).
  2. sombreado_GT.exr -> recomprimido a half-float ZIP (lo que guarda Blender va sin comprimir).
  3. SOMB = GT × sombreado exacto, con ganancia ajustada a RAW (referencia de enmascaramiento).
  4. Medidas por condición e iluminación agregando todas las piezas (téxeles concatenados; las de detalle,
     media ponderada por téxeles): ΔE00, ΔE00 normalizado, ΔL*, SR, HF_ratio/HF_corr σ1,2,4, SSIM y *_vsRAW.
Salida: objetos/<id>/medidas/metricas_<conds>.csv
Condiciones a mano (SS, ATD) se buscan en tratamientos/<COND>/textura_<COND>_<ilum>[_<pieza>].png.
"""
import csv
import glob
import importlib.util
import os
import sys

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
PILOTO_BAKE = os.path.join(os.path.dirname(AQUI), "captura_virtual", "bake")
ILUMINACIONES = ["difusa", "direccional", "sol"]
W_Y = np.array([0.2126, 0.7152, 0.0722])

sys.path.insert(0, PILOTO_BAKE)
spec = importlib.util.spec_from_file_location("medidas_piloto", os.path.join(PILOTO_BAKE, "medidas.py"))
mp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mp)


def a_byte(x):
    return np.clip(np.round(x * 255), 0, 255).astype(np.uint8)


def mascara_uv(tris, h, w):
    im = Image.new("L", (w, h), 0)
    dib = ImageDraw.Draw(im)
    for t in tris:
        dib.polygon([(u * w, (1 - v) * h) for u, v in t], fill=255)
    return np.asarray(im) > 0


def leer(ruta):
    return np.asarray(Image.open(ruta).convert("RGB")).astype(np.float64) / 255


def postproceso(base, piezas, conds):
    for p in piezas:
        gt_dir = os.path.join(base, "bake", "gt", p)
        tris = np.load(os.path.join(gt_dir, "uv_triangulos.npy"))
        h, w = Image.open(os.path.join(gt_dir, "textura_original.png")).size[::-1]
        uv = None
        for ilum in ILUMINACIONES:
            d = os.path.join(base, "bake", ilum, p)
            ex = os.path.join(d, "sombreado_GT.exr")
            if os.path.isfile(ex) and os.path.getsize(ex) > 150e6:
                s = cv2.imread(ex, cv2.IMREAD_UNCHANGED)
                cv2.imwrite(ex, s.astype(np.float32), [cv2.IMWRITE_EXR_TYPE, cv2.IMWRITE_EXR_TYPE_HALF,
                                                       cv2.IMWRITE_EXR_COMPRESSION, cv2.IMWRITE_EXR_COMPRESSION_ZIP])
            for cond in conds:
                pref = "bake" if cond == "RAW" else f"bake_{cond}"
                m0p, m16p = os.path.join(d, f"{pref}_m0.npy"), os.path.join(d, f"{pref}_m16.npy")
                if not os.path.isfile(m0p):
                    continue
                if uv is None:
                    uv = mascara_uv(tris, h, w)
                m0, m16 = np.load(m0p), np.load(m16p)
                mask = uv & (m0[..., :3].max(axis=2) > 0)
                Image.fromarray(a_byte(m16[..., :3])).save(os.path.join(d, f"textura_{cond}.png"))
                Image.fromarray((mask * 255).astype(np.uint8)).save(
                    os.path.join(d, "mascara_bake.png" if cond == "RAW" else f"mascara_{cond}.png"))
                os.remove(m0p)
                os.remove(m16p)
                print(f"  {ilum}/{p}/{cond}: {mask.sum()} téxeles válidos ({100 * mask.sum() / uv.sum():.1f} % del UV)")
        if uv is not None:
            Image.fromarray((uv * 255).astype(np.uint8)).save(os.path.join(gt_dir, "mascara_uv.png"))


def textura_somb(base, piezas):
    for ilum in ILUMINACIONES:
        for p in piezas:
            d = os.path.join(base, "bake", ilum, p)
            if os.path.isfile(os.path.join(d, "textura_SOMB.png")) or not os.path.isfile(os.path.join(d, "textura_RAW.png")):
                continue
            gt = mp.a_lineal(leer(os.path.join(base, "bake", "gt", p, "textura_original.png")))
            S = cv2.imread(os.path.join(d, "sombreado_GT.exr"), cv2.IMREAD_UNCHANGED)[..., :3][..., ::-1].astype(np.float64)
            mask = np.asarray(Image.open(os.path.join(d, "mascara_bake.png"))) > 0
            raw = mp.a_lineal(leer(os.path.join(d, "textura_RAW.png")))
            somb = gt * S
            g = float((raw[mask] * somb[mask]).sum() / (somb[mask] ** 2).sum())
            Image.fromarray(a_byte(mp.a_srgb(g * somb))).save(os.path.join(d, "textura_SOMB.png"))


def ruta_cond(base, cond, ilum, p, n_piezas):
    r = os.path.join(base, "bake", ilum, p, f"textura_{cond}.png")
    if os.path.isfile(r):
        return r
    sufijo = "" if n_piezas == 1 else f"_{p}"
    r = os.path.join(base, "tratamientos", cond, f"textura_{cond}_{ilum}{sufijo}.png")
    return r if os.path.isfile(r) else None


def medir(base, piezas, conds):
    filas = []
    for cond in conds:
        for ilum in ILUMINACIONES:
            O, V, S, det, ok = [], [], [], [], True
            for p in piezas:
                rv = ruta_cond(base, cond, ilum, p, len(piezas))
                if rv is None:
                    ok = False
                    break
                d = os.path.join(base, "bake", ilum, p)
                gt = leer(os.path.join(base, "bake", "gt", p, "textura_original.png"))
                var = leer(rv)
                mask = np.asarray(Image.open(os.path.join(d, "mascara_bake.png"))) > 0
                sh = cv2.imread(os.path.join(d, "sombreado_GT.exr"), cv2.IMREAD_UNCHANGED)[..., :3][..., ::-1]
                O.append(gt[mask]); V.append(var[mask]); S.append(sh[mask].astype(np.float64) @ W_Y)
                det.append(mp.detalle(gt, var, mask))
            if not ok:
                print(f"[--] falta {cond}/{ilum}")
                continue
            o, v, s = np.concatenate(O), np.concatenate(V), np.concatenate(S)
            lab_o = mp.srgb_a_lab(o)
            ol, vl = mp.a_lineal(o), mp.a_lineal(v)
            g = float((ol * vl).sum() / (vl * vl).sum())
            fila = {"condicion": cond, "iluminacion": ilum, "texeles": len(o), "ganancia_lineal": round(g, 4)}
            fila.update({k: round(float(x), 2) for k, x in mp.resumen_color(lab_o, v).items()})
            fila.update({k + "_norm": round(float(x), 2) for k, x in mp.resumen_color(lab_o, mp.a_srgb(g * vl)).items()})
            Yo, Yv = ol @ W_Y, vl @ W_Y
            k = (s > 1e-4) & (Yo > 1e-4) & (Yv > 1e-4)
            fila.update({"SR_log_cociente": round(mp.pearson(np.log(Yv[k] / Yo[k]), np.log(s[k])), 3),
                         "r_Yvar_S": round(mp.pearson(Yv[k], s[k]), 3),
                         "r_YGT_S_base": round(mp.pearson(Yo[k], s[k]), 3)})
            pesos = np.array([x["texeles_detalle"] for x in det], float)
            for c in [c for c in det[0] if c != "texeles_detalle"]:
                fila[c] = round(float(np.average([x[c] for x in det], weights=pesos)), 3)
            filas.append(fila)
            print(fila, flush=True)
    raw = {f["iluminacion"]: f for f in filas if f["condicion"] == "RAW"}
    for f in filas:
        r = raw.get(f["iluminacion"])
        for c in ("HF_ratio_s1", "HF_corr_s1", "HF_ratio_s2", "HF_corr_s2", "HF_ratio_s4", "HF_corr_s4", "SSIM_media"):
            f[c + "_vsRAW"] = round(f[c] / r[c], 3) if r and r[c] else ""
    os.makedirs(os.path.join(base, "medidas"), exist_ok=True)
    salida = os.path.join(base, "medidas", f"metricas_{'_'.join(conds)}.csv")
    with open(salida, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print(salida)


def main():
    oid, conds = sys.argv[1], sys.argv[2:] or ["RAW"]
    base = os.path.join(AQUI, "objetos", oid)
    piezas = sorted(os.path.basename(p) for p in glob.glob(os.path.join(base, "bake", "gt", "*")))
    postproceso(base, piezas, [c for c in conds if c != "SOMB"])
    textura_somb(base, piezas)
    medir(base, piezas, conds)


if __name__ == "__main__":
    main()
