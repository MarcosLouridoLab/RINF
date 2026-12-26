# -*- coding: utf-8 -*-
"""
Texturizado de la condición GEN_REC_1536 en el proyecto RS ya existente del objeto (misma alineación, malla y unwrap
que RAW), como en captura_virtual/rc_proyecto/04_texturas_genrec1536.rscmd: cada foto recibe su albedo como capa
de imagen "texture" y se texturiza con ImageLayerForTexturing=texture01. Capas de textura del modelo: 3, 4, 5.
Uso: python rc_gen_objeto.py <id>  ->  rc/reconstruccion_<ilum>_genrec1536/modelo_<ilum>_genrec1536.obj
"""
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RS = os.environ.get("REALITYSCAN_EXE", r"C:\Program Files\Epic Games\RealityScan_2.2\RealityScan.exe")
ILUMINACIONES = ["difusa", "direccional", "sol"]
UTF8 = dict(encoding="utf-8", newline="\n")


def main(oid):
    base = os.path.join(AQUI, "objetos", oid)
    rc = os.path.join(base, "rc")
    n = len(open(os.path.join(rc, "seleccion_difusa.imagelist"), encoding="utf-8").read().split())
    capas, i = [], 0
    for ilum in ILUMINACIONES:
        for k in range(n):
            capas.append(f'-setImageLayer {i} "{os.path.join(base, "tratamientos", "GEN", ilum, f"vista_{k:03d}.jpg")}" texture')
            i += 1
    with open(os.path.join(rc, "capas_genrec1536.rscmd"), "w", **UTF8) as f:
        f.write("\n".join(capas) + "\n")
    plantilla = open(os.path.join(rc, "exportar_capa0.xml"), encoding="utf-8").read()
    for k in (3, 4, 5):
        with open(os.path.join(rc, f"exportar_capa{k}.xml"), "w", **UTF8) as f:
            f.write(plantilla.replace('textureLayerIndex="0"', f'textureLayerIndex="{k}"'))
    for ilum in ILUMINACIONES:
        os.makedirs(os.path.join(rc, f"reconstruccion_{ilum}_genrec1536"), exist_ok=True)
    with open(os.path.join(rc, "texturizar_genrec1536.rscmd"), "w", **UTF8) as f:
        f.write("-selectAllImages\n-enableTexturingAndColoring false\n"
                '-importImageSelection "$(cmdStartDir)\\seleccion_$(arg1).imagelist"\n'
                "-enableTexturingAndColoring true\n-deselectAllImages\n"
                '-selectModel "malla_normal"\n-calculateTexture\n'
                '-exportSelectedModel "$(cmdStartDir)\\reconstruccion_$(arg1)_genrec1536\\modelo_$(arg1)_genrec1536.obj" '
                '"$(cmdStartDir)\\exportar_capa$(arg2).xml"\n'
                '-exportReport "$(cmdStartDir)\\logs\\informe_textura_genrec1536_$(arg1).txt" "$(cmdStartDir)\\plantilla_textura.txt"\n')
    with open(os.path.join(rc, "rc_genrec1536.rscmd"), "w", **UTF8) as f:
        f.write(f'-load "$(cmdStartDir)\\{oid}_rc.rsproj"\n'
                '-execRSCMD "$(cmdStartDir)\\ajustes_comunes.rscmd"\n'
                # La clave ImageLayerForTexturing solo acepta texture01 cuando ya existe esa capa:
                # primero se asignan las capas y después se fija la clave.
                "-selectMaximalComponent\n"
                '-execRSCMD "$(cmdStartDir)\\capas_genrec1536.rscmd"\n'
                '-set "ImageLayerForTexturing=texture01"\n'
                '-execRSCMD "$(cmdStartDir)\\texturizar_genrec1536.rscmd" difusa 3\n'
                '-execRSCMD "$(cmdStartDir)\\texturizar_genrec1536.rscmd" direccional 4\n'
                '-execRSCMD "$(cmdStartDir)\\texturizar_genrec1536.rscmd" sol 5\n'
                "-selectAllImages\n-enableTexturingAndColoring true\n-deselectAllImages\n"
                f'-save "$(cmdStartDir)\\{oid}_rc.rsproj"\n')
    with open(os.path.join(rc, "logs", "consola_rc_genrec1536.txt"), "w", encoding="utf-8") as log:
        r = subprocess.run([RS, "-headless", "-silent", os.path.join(rc, "logs", "crash"), "-stdConsole",
                            "-set", "appQuitOnError=true", "-execRSCMD", os.path.join(rc, "rc_genrec1536.rscmd"), "-quit"],
                           stdout=log, stderr=subprocess.STDOUT)
    print(oid, "codigo", r.returncode, {i: os.listdir(os.path.join(rc, f"reconstruccion_{i}_genrec1536")) for i in ILUMINACIONES})


if __name__ == "__main__":
    main(sys.argv[1])
