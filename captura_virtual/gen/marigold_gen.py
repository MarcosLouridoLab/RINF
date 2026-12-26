# -*- coding: utf-8 -*-
"""
Condición GEN: albedo foto a foto con Marigold-IID-Lighting v1.1 (diffusers, MarigoldIntrinsicsPipeline).

Uso (con el entorno de entorno.ps1):
  python marigold_gen.py prueba                 -> 2 fotos por iluminación + validación frente a Diffuse Color
  python marigold_gen.py lote [ilum ...]        -> las 72 fotos de cada iluminación

Salida: captura_virtual/<ilum>/fotos_gen/vista_###.jpg (mismo tamaño y nombre que la foto, sRGB, calidad 95)
Registro: gen/registro_gen.json (modelo, revisión, ajustes y semilla).
Validación: ΔE00 entre el albedo GEN y la capa Diffuse Color del EXR de la misma vista,
en los píxeles del objeto (Diffuse Color > 0). La comparación se hace en sRGB.
"""
import json
import os
import sys
import time

import numpy as np
import OpenEXR
import torch
from diffusers import MarigoldIntrinsicsPipeline
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(CAPTURA, "bake"))
from comparar_bake import ciede2000, srgb_a_lab  # noqa: E402

MODELO = "prs-eth/marigold-iid-lighting-v1-1"
AJUSTES = dict(num_inference_steps=4, ensemble_size=5, processing_resolution=768,
               match_input_resolution=True, batch_size=1)
SEMILLA = 2026
ILUMINACIONES = ["difusa", "direccional", "sol"]
PRUEBA = ["vista_000.jpg", "vista_040.jpg"]


def cargar():
    pipe = MarigoldIntrinsicsPipeline.from_pretrained(MODELO, variant="fp16", torch_dtype=torch.float16).to("cuda")
    pipe.set_progress_bar_config(disable=True)
    return pipe


def albedo(pipe, ruta):
    img = Image.open(ruta).convert("RGB")
    gen = torch.Generator(device="cuda").manual_seed(SEMILLA)
    out = pipe(img, generator=gen, **AJUSTES)
    vis = pipe.image_processor.visualize_intrinsics(out.prediction, pipe.target_properties)
    alb = vis[0]["albedo"]
    assert alb.size == img.size, (alb.size, img.size)
    return alb


def diffuse_color(ilum, nombre):
    f = OpenEXR.File(os.path.join(CAPTURA, ilum, "pases", nombre.replace(".jpg", ".exr")))
    canal = f.parts[[p.name() for p in f.parts].index("ViewLayer.Diffuse Color")].channels["ViewLayer.Diffuse Color"]
    return np.asarray(canal.pixels, dtype=np.float64)[..., :3]


def a_srgb(l):
    l = np.clip(l, 0, 1)
    return np.where(l <= 0.0031308, 12.92 * l, 1.055 * l ** (1 / 2.4) - 0.055)


def validar(alb, ilum, nombre):
    dc = diffuse_color(ilum, nombre)
    obj = dc.max(axis=2) > 0
    ref = srgb_a_lab(a_srgb(dc[obj]))
    foto = np.asarray(Image.open(os.path.join(CAPTURA, ilum, "fotos", nombre)).convert("RGB"), np.float64)[obj] / 255
    gen = np.asarray(alb, np.float64)[obj] / 255
    de_gen = ciede2000(ref, srgb_a_lab(gen))
    de_foto = ciede2000(ref, srgb_a_lab(foto))
    return {"iluminacion": ilum, "vista": nombre, "pix_objeto": int(obj.sum()),
            "dE00_GEN_media": round(float(de_gen.mean()), 2), "dE00_GEN_mediana": round(float(np.median(de_gen)), 2),
            "dE00_FOTO_media": round(float(de_foto.mean()), 2), "dE00_FOTO_mediana": round(float(np.median(de_foto)), 2)}


def main():
    modo = sys.argv[1]
    pipe = cargar()
    registro = {"modelo": MODELO, "variante": "fp16", "ajustes": AJUSTES, "semilla": SEMILLA,
                "target_properties": {k: str(v) for k, v in pipe.target_properties.items()},
                "torch": torch.__version__, "gpu": torch.cuda.get_device_name(0)}
    with open(os.path.join(AQUI, "registro_gen.json"), "w", encoding="utf-8") as f:
        json.dump(registro, f, indent=2, ensure_ascii=False)
    if modo == "prueba":
        filas = []
        for ilum in ILUMINACIONES:
            dsal = os.path.join(AQUI, "prueba", ilum)
            os.makedirs(dsal, exist_ok=True)
            for nombre in PRUEBA:
                t = time.time()
                alb = albedo(pipe, os.path.join(CAPTURA, ilum, "fotos", nombre))
                alb.save(os.path.join(dsal, nombre), quality=95)
                fila = validar(alb, ilum, nombre)
                fila["segundos"] = round(time.time() - t, 1)
                filas.append(fila)
                print(fila, flush=True)
        with open(os.path.join(AQUI, "prueba", "validacion.json"), "w", encoding="utf-8") as f:
            json.dump(filas, f, indent=2, ensure_ascii=False)
    elif modo == "lote":
        for ilum in sys.argv[2:] or ILUMINACIONES:
            dsal = os.path.join(CAPTURA, ilum, "fotos_gen")
            os.makedirs(dsal, exist_ok=True)
            fotos = sorted(n for n in os.listdir(os.path.join(CAPTURA, ilum, "fotos")) if n.endswith(".jpg"))
            for i, nombre in enumerate(fotos):
                destino = os.path.join(dsal, nombre)
                if os.path.isfile(destino):
                    continue
                albedo(pipe, os.path.join(CAPTURA, ilum, "fotos", nombre)).save(destino, quality=95)
                print(f"[GEN] {ilum} {i + 1}/{len(fotos)}", flush=True)


if __name__ == "__main__":
    main()
