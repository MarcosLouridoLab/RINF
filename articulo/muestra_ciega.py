"""Muestra ciega de rasgos candidatos para la verificacion por un segundo anotador.

Uso (desde la raíz del repositorio):  python3 articulo/muestra_ciega.py
Toma al azar el 30 % de los rasgos de contraste (relieve, trazo, mancha) de cada objeto y tipo
(semilla 2026), genera una ficha por rasgo sin indicar objeto ni tipo, y escribe:
  anotacion/fichas/ficha_NNN.png      una ficha por rasgo
  anotacion/fichas_anotacion.pdf      las mismas fichas, 2 por pagina
  anotacion/hoja_anotador_1.xlsx      hoja de respuestas del primer anotador
  anotacion/hoja_anotador_2.xlsx      la misma hoja, para el segundo anotador
  anotacion/clave_muestra.csv         ficha -> objeto, id, tipo automatico (no se entrega a los anotadores)
No modifica nada de bloque_A/.
"""
import csv, math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

Image.MAX_IMAGE_PIXELS = None
RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OBJ = os.path.join(RAIZ, "bloque_A", "objetos")
SAL = os.path.join(RAIZ, "anotacion")
TIPOS = ("relieve", "trazo", "mancha")
FRACCION, SEMILLA, T = 0.30, 2026, 340


def fuente(n):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, n)
    return ImageFont.load_default()


def muestra():
    rng = random.Random(SEMILLA)
    elegidos = []
    for oid in sorted(os.listdir(OBJ)):
        filas = list(csv.DictReader(open(os.path.join(OBJ, oid, "rasgos", "rasgos_candidatos.csv"), encoding="utf-8")))
        for t in TIPOS:
            grupo = [f for f in filas if f["tipo"] == t]
            k = round(len(grupo) * FRACCION)
            elegidos += [dict(f, objeto=oid) for f in rng.sample(grupo, k)]
    rng.shuffle(elegidos)
    return elegidos


_cache = {}


def abrir(ruta, modo):
    if ruta not in _cache:
        if len(_cache) > 6:
            _cache.clear()
        _cache[ruta] = np.array(Image.open(ruta).convert(modo) if modo else Image.open(ruta))
    return _cache[ruta]


def ficha(f, n):
    oid, pieza, rid = f["objeto"], f["pieza"], int(f["id"])
    gt = abrir(os.path.join(OBJ, oid, "bake", "gt", pieza, "textura_original.png"), "RGB")
    nm = abrir(os.path.join(OBJ, oid, "bake", "gt", pieza, "normal_GT.png"), "RGB")
    et = abrir(os.path.join(OBJ, oid, "rasgos", pieza, "rasgos_etiquetas.png"), None)
    H, W = gt.shape[:2]
    s = W / et.shape[1]
    lado = int(min(700, max(140, 2.6 * max(float(f["w"]), float(f["h"])))))
    cx, cy = float(f["cx"]), float(f["cy"])
    x0 = int(min(max(cx - lado / 2, 0), et.shape[1] - lado)); y0 = int(min(max(cy - lado / 2, 0), et.shape[0] - lado))
    m = (et[y0:y0 + lado, x0:x0 + lado] == rid)
    m = Image.fromarray((m * 255).astype(np.uint8)).resize((T, T), Image.NEAREST)
    borde = Image.fromarray(np.array(m.filter(ImageFilter.MaxFilter(5))) ^ np.array(m))
    def rec(a):
        return Image.fromarray(a[int(y0 * s):int((y0 + lado) * s), int(x0 * s):int((x0 + lado) * s)]).resize((T, T), Image.LANCZOS)
    a, b = rec(gt), rec(gt)
    c = rec(nm)
    amarillo = Image.new("RGB", (T, T), (255, 214, 0))
    b.paste(amarillo, (0, 0), borde); c.paste(amarillo, (0, 0), borde)
    pad, cab = 12, 44
    lienzo = Image.new("RGB", (3 * T + 4 * pad, T + cab + 30), "white")
    d = ImageDraw.Draw(lienzo)
    d.text((pad, 10), f"Ficha {n:03d}", fill="black", font=fuente(24))
    for i, (im, txt) in enumerate(((a, "Color (albedo), sin marcar"), (b, "Color con el contorno del candidato"), (c, "Relieve (mapa de normales) con contorno"))):
        x = pad + i * (T + pad)
        lienzo.paste(im, (x, cab))
        d.text((x, cab + T + 6), txt, fill=(60, 60, 60), font=fuente(14))
    return lienzo


def hoja(ruta, n, quien):
    from openpyxl import Workbook
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.styles import Font, Alignment
    wb = Workbook(); ws = wb.active; ws.title = "Respuestas"
    ws.append(["Ficha", "¿Es un rasgo real? (Sí / No / Dudoso)", "Tipo (relieve / trazo / mancha / ninguno)", "Comentario"])
    for c in ws[1]:
        c.font = Font(bold=True); c.alignment = Alignment(wrap_text=True)
    for i in range(1, n + 1):
        ws.append([i, None, None, None])
    v1 = DataValidation(type="list", formula1='"Sí,No,Dudoso"', allow_blank=True)
    v2 = DataValidation(type="list", formula1='"relieve,trazo,mancha,ninguno"', allow_blank=True)
    ws.add_data_validation(v1); ws.add_data_validation(v2)
    v1.add(f"B2:B{n + 1}"); v2.add(f"C2:C{n + 1}")
    for col, w in zip("ABCD", (8, 22, 26, 50)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    info = wb.create_sheet("Anotador")
    info.append(["Nombre", quien]); info.append(["Fecha", ""])
    wb.save(ruta)


if __name__ == "__main__":
    os.makedirs(os.path.join(SAL, "fichas"), exist_ok=True)
    sel = muestra()
    paginas = []
    with open(os.path.join(SAL, "clave_muestra.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["ficha", "objeto", "pieza", "id", "tipo_automatico", "contraste_L_GT", "area_px"])
        for n, f in enumerate(sel, 1):
            im = ficha(f, n)
            im.save(os.path.join(SAL, "fichas", f"ficha_{n:03d}.png"))
            paginas.append(im)
            w.writerow([n, f["objeto"], f["pieza"], f["id"], f["tipo"], f["contraste_L_GT"], f["area_px"]])
    # PDF A4 apaisado, 2 fichas por pagina
    pw, ph = 1754, 1240
    hojas = []
    for i in range(0, len(paginas), 2):
        p = Image.new("RGB", (pw, ph), "white")
        for j, im in enumerate(paginas[i:i + 2]):
            r = min((pw - 80) / im.width, (ph / 2 - 40) / im.height)
            im2 = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
            p.paste(im2, ((pw - im2.width) // 2, 30 + j * ph // 2))
        hojas.append(p)
    hojas[0].save(os.path.join(SAL, "fichas_anotacion.pdf"), save_all=True, append_images=hojas[1:], resolution=150)
    hoja(os.path.join(SAL, "hoja_anotador_1.xlsx"), len(sel), "")
    hoja(os.path.join(SAL, "hoja_anotador_2.xlsx"), len(sel), "")
    from collections import Counter
    print(len(sel), Counter(f["tipo"] for f in sel), Counter(f["objeto"][:3] for f in sel))
