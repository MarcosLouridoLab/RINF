# -*- coding: utf-8 -*-
"""
Normaliza los nombres de las exportaciones a mano (Sampler/De-Lighter) de cada objeto del Bloque A.
Busca recursivamente en objetos/<id>/tratamientos/<COND>/ (COND = SS, ATD) cualquier PNG cuyo nombre contenga
la iluminación (difus*/direcc*/sol, sin distinguir mayúsculas) y, para objetos de varias piezas, el número de
pieza (01/02 o pieza01/pieza02). Lo COPIA (no mueve ni borra nada) como textura_<COND>_<ilum>[_<pieza>].png en
tratamientos/<COND>/, comprueba que es 4096×4096 y que no esté volteado respecto a RAW, y deja un registro en
tratamientos/<COND>/normalizacion.txt.
Uso: python normalizar_tratamientos.py [<id> ...]
"""
import glob
import os
import re
import shutil
import sys

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
PATRON = {"difusa": r"dif+us", "direccional": r"direc", "sol": r"(^|[^a-z])sol"}


def main():
    ids = sys.argv[1:] or [os.path.basename(d) for d in sorted(glob.glob(os.path.join(AQUI, "objetos", "A*")))]
    for oid in ids:
        base = os.path.join(AQUI, "objetos", oid)
        piezas = sorted(os.listdir(os.path.join(base, "bake", "gt")))
        for cond in ("SS", "ATD"):
            dc = os.path.join(base, "tratamientos", cond)
            if not os.path.isdir(dc):
                continue
            log = []
            canon = re.compile(rf"^textura_{cond}_(difusa|direccional|sol)(_{oid}_pieza\d\d)?\.png$")
            for f in sorted(glob.glob(os.path.join(dc, "**", "*.png"), recursive=True)):
                nombre = os.path.basename(f)
                if canon.match(nombre):
                    continue
                if nombre.lower().startswith("textura_raw"):
                    log.append(f"IGNORADO (es una textura de entrada, no una exportación de {cond}): {os.path.relpath(f, dc)}")
                    continue
                low = nombre.lower()
                ilum = [k for k, p in PATRON.items() if re.search(p, low)]
                if len(ilum) != 1:
                    log.append(f"SIN ASIGNAR (iluminación ambigua): {os.path.relpath(f, dc)}")
                    continue
                ilum = ilum[0]
                suf = ""
                if len(piezas) > 1:
                    m = re.search(r"(?:pieza)?0?([12])(?!\d)", re.sub(r"basecolor", "", low))
                    if not m:
                        log.append(f"SIN ASIGNAR (pieza no indicada): {os.path.relpath(f, dc)}")
                        continue
                    suf = f"_{oid}_pieza0{m.group(1)}"
                destino = os.path.join(dc, f"textura_{cond}_{ilum}{suf}.png")
                im = Image.open(f)
                aviso = "" if im.size == (4096, 4096) else f"  ¡TAMAÑO {im.size}!"
                p = piezas[int(suf[-1]) - 1] if suf else piezas[0]
                raw = np.asarray(Image.open(os.path.join(base, "bake", ilum, p, "textura_RAW.png")).convert("L").resize((512, 512)), float)
                v = np.asarray(im.convert("L").resize((512, 512)), float)
                c0 = np.corrcoef(v.ravel(), raw.ravel())[0, 1]
                c1 = np.corrcoef(v[::-1].ravel(), raw.ravel())[0, 1]
                if c1 > c0:
                    aviso += f"  ¡POSIBLE VOLTEO (corr {c0:.2f} vs volteada {c1:.2f})!"
                shutil.copy2(f, destino)
                log.append(f"{os.path.relpath(f, dc)} -> {os.path.basename(destino)}  corr RAW {c0:.2f}{aviso}")
            if log:
                with open(os.path.join(dc, "normalizacion.txt"), "a", encoding="utf-8") as fh:
                    fh.write("\n".join(log) + "\n")
                print(f"[{oid} {cond}]\n  " + "\n  ".join(log))


if __name__ == "__main__":
    main()
