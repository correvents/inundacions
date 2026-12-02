"""Tanques i murs de parcel·la a la simulació 2D (opció --tanques de simula_2d.py).

Cada tram de tanca (scripts/tanques.py, Release tanques-cat) tanca les cares de la reixa que travessa. Per saber quina part
de cada cara queda tancada, la cara entre dues cel·les veïnes es mostreja amb k línies paral·leles que van d'un centre de
cel·la a l'altre (separades ~0,5 m); la fracció tancada w és la part d'aquestes línies que talla alguna tanca. Així una
tanca contínua no deixa escapar l'aigua per cap camí de cel·la a cel·la, i una porta de 4 m en una cara de 5 m la deixa
mig oberta. A la part tancada de la cara, l'aigua només passa per sobre la tanca: cresta = max(z1, z2) + alçada.

A la sim: la part oberta (1 - w) segueix amb l'esquema normal (pas_temps amb psx·(1-w)); la part tancada té el seu propi
cabal unitari, amb la mateixa equació inercial però amb el fons a la cresta (pas_cresta)."""
import gzip, json
from pathlib import Path
import numpy as np
from numba import njit

URL = "https://github.com/correvents/inundacions/releases/download/tanques-cat/tanques_{}.json.gz"
IDX = Path("data/catalunya/tanques/municipis.json")
IDX_CAD = Path("data/catalunya/cadastre/municipis.json")
G = 9.81


def fitxers_domini(tr, nf, nc, dx, carpeta="/tmp/tanques"):
    """Baixa de la Release tanques-cat els municipis que toquen el domini (índex de tanques o, si no n'hi ha, el del Cadastre)."""
    import requests
    idx = json.loads((IDX if IDX.exists() else IDX_CAD).read_text())
    x0, y1, x1, y0 = tr.c, tr.f, tr.c + nc * dx, tr.f - nf * dx
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    out = []
    for codi, v in idx.items():
        b = v["bbox"]
        if b[0] > x1 or b[2] < x0 or b[1] > y1 or b[3] < y0:
            continue
        f = Path(carpeta) / f"tanques_{codi}.json.gz"
        if not f.exists():
            r = requests.get(URL.format(codi), timeout=180)
            if r.status_code != 200:
                print(f"Tanques {codi}: no hi són a la Release ({r.status_code})"); continue
            f.write_bytes(r.content)
        out.append(str(f))
    return out


def segments(fitxers, tipus=(0, 1)):
    """Matriu (n, 4) x0 y0 x1 y1 de tots els segments de tanca, i el resum de cada fitxer."""
    segs, resum = [], {}
    for f in fitxers:
        j = json.loads(gzip.open(f, "rt").read())
        for t, cs in j["trams"]:
            if t in tipus and len(cs) >= 2:
                c = np.asarray(cs, dtype=float)
                segs.append(np.hstack([c[:-1], c[1:]]))
        resum[Path(f).name] = j.get("resum")
    return (np.vstack(segs) if segs else np.zeros((0, 4))), resum


def _creuaments(a0, b0, a1, b1, origen_a, signe_a, origen_b, signe_b, dx, s, n_lin, n_cares):
    """Talls dels segments amb les línies de mostreig a = origen_a + signe_a·(g+0,5)·s (g = 0..n_lin-1).
    Torna (g, cara) únics; la cara és entre els centres de cel·la que envolten la coordenada b del tall."""
    u0 = (a0 - origen_a) * signe_a / s - 0.5                   # posició en unitats de línia
    u1 = (a1 - origen_a) * signe_a / s - 0.5
    lo, hi = np.minimum(u0, u1), np.maximum(u0, u1)
    g0 = np.ceil(lo).astype(np.int64); g1 = np.floor(hi).astype(np.int64)
    ok = (g1 >= g0) & (u1 != u0)
    g0, g1, u0, u1, b0_, b1_ = g0[ok], g1[ok], u0[ok], u1[ok], b0[ok], b1[ok]
    n = g1 - g0 + 1
    rep = np.repeat(np.arange(len(n)), n)
    g = np.repeat(g0, n) + (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n))
    f = (g - u0[rep]) / (u1[rep] - u0[rep])
    b = b0_[rep] + f * (b1_[rep] - b0_[rep])
    cara = np.floor((b - origen_b) * signe_b / dx - 0.5).astype(np.int64)
    v = (g >= 0) & (g < n_lin) & (cara >= 0) & (cara < n_cares)
    return np.unique(np.column_stack([g[v], cara[v]]), axis=0)


