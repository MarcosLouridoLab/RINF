# -*- coding: utf-8 -*-
"""
Descarga y cataloga los objetos del Bloque A (Smithsonian 3D, CC0) en bloque_A/objetos/<id>/.

Fuentes (APIs públicas, sin clave salvo DEMO_KEY de api.data.gov):
  - 3d-api.si.edu/api/v1.0/content/file/search?q=<uuid>   -> lista de derivados del paquete 3D
  - 3d-api.si.edu/content/document/3d_package:<uuid>/document.json  -> escena Voyager (piezas, unidades, caja)
  - api.si.edu/openaccess/api/v1.0/content/<edanRecordId>  -> ficha del museo y derechos (metadata_usage.access)
Se descarga SOLO el GLB de 150k caras con textura de 4096 px de cada pieza (derivado "Download3D",
*-150k-4096_std.glb, sin compresión Draco; si no existe, el "Web3D High").
Por objeto escribe: original/*.glb, original/fuente.json, original/licencia.txt y las subcarpetas del flujo.
Al final escribe bloque_A/catalogo.csv. Uso: python descargar_bloque_A.py
"""
import csv
import datetime
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import time
import urllib.request

from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
LIMITE_MB = 500
SUBCARPETAS = ["captura", "rc", "bake", "tratamientos/tratamientos_manuales", "tratamientos/SS", "tratamientos/ATD",
               "tratamientos/GEN", "rasgos", "medidas"]

OBJETOS = [  # id, uuid del paquete 3D, url de la ficha
    ("A01_dave_jar", "fc2bca6b-1f44-4d2c-a1b9-713a33ee0596",
     "https://3d.si.edu/object/3d/jar-made-dave:fc2bca6b-1f44-4d2c-a1b9-713a33ee0596"),
    ("A02_commeraw_jug", "82adf5d6-5ec4-46cc-9e68-6a4d7c5ea824",
     "https://3d.si.edu/object/3d/stoneware-jug-created-thomas-commeraw:82adf5d6-5ec4-46cc-9e68-6a4d7c5ea824"),
    ("A03_fangyi", "d8c62f94-4ebc-11ea-b77f-2e728ce88125",
     "https://3d.si.edu/object/3d/ritual-wine-container-fangyi-maskstaotie-serpents-and-birds:d8c62f94-4ebc-11ea-b77f-2e728ce88125"),
    ("A04_gong_ewer", "d8c646aa-4ebc-11ea-b77f-2e728ce88125",
     "https://3d.si.edu/object/3d/ritual-wine-ewer-gong-masks-taotie-dragons-and-real-animals:d8c646aa-4ebc-11ea-b77f-2e728ce88125"),
    ("A05_xianglu", "ce850625-2cf1-4c6f-9086-0d5845d9a664",
     "https://3d.si.edu/object/3d/lidded-incense-burner-xianglu-geometric-decoration-and-narrative-scenes:ce850625-2cf1-4c6f-9086-0d5845d9a664"),
    ("A06_cosmic_buddha", "d8c62be8-4ebc-11ea-b77f-2e728ce88125",
     "https://3d.si.edu/object/3d/buddha-draped-robes-portraying-realms-desire:d8c62be8-4ebc-11ea-b77f-2e728ce88125"),
    ("A07_amitabha_paradise", "727b4bb6-ce87-40de-b07d-d492c1404221",
     "https://3d.si.edu/object/3d/western-paradise-buddha-amitabha:727b4bb6-ce87-40de-b07d-d492c1404221"),
    ("A08_letter_opener", "6a90207b-373e-401f-9abd-5778c1af46a3",
     "https://3d.si.edu/object/3d/letter-opener-black-star-line:6a90207b-373e-401f-9abd-5778c1af46a3"),
    ("A09_table_knocker", "22cd9ff9-2fa1-4f41-8bed-990b01817932",
     "https://3d.si.edu/object/3d/table-knocker-elks-rendezvous-nightclub:22cd9ff9-2fa1-4f41-8bed-990b01817932"),
    ("A10_loango_tusk", "c3a1b002-84cd-462f-841d-109dc4aeea36",
     "https://3d.si.edu/object/3d/tusk:c3a1b002-84cd-462f-841d-109dc4aeea36"),
]


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "RS_01-investigacion/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def get_json_reintentos(url, intentos=5):
    """La DEMO_KEY de api.data.gov limita la frecuencia: reintenta con espera creciente."""
    for i in range(intentos):
        try:
            return get_json(url)
        except Exception as e:  # noqa: BLE001
            ultimo = e
            time.sleep(10 * (i + 1))
    raise ultimo


