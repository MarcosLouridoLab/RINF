"""Concordancia entre anotadores sobre la muestra ciega y sensibilidad de los contrastes principales.

Uso (desde la raíz del repositorio):  python3 articulo/concordancia_anotadores.py
Lee anotacion/hoja_anotador_1.xlsx, anotacion/hoja_anotador_2.xlsx y anotacion/clave_muestra.csv.
Escribe anotacion/concordancia.csv, anotacion/sensibilidad_contrastes.csv y anotacion/h1_tipo_humano.csv.
  - kappa de Cohen (rasgo real si/no; tipo en 4 clases), con IC 95 % por bootstrap de fichas (4000, semilla 2026).
  - Contrastes de la Tabla 3 (mismo estimador que bloque_A/analisis/bootstrap_objetos.py: IP recortado a [-1, 2],
    media de medias de celda condicion x iluminacion x tipo) en tres subconjuntos de la muestra: todos los rasgos,
    rasgos reales por consenso y rasgos rechazados por algun anotador. IC 95 % por bootstrap de objetos.
"""
import csv, os, random
from collections import Counter
import numpy as np
import pandas as pd
import openpyxl

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AC = os.path.join(RAIZ, "anotacion")
IP = os.path.join(RAIZ, "resultados", "ip_bloque_A_por_rasgo.csv")
CONTRASTE, ILUMS, DS = ["relieve", "trazo", "mancha"], ["difusa", "direccional", "sol"], ["direccional", "sol"]
B, SEMILLA = 4000, 2026


def leer(f):
    ws = openpyxl.load_workbook(f)["Respuestas"]
    return {int(r[0].value): (r[1].value, r[2].value or "ninguno") for r in ws.iter_rows(min_row=2)}


def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n / n
    return po, (po - pe) / (1 - pe)


def kappa_ic(a, b):
    rng = random.Random(SEMILLA); idx = range(len(a)); ks = []
    for _ in range(B):
        s = [rng.choice(idx) for _ in idx]
        ks.append(kappa([a[i] for i in s], [b[i] for i in s])[1])
    return np.percentile(ks, [2.5, 97.5])


CONTRASTES = {
    "Direccional - difusa (sin tratar, H2)": (("RAW", ["direccional"]), ("RAW", ["difusa"])),
    "Solar - difusa (sin tratar, H2)": (("RAW", ["sol"]), ("RAW", ["difusa"])),
    "Solo sombra - sin tratar": (("SOMB", ILUMS), ("RAW", ILUMS)),
    "IA generativa - sin tratar": (("GENREC1536", ILUMS), ("RAW", ILUMS)),
    "Filtro - sin tratar": (("SS", ILUMS), ("RAW", ILUMS)),
    "Trazos - sin tratar (dir+sol)": (("ATD", DS), ("RAW", DS)),
    "Trazos - filtro (dir+sol)": (("ATD", DS), ("SS", DS)),
    "Trazos - IA generativa (dir+sol)": (("ATD", DS), ("GENREC1536", DS)),
}


def contrastes(r):
    mc = r.groupby(["condicion", "iluminacion", "tipo"]).y.mean()
    def media(c, ils):
        v = [mc.get((c, il, t), np.nan) for il in ils for t in CONTRASTE]
        return np.nanmean(v)
    return {k: media(a, ia) - media(b, ib) for k, ((a, ia), (b, ib)) in CONTRASTES.items()}


def con_ic(r):
    est = contrastes(r); objs = sorted(r.objeto.unique()); rng = np.random.default_rng(SEMILLA)
    reps = {k: [] for k in est}
    grupos = {o: g for o, g in r.groupby("objeto")}
    for _ in range(B):
        m = pd.concat([grupos[o] for o in rng.choice(objs, len(objs))])
        for k, v in contrastes(m).items():
            reps[k].append(v)
    return {k: (est[k], *np.nanpercentile(reps[k], [2.5, 97.5])) for k in est}