def fraccions(segs, tr, nf, nc, dx, mostra=0.5):
    """Fracció tancada de cada cara est (wx) i sud (wy)."""
    k = max(int(round(dx / mostra)), 1)
    s = dx / k
    x0, y0, x1, y1 = segs.T
    wx = np.zeros((nf, nc)); wy = np.zeros((nf, nc))
    if len(segs):
        # cares est: línies horitzontals y = tr.f - (g+0,5)·s, fila g//k; cara j entre els centres j i j+1
        p = _creuaments(y0, x0, y1, x1, tr.f, -1, tr.c, 1, dx, s, nf * k, nc - 1)
        np.add.at(wx, (p[:, 0] // k, p[:, 1]), 1.0 / k)
        # cares sud: línies verticals x = tr.c + (g+0,5)·s, columna g//k; cara i entre els centres i i i+1
        p = _creuaments(x0, y0, x1, y1, tr.c, 1, tr.f, -1, dx, s, nc * k, nf - 1)
        np.add.at(wy, (p[:, 1], p[:, 0] // k), 1.0 / k)
    return np.minimum(wx, 1.0), np.minimum(wy, 1.0), k


def prepara(fitxers, tr, nf, nc, dx, z, actiu, psx, psy, alcada=1.0, tipus=(0, 1)):
    """Torna psx i psy oberts (psx·(1-w)), els de la part tancada (psx·w), les crestes i el resum."""
    segs, res_f = segments(fitxers, tipus)
    wx, wy, k = fraccions(segs, tr, nf, nc, dx)
    wx[:, -1] = 0; wy[-1, :] = 0
    cx = np.full((nf, nc), 1e9); cy = np.full((nf, nc), 1e9)
    cx[:, :-1] = np.maximum(z[:, :-1], z[:, 1:]) + alcada
    cy[:-1, :] = np.maximum(z[:-1, :], z[1:, :]) + alcada
    psx_t, psy_t = psx * wx, psy * wy
    psx_o, psy_o = psx * (1 - wx), psy * (1 - wy)
    tanc_x, tanc_y = psx_t > 0, psy_t > 0
    res = {"font": "tanques estimades amb el Cadastre (scripts/tanques.py, Release tanques-cat)", "fitxers": list(res_f),
           "segments": int(len(segs)), "alcada_m": alcada, "tipus": [["façana", "mitgera"][t] for t in tipus],
           "mostres_per_cara": k, "cares_amb_tanca": int(tanc_x.sum() + tanc_y.sum()),
           "cares_tancades_del_tot": int((wx >= 0.999).sum() + (wy >= 0.999).sum()),
           "longitud_tancada_km": round(float((psx_t.sum() + psy_t.sum()) * dx / 1000), 1)}
    print(f"Tanques: {res['segments']} segments, {res['cares_amb_tanca']} cares amb tanca ({res['cares_tancades_del_tot']} del tot), "
          f"{res['longitud_tancada_km']} km de cara tancada, alçada {alcada} m")
    return psx_o, psy_o, psx_t, psy_t, cx, cy, res


@njit(cache=True)
def pas_cresta(z, h, qx, qy, n, dx, dt, actiu, ptx, pty, cx, cy, phi):
    """Part tancada de les cares: l'aigua passa per sobre la tanca (fons a la cresta cx/cy). Mateixa equació que pas_temps."""
    nf, nc = z.shape
    for i in range(nf):
        for j in range(nc - 1):
            if ptx[i, j] == 0.0 or not (actiu[i, j] or actiu[i, j + 1]):
                qx[i, j] = 0.0; continue
            eta1, eta2 = z[i, j] + h[i, j], z[i, j + 1] + h[i, j + 1]
            hf = max(eta1, eta2) - cx[i, j]
            if hf <= 1e-3:
                qx[i, j] = 0.0; continue
            nn = 0.5 * (n[i, j] + n[i, j + 1])
            s = (eta2 - eta1) / dx
            q = (qx[i, j] - G * hf * dt * s) / (1 + G * dt * nn * nn * abs(qx[i, j]) / hf ** (7 / 3))
            qmax = hf * np.sqrt(G * hf)
            qx[i, j] = min(max(q, -qmax), qmax)
    for i in range(nf - 1):
        for j in range(nc):
            if pty[i, j] == 0.0 or not (actiu[i, j] or actiu[i + 1, j]):
                qy[i, j] = 0.0; continue
            eta1, eta2 = z[i, j] + h[i, j], z[i + 1, j] + h[i + 1, j]
            hf = max(eta1, eta2) - cy[i, j]
            if hf <= 1e-3:
                qy[i, j] = 0.0; continue
            nn = 0.5 * (n[i, j] + n[i + 1, j])
            s = (eta2 - eta1) / dx
            q = (qy[i, j] - G * hf * dt * s) / (1 + G * dt * nn * nn * abs(qy[i, j]) / hf ** (7 / 3))
            qmax = hf * np.sqrt(G * hf)
            qy[i, j] = min(max(q, -qmax), qmax)
    for i in range(nf):
        for j in range(nc):
            if not actiu[i, j]:
                continue
            ent = 0.0
            if j > 0: ent += ptx[i, j - 1] * qx[i, j - 1]
            if j < nc - 1: ent -= ptx[i, j] * qx[i, j]
            if i > 0: ent += pty[i - 1, j] * qy[i - 1, j]
            if i < nf - 1: ent -= pty[i, j] * qy[i, j]
            if ent != 0.0:
                h[i, j] = max(h[i, j] + dt * ent / (dx * phi[i, j]), 0.0)
