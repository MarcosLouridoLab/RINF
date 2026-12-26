"""Recortes comparativos en el UV original: GT | SOMB | RAW | GEN | SS | ATD.

Uso (desde la raíz del repositorio):
  python3 articulo/recortes.py candidatos
      -> hojas de contacto con los rasgos candidatos de cada objeto (luz direccional)
  python3 articulo/recortes.py final OBJ PIEZA CX CY LADO ILUM SALIDA
      -> tira de recortes a resolucion completa para una figura
No modifica nada de bloque_A/; solo lee y escribe en articulo/recortes/.
"""
import csv, os, sys
from PIL import Image, ImageDraw

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OBJ = os.path.join(RAIZ, "bloque_A", "objetos")
SAL = os.path.join(RAIZ, "articulo", "recortes")
CONDS = ["GT", "SOMB", "RAW", "GEN", "SS", "ATD"]


def ruta(oid, pieza, cond, ilum, n_piezas):
    b = os.path.join(OBJ, oid)
    if cond == "GT":
        return os.path.join(b, "bake", "gt", pieza, "textura_original.png")
    if cond in ("SOMB", "RAW"):
        return os.path.join(b, "bake", ilum, pieza, f"textura_{cond}.png")
    if cond == "GEN":
        return os.path.join(b, "bake", ilum, pieza, "textura_GENREC1536.png")
    if cond == "ATD" and ilum == "difusa":
        return ruta(oid, pieza, "RAW", ilum, n_piezas)
    suf = "" if n_piezas == 1 else "_" + pieza
    return os.path.join(b, "tratamientos", cond, f"textura_{cond}_{ilum}{suf}.png")


_cache = {}


def abrir(p):
    if p not in _cache:
        _cache.clear() if len(_cache) > 8 else None
        _cache[p] = Image.open(p).convert("RGB") if os.path.exists(p) else None
    return _cache[p]


def recorte(oid, pieza, cond, ilum, n, cx, cy, lado, tam, enmascarar=False):
    im = abrir(ruta(oid, pieza, cond, ilum, n))
    if im is None:
        return Image.new("RGB", (tam, tam), (60, 60, 60))
    W, H = im.size
    s = W / 4096.0
    x0, y0 = int((cx - lado / 2) * s), int((cy - lado / 2) * s)
    r = im.crop((x0, y0, x0 + int(lado * s), y0 + int(lado * s))).resize((tam, tam), Image.LANCZOS)
    if enmascarar:
        # misma zona visible en todas las condiciones: mascara de horneado de esa iluminacion
        m = Image.open(os.path.join(OBJ, oid, "bake", ilum, pieza, "mascara_bake.png")).convert("L")
        sm = m.size[0] / 4096.0
        mx, my = int((cx - lado / 2) * sm), int((cy - lado / 2) * sm)
        m = m.crop((mx, my, mx + int(lado * sm), my + int(lado * sm))).resize((tam, tam), Image.NEAREST)
        fondo = Image.new("RGB", (tam, tam), (255, 255, 255))
        r = Image.composite(r, fondo, m.point(lambda v: 255 if v > 127 else 0))
    return r


def piezas(oid):
    return sorted(d for d in os.listdir(os.path.join(OBJ, oid, "rasgos")) if os.path.isdir(os.path.join(OBJ, oid, "rasgos", d)))


def candidatos():
    os.makedirs(SAL, exist_ok=True)
    for oid in sorted(os.listdir(OBJ)):
        ps = piezas(oid)
        filas = list(csv.DictReader(open(os.path.join(OBJ, oid, "rasgos", "rasgos_candidatos.csv"))))
        filas = [f for f in filas if f["tipo"] != "detalle" and float(f["area_px"]) >= 250]
        filas.sort(key=lambda f: -abs(float(f["contraste_L_GT"])) * float(f["area_px"]) ** 0.5)
        elegidos = filas[:8]
        T = 180
        hoja = Image.new("RGB", (T * 6, (T + 16) * len(elegidos)), (20, 20, 20))
        d = ImageDraw.Draw(hoja)
        for i, f in enumerate(elegidos):
            lado = max(160, min(520, int(max(float(f["w"]), float(f["h"])) * 2.2)))
            for j, c in enumerate(CONDS):
                hoja.paste(recorte(oid, f["pieza"], c, "direccional", len(ps), float(f["cx"]), float(f["cy"]), lado, T), (j * T, i * (T + 16) + 16))
            d.text((4, i * (T + 16) + 2), f"{oid} {f['pieza'][-7:]} id{f['id']} {f['tipo']} C={f['contraste_L_GT']} cx={f['cx']} cy={f['cy']} lado={lado}", fill=(255, 230, 0))
        hoja.save(os.path.join(SAL, f"candidatos_{oid}.jpg"), quality=85)
        print("ok", oid, len(elegidos))


def final(oid, pieza, cx, cy, lado, ilum, salida):
    os.makedirs(SAL, exist_ok=True)
    n = len(piezas(oid))
    for c in CONDS:
        recorte(oid, pieza, c, ilum, n, cx, cy, lado, 600, True).save(os.path.join(SAL, f"{salida}_{ilum}_{c}.png"))
    print("ok", salida, ilum)


def fotos(oid, vista, salida):
    os.makedirs(SAL, exist_ok=True)
    for ilum in ("difusa", "direccional", "sol"):
        im = Image.open(os.path.join(OBJ, oid, "captura", ilum, "fotos", f"vista_{vista}.jpg"))
        im.thumbnail((1200, 1200))
        im.save(os.path.join(SAL, f"{salida}_{ilum}.jpg"), quality=92)
    print("ok fotos", oid, vista)


if __name__ == "__main__":
    if sys.argv[1] == "candidatos":
        candidatos()
    elif sys.argv[1] == "fotos":
        fotos(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        a = sys.argv[2:]
        final(a[0], a[1], float(a[2]), float(a[3]), int(a[4]), a[5], a[6])