def descargar(url, destino):
    """Descarga con curl.exe de Windows (Schannel): cdn.3d-api.si.edu sirve una cadena de
    certificados incompleta que OpenSSL/Python no completa, pero Windows sí. Verifica TLS."""
    if not os.path.isfile(destino):
        subprocess.run(["curl.exe", "-sSfL", "--retry", "4", "-A", "RS_01-investigacion/1.0", "-o", destino, url],
                       check=True)
    h = hashlib.sha256()
    with open(destino, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def inspeccionar_glb(ruta):
    with open(ruta, "rb") as f:
        datos = f.read()
    magic, _, _ = struct.unpack_from("<4sII", datos, 0)
    assert magic == b"glTF", "no es GLB"
    ln, _ = struct.unpack_from("<II", datos, 12)
    gj = json.loads(datos[20:20 + ln])
    off = 20 + ln
    binario = b""
    if off < len(datos):
        bl, _ = struct.unpack_from("<II", datos, off)
        binario = datos[off + 8: off + 8 + bl]
    caras = 0
    for m in gj.get("meshes", []):
        for p in m["primitives"]:
            if "indices" in p:
                caras += gj["accessors"][p["indices"]]["count"] // 3
            else:
                caras += gj["accessors"][p["attributes"]["POSITION"]]["count"] // 3
    tam_img = []
    for im in gj.get("images", []):
        try:
            bv = gj["bufferViews"][im["bufferView"]]
            b = binario[bv.get("byteOffset", 0): bv.get("byteOffset", 0) + bv["byteLength"]]
            tam_img.append(Image.open(io.BytesIO(b)).size)
        except Exception:
            tam_img.append(None)
    def tam_tex(info):
        if not info:
            return None
        src = gj["textures"][info["index"]].get("source")
        return tam_img[src] if src is not None else None
    mats = []
    for mt in gj.get("materials", []):
        pbr = mt.get("pbrMetallicRoughness", {})
        mats.append({"nombre": mt.get("name"),
                     "base": tam_tex(pbr.get("baseColorTexture")),
                     "normal": tam_tex(mt.get("normalTexture")),
                     "orm": tam_tex(pbr.get("metallicRoughnessTexture")),
                     "oclusion": tam_tex(mt.get("occlusionTexture"))})
    return {"caras": caras, "mallas": len(gj.get("meshes", [])), "materiales": mats,
            "extensiones": gj.get("extensionsUsed", []), "uv_sets": sorted({k for m in gj.get("meshes", [])
                                                                              for p in m["primitives"]
                                                                              for k in p["attributes"] if k.startswith("TEXCOORD")})}


def main():
    hoy = datetime.date.today().isoformat()
    plan = []
    for oid, uuid, url in OBJETOS:
        # Los derivados se toman del document.json del propio paquete (la búsqueda de archivos por
        # texto devuelve a veces paquetes ajenos). Un GLB "Web3D High" (150k caras, 4096 px, Draco) por pieza.
        doc = get_json(f"https://3d-api.si.edu/content/document/3d_package:{uuid}/document.json")
        uris, tam = [], 0
        for mdl in doc.get("models", []):
            for d in mdl.get("derivatives", []):
                if d["usage"] == "Web3D" and d["quality"] == "High":
                    for a in d["assets"]:
                        if a.get("type") == "Model":
                            u = a["uri"]   # relativa al paquete o absoluta (cdn.3d-api.si.edu)
                            uris.append(u if u.startswith("http") else
                                        f"https://3d-api.si.edu/content/document/3d_package:{uuid}/{u}")
                            tam += a.get("byteSize", 0)
        origen = "Web3D High (150k caras, 4096 px, Draco)"
        plan.append((oid, uuid, url, doc, uris, origen, tam))
        print(f"{oid}: {len(doc.get('models', []))} pieza(s), {len(uris)} GLB ({origen}), ~{tam / 1e6:.1f} MB (Web3D High)")
    total = sum(p[6] for p in plan) / 1e6
    print(f"Total estimado: {total:.0f} MB (los _std sin Draco pueden pesar algo más)")
    if total > LIMITE_MB:
        sys.exit(f"Supera {LIMITE_MB} MB: no se descarga nada.")

    filas = []
    for oid, uuid, url, doc, uris, origen, _ in plan:
        base = os.path.join(AQUI, "objetos", oid)
        for s in ["original"] + SUBCARPETAS:
            os.makedirs(os.path.join(base, s), exist_ok=True)
        edan_id = doc.get("metas", [{}])[0].get("collection", {}).get("edanRecordId", "")
        try:
            edan = get_json_reintentos(f"https://api.si.edu/openaccess/api/v1.0/content/{edan_id}?api_key=DEMO_KEY")["response"]
        except Exception as e:  # noqa: BLE001
            edan = {"error": str(e)}
        cont = edan.get("content", {})
        dnr = cont.get("descriptiveNonRepeating", {})
        ft = cont.get("freetext", {})
        acceso = dnr.get("metadata_usage", {}).get("access", "desconocido")
        fisica = "; ".join(x["content"] for x in ft.get("physicalDescription", []))
        titulo = edan.get("title") or doc.get("metas", [{}])[0].get("collection", {}).get("titles", {}).get("EN", "")
        with open(os.path.join(base, "original", "fuente.json"), "w", encoding="utf-8") as f:
            json.dump({"id": oid, "uuid_paquete_3d": uuid, "url_ficha_3d": url, "edanRecordId": edan_id,
                       "descarga": {"fecha": hoy, "origen": origen, "uris": uris},
                       "document_json_models": [{k: m.get(k) for k in ("units", "boundingBox", "translation", "rotation")}
                                                for m in doc.get("models", [])],
                       "ficha_open_access": edan}, f, indent=2, ensure_ascii=False)
        with open(os.path.join(base, "original", "licencia.txt"), "w", encoding="utf-8") as f:
            f.write(f"Objeto: {titulo}\nInstitución: {dnr.get('data_source', '')}\n"
                    f"Registro: {edan_id} ({dnr.get('record_link', '')})\nFicha 3D: {url}\n\n"
                    f"Derechos según la API Smithsonian Open Access (descriptiveNonRepeating.metadata_usage.access): {acceso}\n"
                    f"Créditos: {'; '.join(x['content'] for x in ft.get('creditLine', []))}\n"
                    f"Aviso del document.json del paquete 3D: {doc.get('asset', {}).get('copyright', '')}\n"
                    f"Consultado: {hoy}\n")
        for uri in uris:
            nombre = uri.rsplit("/", 1)[1]
            destino = os.path.join(base, "original", nombre)
            sha = descargar(uri, destino)
            info = inspeccionar_glb(destino)
            m0 = info["materiales"][0] if info["materiales"] else {}
            filas.append({
                "id": oid, "pieza": nombre, "nombre": titulo, "institucion": dnr.get("data_source", ""),
                "url": url, "edanRecordId": edan_id, "licencia": acceso, "material": fisica,
                "archivo": f"objetos/{oid}/original/{nombre}", "origen": origen, "caras": info["caras"],
                "mallas": info["mallas"], "uv_sets": " ".join(info["uv_sets"]),
                "textura_base": "x".join(map(str, m0.get("base") or [])),
                "tiene_normalTexture": "si" if any(m.get("normal") for m in info["materiales"]) else "no",
                "textura_normal": "x".join(map(str, m0.get("normal") or [])),
                "extensiones": " ".join(info["extensiones"]),
                "unidades": ",".join(sorted({m.get("units", "") for m in doc.get("models", [])})),
                "piezas_en_documento": len(doc.get("models", [])),
                "tamano_MB": round(os.path.getsize(destino) / 1e6, 2), "fecha_descarga": hoy, "sha256": sha,
                "rasgos": "",
            })
            print(f"  {oid} {nombre}: {filas[-1]['caras']} caras, base {filas[-1]['textura_base']}, "
                  f"normal {filas[-1]['tiene_normalTexture']}, {filas[-1]['tamano_MB']} MB, licencia {acceso}")
    with open(os.path.join(AQUI, "catalogo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print(f"{len(filas)} archivos, {sum(r['tamano_MB'] for r in filas):.0f} MB -> catalogo.csv")


if __name__ == "__main__":
    main()
