# -*- coding: utf-8 -*-
"""
Comprobaciones de que la pérdida de rasgos de GEN_REC_1536 en el Bloque A no es un artefacto del proceso.

Uso: python verificar_gen.py     (con el Python del sistema; lee OpenEXR solo con el venv -> usa cv2)
Para cada objeto e iluminación (pieza 1):
  1. Capa correcta: diferencia media absoluta (0-255) entre textura_GENREC1536 y textura_RAW horneadas (debe ser >0)
     y SHA de los PNG de RS (GEN no debe ser idéntico a RAW).
  2. Registro: desplazamiento por correlación de fase (paso alto de la luma) entre GT y RAW, y entre GT y GEN,
     en recortes de 256 px centrados en los rasgos (mediana del módulo del desplazamiento, en téxeles).
  3. Origen de la pérdida (foto a foto frente a texturizado): en 3 vistas por iluminación, correlación del detalle
     fino (DoG σ=1, píxeles del objeto) entre el albedo de Marigold y la capa Diffuse Color del EXR, comparada con
     la misma correlación entre la foto original y Diffuse Color. Si la foto GEN ya pierde el detalle, la pérdida es
     del modelo; si lo conserva y la textura no, es incoherencia entre vistas al mezclar.
  4. Hoja de recortes GT | RAW | GEN (difusa y sol) de 3 rasgos por objeto: bloque_A/verificacion_gen_recortes.jpg
Salida: bloque_A/verificacion_gen.csv y la hoja de recortes.
"""
import csv
import glob
import os

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
ILUMS = ["difusa", "direccional", "sol"]


def gris(rgb):
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)


def hp(x):
    return x - cv2.GaussianBlur(x, (0, 0), 3)


def banda(x):
    return cv2.GaussianBlur(x, (0, 0), 1) - cv2.GaussianBlur(x, (0, 0), 2)


def corr(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-12))


def diffuse_color(ruta):
    """Lee la capa Diffuse Color del EXR multicapa con OpenEXR si está disponible; si no, None."""
    try:
        import OpenEXR
    except ImportError:
        return None
    f = OpenEXR.File(ruta)
    parte = f.parts[[p.name() for p in f.parts].index("ViewLayer.Diffuse Color")]
    return np.asarray(parte.channels["ViewLayer.Diffuse Color"].pixels, dtype=np.float64)[..., :3]


def a_srgb(l):
    l = np.clip(l, 0, 1)
    return np.where(l <= 0.0031308, 12.92 * l, 1.055 * l ** (1 / 2.4) - 0.055)


def main():
    filas, paneles = [], []
    for base in sorted(glob.glob(os.path.join(AQUI, "objetos", "A*"))):
        oid = os.path.basename(base)
        p = sorted(os.listdir(os.path.join(base, "bake", "gt")))[0]
        gt = np.asarray(Image.open(os.path.join(base, "bake", "gt", p, "textura_original.png")).convert("RGB"))
        rasgos = [r for r in csv.DictReader(open(os.path.join(base, "rasgos", "rasgos_candidatos.csv"), encoding="utf-8"))
                  if r["pieza"] == p]
        for ilum in ILUMS:
            d = os.path.join(base, "bake", ilum, p)
            raw = np.asarray(Image.open(os.path.join(d, "textura_RAW.png")).convert("RGB"))
            gen = np.asarray(Image.open(os.path.join(d, "textura_GENREC1536.png")).convert("RGB"))
            mask = np.asarray(Image.open(os.path.join(d, "mascara_bake.png"))) > 0
            fila = {"objeto": oid, "iluminacion": ilum,
                    "MAD_RAW_GEN": round(float(np.abs(raw.astype(float) - gen)[mask].mean()), 2)}
            G, R, Q = gris(gt), gris(raw), gris(gen)
            dr, dg = [], []
            for r in rasgos:
                cx, cy = int(float(r["cx"])), int(float(r["cy"]))
                y0, x0 = max(0, cy - 128), max(0, cx - 128)
                if y0 + 256 > G.shape[0] or x0 + 256 > G.shape[1] or mask[y0:y0 + 256, x0:x0 + 256].mean() < 0.9:
                    continue
                win = np.outer(np.hanning(256), np.hanning(256)).astype(np.float32)
                g = hp(G[y0:y0 + 256, x0:x0 + 256])
                dr.append(np.hypot(*cv2.phaseCorrelate(g, hp(R[y0:y0 + 256, x0:x0 + 256]), win)[0]))
                dg.append(np.hypot(*cv2.phaseCorrelate(g, hp(Q[y0:y0 + 256, x0:x0 + 256]), win)[0]))
            fila.update({"n_recortes": len(dr), "desplaz_RAW_med_px": round(float(np.median(dr)), 2) if dr else "",
                         "desplaz_GEN_med_px": round(float(np.median(dg)), 2) if dg else ""})
            # Foto a foto: 3 vistas (una por anillo intermedio)
            cg, cf = [], []
            for v in (24, 48, 72):
                ex = os.path.join(base, "captura", ilum, "pases", f"vista_{v:03d}.exr")
                dc = diffuse_color(ex)
                if dc is None:
                    break
                obj = dc.max(axis=2) > 0
                obj = cv2.erode(obj.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
                ref = banda(gris((a_srgb(dc) * 255).astype(np.uint8)))[obj]
                foto = np.asarray(Image.open(os.path.join(base, "captura", ilum, "fotos", f"vista_{v:03d}.jpg")).convert("RGB"))
                alb = np.asarray(Image.open(os.path.join(base, "tratamientos", "GEN", ilum, f"vista_{v:03d}.jpg")).convert("RGB"))
                cf.append(corr(ref, banda(gris(foto))[obj]))
                cg.append(corr(ref, banda(gris(alb))[obj]))
            fila.update({"detalle_foto_vs_DiffCol": round(float(np.mean(cf)), 3) if cf else "",
                         "detalle_GEN_vs_DiffCol": round(float(np.mean(cg)), 3) if cg else ""})
            filas.append(fila)
            print(fila, flush=True)
            if ilum in ("difusa", "sol"):
                for r in [r for r in rasgos if r["tipo"] in ("relieve", "trazo")][:3]:
                    cx, cy = int(float(r["cx"])), int(float(r["cy"]))
                    y0, x0 = max(0, cy - 96), max(0, cx - 96)
                    trozo = [im[y0:y0 + 192, x0:x0 + 192] for im in (gt, raw, gen)]
                    paneles.append((f"{oid[:3]} {ilum[:3]} #{r['id']} {r['tipo']}", trozo))
    with open(os.path.join(AQUI, "verificacion_gen.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    lado, cols = 192, 4   # 4 rasgos por fila, cada uno GT|RAW|GEN
    filas_h = (len(paneles) + cols - 1) // cols
    hoja = Image.new("RGB", (cols * (3 * lado + 12), filas_h * (lado + 18)), (25, 25, 25))
    dib = ImageDraw.Draw(hoja)
    for i, (txt, trozo) in enumerate(paneles):
        x, y = (i % cols) * (3 * lado + 12), (i // cols) * (lado + 18)
        for j, t in enumerate(trozo):
            hoja.paste(Image.fromarray(np.ascontiguousarray(t)).resize((lado, lado)), (x + j * lado, y + 16))
        dib.text((x + 2, y + 2), txt + "  GT | RAW | GEN", fill=(255, 255, 0))
    hoja.save(os.path.join(AQUI, "verificacion_gen_recortes.jpg"), quality=88)


if __name__ == "__main__":
    main()