if __name__ == "__main__":
    M = leer(os.path.join(AC, "hoja_anotador_1.xlsx"))
    A = leer(os.path.join(AC, "hoja_anotador_2.xlsx"))
    K = {int(f["ficha"]): f for f in csv.DictReader(open(os.path.join(AC, "clave_muestra.csv"), encoding="utf-8"))}
    ids = sorted(K)
    filas = []
    for nom, j in (("Rasgo real (si/no)", 0), ("Tipo (relieve/trazo/mancha/ninguno)", 1)):
        a, b = [M[i][j] for i in ids], [A[i][j] for i in ids]
        po, k = kappa(a, b); lo, hi = kappa_ic(a, b)
        filas.append([nom, len(ids), round(po, 3), round(k, 3), round(lo, 3), round(hi, 3)])
    for nom, L in (("Anotador 1", M), ("Anotador 2", A)):
        si = [i for i in ids if L[i][0] == "Sí"]
        filas.append([f"{nom}: rasgos reales", len(ids), round(len(si) / len(ids), 3), "", "", ""])
        filas.append([f"{nom}: tipo humano = tipo automatico (entre sus Si)", len(si),
                      round(sum(L[i][1] == K[i]["tipo_automatico"] for i in si) / len(si), 3), "", "", ""])
        for t in CONTRASTE:
            sub = [i for i in ids if K[i]["tipo_automatico"] == t]
            filas.append([f"{nom}: reales entre candidatos '{t}'", len(sub), round(sum(L[i][0] == "Sí" for i in sub) / len(sub), 3), "", "", ""])
    cons = {i for i in ids if M[i][0] == "Sí" and A[i][0] == "Sí"}
    filas.append(["Reales por consenso (ambos Si)", len(ids), round(len(cons) / len(ids), 3), "", "", ""])
    with open(os.path.join(AC, "concordancia.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["medida", "n", "acuerdo_o_proporcion", "kappa", "kappa_ic95_inf", "kappa_ic95_sup"]); w.writerows(filas)
    for f in filas:
        print(f)

    r = pd.read_csv(IP)
    r = r[r.IP.notna() & r.tipo.isin(CONTRASTE)].copy()
    r["y"] = r.IP.clip(-1, 2)
    clave = {(K[i]["objeto"], int(K[i]["id"])): i for i in ids}
    r["ficha"] = [clave.get((o, int(d))) for o, d in zip(r.objeto, r.id)]
    r = r[r.ficha.notna()]
    subs = {"muestra completa": r, "reales por consenso": r[r.ficha.isin(cons)], "rechazados por algun anotador": r[~r.ficha.isin(cons)]}
    out = []
    for nom, s in subs.items():
        n = s[["objeto", "id"]].drop_duplicates().shape[0]
        for k, (e, lo, hi) in con_ic(s).items():
            out.append([nom, n, k, round(e, 3), round(lo, 3), round(hi, 3)])
            print(nom, n, k, round(e, 3), round(lo, 3), round(hi, 3))
    with open(os.path.join(AC, "sensibilidad_contrastes.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["subconjunto", "n_rasgos_con_IP", "contraste", "dIP", "ic95_inf", "ic95_sup"]); w.writerows(out)

    # H1 con el tipo asignado por consenso humano (ambos Si y mismo tipo)
    tipo_h = {i: M[i][1] for i in ids if M[i][0] == "Sí" and A[i][0] == "Sí" and M[i][1] == A[i][1]}
    h = r[r.ficha.isin(tipo_h)].copy()
    h["tipo"] = h.ficha.map(tipo_h)
    h = h[h.tipo.isin(CONTRASTE)]
    def h1(s):
        out = {}
        for c in ("RAW", "GENREC1536", "SS", "ATD"):
            ils = DS if c == "ATD" else ILUMS
            d = s[s.iluminacion.isin(ils)]
            w = d.pivot_table(index=["objeto", "id", "tipo", "iluminacion"], columns="condicion", values="y").reset_index()
            v = w[c] if c == "RAW" else w[c] - w["RAW"]
            g = pd.DataFrame({"tipo": w.tipo, "v": v}).dropna()
            out[c] = g[g.tipo == "relieve"].v.mean() - g[g.tipo != "relieve"].v.mean()
        return out
    est = h1(h); rng = np.random.default_rng(SEMILLA); objs = sorted(h.objeto.unique())
    grupos = {o: g for o, g in h.groupby("objeto")}; reps = {k: [] for k in est}
    for _ in range(B):
        for k, v in h1(pd.concat([grupos[o] for o in rng.choice(objs, len(objs))])).items():
            reps[k].append(v)
    n_rel = h[h.tipo == "relieve"][["objeto", "id"]].drop_duplicates().shape[0]
    n_cro = h[h.tipo != "relieve"][["objeto", "id"]].drop_duplicates().shape[0]
    with open(os.path.join(AC, "h1_tipo_humano.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["condicion", "n_relieve", "n_cromaticos", "H1_relieve_menos_cromaticos", "ic95_inf", "ic95_sup"])
        for k in est:
            lo, hi = np.nanpercentile(reps[k], [2.5, 97.5])
            w.writerow([k, n_rel, n_cro, round(est[k], 3), round(lo, 3), round(hi, 3)])
            print("H1 tipo humano", k, n_rel, n_cro, round(est[k], 3), round(lo, 3), round(hi, 3))
