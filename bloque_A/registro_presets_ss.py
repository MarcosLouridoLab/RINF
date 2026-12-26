# -*- coding: utf-8 -*-
"""Registro del preset de Substance Sampler usado en cada textura SS (bloque_A/tratamientos_SS_presets.csv).
Fuente: el nombre o la carpeta del archivo exportado por el operador (Metal, Organic...) y, si no consta, el preset
sugerido en el protocolo de tratamiento (SUGERIDO), que el operador aplicó por defecto.
Lee las correspondencias original -> nombre normalizado de tratamientos/SS/normalizacion.txt."""
import csv
import glob
import os
import re

AQUI = os.path.dirname(os.path.abspath(__file__))
SUGERIDO = {"A01": "Ceramic", "A02": "Ceramic", "A03": "Metal", "A04": "Metal", "A05": "Metal", "A06": "Stone",
            "A07": "Stone", "A08": "Metal", "A09": "Wood", "A10": "Organic"}
PRESETS = ("metal", "organic", "ceramic", "stone", "wood")

filas = []
for d in sorted(glob.glob(os.path.join(AQUI, "objetos", "A*"))):
    oid = os.path.basename(d)
    ruta = os.path.join(d, "tratamientos", "SS", "normalizacion.txt")
    vistos = {}
    if os.path.isfile(ruta):
        for linea in open(ruta, encoding="utf-8"):
            m = re.match(r"(.+?) -> (textura_SS_\S+\.png)", linea.strip())
            if m:
                vistos[m.group(2)] = m.group(1)
    for canon, orig in sorted(vistos.items()):
        pre = [p for p in PRESETS if p in orig.lower()]
        filas.append({"objeto": oid, "textura": canon, "archivo_original": orig,
                      "preset": pre[0].capitalize() if pre else SUGERIDO[oid[:3]],
                      "origen_preset": "nombre/carpeta del archivo" if pre else "sugerido en el protocolo"})
    if oid.startswith("A04") and not any("_sol_" in k for k in vistos):
        filas.append({"objeto": oid, "textura": "textura_SS_sol_A04_gong_ewer_pieza01/02.png", "archivo_original": "(no exportado)",
                      "preset": "-", "origen_preset": "Sampler falló («no ha podido calcular el material»); en SS solo hay copias "
                                                    "de las entradas _relleno, no resultados"})
with open(os.path.join(AQUI, "tratamientos_SS_presets.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
print(len(filas), "filas")
