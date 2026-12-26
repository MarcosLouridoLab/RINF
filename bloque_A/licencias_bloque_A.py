# -*- coding: utf-8 -*-
"""
Completa la ficha y la licencia de cada objeto del Bloque A desde la API Smithsonian Open Access
(api.si.edu, clave pública DEMO_KEY: máx. ~30 peticiones/hora, por eso va despacio y reintenta tras 429).
Actualiza original/fuente.json (ficha_open_access), original/licencia.txt y las columnas
nombre / institucion / licencia / material de catalogo.csv. Solo consulta los objetos sin licencia.
Uso: python licencias_bloque_A.py
"""
import csv
import datetime
import hashlib
import json
import os
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
ESPERA_ENTRE = 130      # s entre peticiones (< 30/h)
ESPERA_429 = 600        # s tras un 429


def ficha_s3(edan_id):
    """Ficha desde el volcado masivo público de Smithsonian Open Access en AWS Open Data
    (s3://smithsonian-open-access/metadata/edan/<unidad>/<md5(id)[:2]>.txt, una ficha JSON por línea).
    Mismo contenido que la API, sin límite de peticiones. Se lee en streaming y no se guarda el volcado."""
    unidad = edan_id.split(":", 1)[1].split("_", 1)[0].lower()
    parte = hashlib.md5(edan_id.encode("utf-8")).hexdigest()[:2]
    url = f"https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/edan/{unidad}/{parte}.txt"
    req = urllib.request.Request(url, headers={"User-Agent": "RS_01-investigacion/1.0"})
    with urllib.request.urlopen(req, timeout=300) as r:
        for linea in r:
            if edan_id.encode() in linea:
                reg = json.loads(linea)
                if reg.get("id") == edan_id:
                    reg["_fuente"] = url
                    return reg
    return None


def ficha(edan_id):
    # Nota: ficha_s3 no sirve tal cual: el volcado se particiona por un id interno ("ld1-..."),
    # no por el edanRecordId. Se deja como referencia y se usa la API.
    # Clave personal de api.data.gov si existe bloque_A/.api_key; si no, DEMO_KEY.
    ruta_clave = os.path.join(AQUI, ".api_key")
    clave = open(ruta_clave, encoding="utf-8").read().strip() if os.path.isfile(ruta_clave) else "DEMO_KEY"
    url = f"https://api.si.edu/openaccess/api/v1.0/content/{edan_id}?api_key={clave}"
    while True:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "RS_01-investigacion/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)["response"]
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            print(f"  429, espero {ESPERA_429} s", flush=True)
            time.sleep(ESPERA_429)


def main():
    hoy = datetime.date.today().isoformat()
    ruta_cat = os.path.join(AQUI, "catalogo.csv")
    filas = list(csv.DictReader(open(ruta_cat, encoding="utf-8")))
    hechos = {}
    for oid in sorted({f["id"] for f in filas}):
        base = os.path.join(AQUI, "objetos", oid, "original")
        fuente = json.load(open(os.path.join(base, "fuente.json"), encoding="utf-8"))
        if fuente.get("ficha_open_access", {}).get("content"):
            edan = fuente["ficha_open_access"]
        else:
            ident = fuente.get("edanRecordId") or fuente.get("id_open_access")
            if not ident:
                print(f"{oid}: sin identificador (ni edanRecordId ni id_open_access); se deja pendiente", flush=True)
                continue
            print(f"{oid}: consultando {ident}", flush=True)
            edan = ficha(ident)
            fuente["ficha_open_access"] = edan
            fuente["ficha_consultada"] = hoy
            json.dump(fuente, open(os.path.join(base, "fuente.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
            if "_fuente" not in edan:   # solo hace falta esperar si se usó la API con DEMO_KEY
                time.sleep(ESPERA_ENTRE)
        cont = edan.get("content", {})
        dnr = cont.get("descriptiveNonRepeating", {})
        ft = cont.get("freetext", {})
        info = {
            "nombre": edan.get("title", ""),
            "institucion": dnr.get("data_source", ""),
            "licencia": dnr.get("metadata_usage", {}).get("access", "desconocido"),
            "material": "; ".join(x["content"] for x in ft.get("physicalDescription", [])
                                  if x.get("label", "").lower() != "measurements")
                        or "; ".join(x["content"] for x in ft.get("medium", [])),
        }
        hechos[oid] = info
        with open(os.path.join(base, "licencia.txt"), "w", encoding="utf-8") as f:
            f.write(f"Objeto: {info['nombre']}\nInstitución: {info['institucion']}\n"
                    f"Registro: {fuente.get('edanRecordId') or fuente.get('id_open_access')} ({dnr.get('record_link', '')})\n"
                    f"Ficha 3D: {fuente['url_ficha_3d']}\n\n"
                    f"Derechos según la API Smithsonian Open Access "
                    f"(descriptiveNonRepeating.metadata_usage.access): {info['licencia']}\n"
                    f"Créditos: {'; '.join(x['content'] for x in ft.get('creditLine', []))}\n"
                    f"Identificador: {'; '.join(x['content'] for x in ft.get('identifier', []))}\n"
                    f"Fecha: {'; '.join(x['content'] for x in ft.get('date', []))}\n"
                    f"Medidas: {'; '.join(x['content'] for x in ft.get('physicalDescription', []) if x.get('label', '').lower() == 'measurements')}\n"
                    f"Consultado: {fuente.get('ficha_consultada', hoy)}\n")
        print(f"{oid}: {info['licencia']} | {info['nombre']} | {info['material']}", flush=True)
    for f in filas:
        f.update(hechos.get(f["id"], {}))
    with open(ruta_cat, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print("catalogo.csv actualizado")


if __name__ == "__main__":
    main()
