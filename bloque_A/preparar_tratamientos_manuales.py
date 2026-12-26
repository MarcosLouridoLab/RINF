# -*- coding: utf-8 -*-
"""
Prepara, para cada objeto del Bloque A, lo necesario para los tratamientos a mano (Sampler y Agisoft De-Lighter).
Uso: blender -b --factory-startup --python preparar_tratamientos_manuales.py [-- A01 ...]

Por objeto y pieza, en objetos/<id>/tratamientos/tratamientos_manuales/:
  <pieza>/<ilum>/modelo.obj + modelo.mtl + textura_RAW.png   (paquete listo para De-Lighter; malla y UV originales)
  y textura_RAW_<ilum>[_<pieza>].png en la raíz (para Sampler)
Los resultados se guardan en tratamientos/SS/ y tratamientos/ATD/ como textura_<COND>_<ilum>[_<pieza>].png
(el sufijo de pieza solo si el objeto tiene más de una). Ver LEEME.md generado en cada tratamientos_manuales/.
"""
import glob
import os
import shutil
import sys

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
ILUMINACIONES = ["difusa", "direccional", "sol"]

LEEME = """# Tratamientos a mano: {oid}

Piezas: {piezas}. Iluminaciones: difusa, direccional, sol.

## Substance 3D Sampler (Delight, preset Ceramic o el que corresponda al material; anótalo)
- Abre `textura_RAW_<iluminación>{suf}.png` (en esta carpeta), aplica Delight y exporta solo Base Color a **4096 px**, PNG sRGB 8 bits.
- Guárdalo en `../SS/textura_SS_<iluminación>{suf}.png`.

## Agisoft Texture De-Lighter
- Abre `<pieza>/<iluminación>/modelo.obj` (ya enlaza su textura).
- Pinta sombra/luz si lo pide y pulsa **Remove Shading con el modelo original seleccionado** (no sobre el «preview»: sale a 256 px).
- Exporta la textura a 4096 y guárdala en `../ATD/textura_ATD_<iluminación>{suf}.png`.
- Si no hay cambio visible, no exportes y apúntalo (se registra ATD = RAW).

## Registro
Anota en `registro_tratamientos.txt` versión, preset/parámetros, trazos y tiempo de cada textura.
No abras las texturas originales (GT) mientras trabajas.
"""


def main():
    sel = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for d in sorted(glob.glob(os.path.join(AQUI, "objetos", "A*"))):
        oid = os.path.basename(d)
        if sel and not any(oid.startswith(s) for s in sel):
            continue
        bpy.ops.wm.open_mainfile(filepath=os.path.join(d, "captura", "escena_normalizada.blend"))
        piezas = sorted([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: o.name)
        pm = os.path.join(d, "tratamientos", "tratamientos_manuales")
        for s in ("SS", "ATD"):
            os.makedirs(os.path.join(d, "tratamientos", s), exist_ok=True)
        for o in piezas:
            suf = "" if len(piezas) == 1 else f"_{o.name}"
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            obj_tmp = os.path.join(pm, o.name, "modelo_base.obj")
            os.makedirs(os.path.dirname(obj_tmp), exist_ok=True)
            bpy.ops.wm.obj_export(filepath=obj_tmp, export_selected_objects=True, forward_axis="Y", up_axis="Z",
                                  export_uv=True, export_normals=True, export_materials=False)
            lineas = open(obj_tmp, encoding="utf-8").read().splitlines()
            for ilum in ILUMINACIONES:
                raw = os.path.join(d, "bake", ilum, o.name, "textura_RAW.png")
                if not os.path.isfile(raw):
                    print(f"[--] falta {raw}")
                    continue
                shutil.copy2(raw, os.path.join(pm, f"textura_RAW_{ilum}{suf}.png"))
                dp = os.path.join(pm, o.name, ilum)
                os.makedirs(dp, exist_ok=True)
                shutil.copy2(raw, os.path.join(dp, "textura_RAW.png"))
                with open(os.path.join(dp, "modelo.mtl"), "w", encoding="utf-8", newline="\n") as f:
                    f.write("newmtl material_raw\nKa 1 1 1\nKd 1 1 1\nKs 0 0 0\nd 1\nillum 1\nmap_Kd textura_RAW.png\n")
                salida, puesto = ["mtllib modelo.mtl"], False
                for l in lineas:
                    if l.startswith("f ") and not puesto:
                        salida.append("usemtl material_raw")
                        puesto = True
                    salida.append(l)
                with open(os.path.join(dp, "modelo.obj"), "w", encoding="utf-8", newline="\n") as f:
                    f.write("\n".join(salida) + "\n")
            os.remove(obj_tmp)
        suf_txt = "" if len(piezas) == 1 else "_<pieza>"
        with open(os.path.join(pm, "LEEME.md"), "w", encoding="utf-8") as f:
            f.write(LEEME.format(oid=oid, piezas=", ".join(o.name for o in piezas), suf=suf_txt))
        print(f"[PM] {oid}: {len(piezas)} pieza(s)")


main()
