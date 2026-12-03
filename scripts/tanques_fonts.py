#!/usr/bin/env python3
"""Quina font detecta millor les tanques i murs de parcel·la? Comparació a una zona de prova (Olot, 3/12/2026).

Fonts:
  - Cadastre: tanques estimades amb els límits de parcel·la (scripts/tanques.py, Release `tanques-cat`).
  - RTL: Referència Topogràfica Local de l'ICGC (1:1.000, 333 municipis). Capa `_300_construccions_l`, tipus `tan`
    (tancament: mur, tàpia, filat, tanca, tanca de vegetació) i `mco` (mur de contenció). Es fa servir de referència.
  - LiDAR Territorial ICGC 2021-2023 (núvol de punts, fulls d'1 km, LAZ): `redueix` en treu els punts que fan falta.
  - Ortofoto ICGC 25 cm (WMS, blocs de 500 m en JPEG): només per als mapes i la revisió a ull.

Subordres:
  redueix  full.laz sortida/              LiDAR -> npz (MDT 0,5 m, punts no terreny a 0,2-4 m, comptes de terra a 0,25 m)
  compara  --rtl rtl.gpkg --cadastre tanques_MMMMM.json.gz --lidar sortida/*.npz [--sortida dir]
  mapa     --rtl ... --cadastre ... --lidar ... --orto dir --caixa x0 y0 mida --png fitxer.png [--titol ...]

`redueix` necessita laspy[lazrs] i scipy; la resta, geopandas, pyogrio, scipy, scikit-image i matplotlib.
L'informe és a informes/tanques_fonts.md."""
import argparse, glob, gzip, json, sys
from pathlib import Path
import numpy as np

OPAC = ['tan_mur', 'tan_tap']
TANCA = ['tan_mur', 'tan_tap', 'tan_fil', 'tan_veg', 'tan_tan']
REF = {'tan_mur': 'opac', 'tan_tap': 'opac', 'mco_obr': 'contenció', 'tan_fil': 'permeable', 'tan_tan': 'permeable',
       'tan_veg': 'vegetació'}


# ----------------------------------------------------------------------------------------------- LiDAR: reducció
def redueix(laz, sort, R=0.5, R2=0.25):
    """Full LAZ -> npz. Passada 1: MDT 0,5 m amb el terreny (classes 2 i 8). Passada 2: punts de les classes 1, 3, 4, 5,
    75 i 76 a 0,2-4 m sobre el terreny, amb NDVI i retorns. També compta, a 0,25 m, els punts que toquen terra."""
    import laspy
    from scipy import ndimage
    sort = Path(sort); sort.mkdir(parents=True, exist_ok=True)
    bk = laspy.LazBackend.LazrsParallel
    with laspy.open(laz, laz_backend=bk) as f:
        x0 = float(np.floor(f.header.mins[0] / 1000) * 1000); y0 = float(np.floor(f.header.mins[1] / 1000) * 1000)
    n = int(1000 / R); n2 = int(1000 / R2)
    s = np.zeros(n * n); c = np.zeros(n * n); nt = np.zeros(n2 * n2); na = np.zeros(n2 * n2)
    with laspy.open(laz, laz_backend=bk) as f:
        for ch in f.chunk_iterator(5_000_000):
            x = np.asarray(ch.x); y = np.asarray(ch.y); z = np.asarray(ch.z); cl = np.asarray(ch.classification)
            i = np.clip(((y0 + 1000 - y) / R).astype(np.int64), 0, n - 1); j = np.clip(((x - x0) / R).astype(np.int64), 0, n - 1)
            g = (cl == 2) | (cl == 8)
            s += np.bincount(i[g] * n + j[g], weights=z[g], minlength=n * n); c += np.bincount(i[g] * n + j[g], minlength=n * n)
            i2 = np.clip(((y0 + 1000 - y) / R2).astype(np.int64), 0, n2 - 1); j2 = np.clip(((x - x0) / R2).astype(np.int64), 0, n2 - 1)
            ok = (cl != 7) & (cl != 18); t = g | (cl == 75)
            nt += np.bincount(i2[t] * n2 + j2[t], minlength=n2 * n2); na += np.bincount(i2[ok] * n2 + j2[ok], minlength=n2 * n2)
    dem = np.where(c > 0, s / np.maximum(c, 1), np.nan).reshape(n, n)
    if np.isnan(dem).any():
        _, (ii, jj) = ndimage.distance_transform_edt(np.isnan(dem), return_indices=True)
        dem = dem[ii, jj]
    parts = {k: [] for k in ("x", "y", "hag", "cls", "ret", "ndvi", "inten")}
    with laspy.open(laz, laz_backend=bk) as f:
        for ch in f.chunk_iterator(5_000_000):
            cl = np.asarray(ch.classification); m = np.isin(cl, (1, 3, 4, 5, 75, 76))
            if not m.any():
                continue
            x = np.asarray(ch.x)[m]; y = np.asarray(ch.y)[m]; z = np.asarray(ch.z)[m]
            i = np.clip(((y0 + 1000 - y) / R).astype(np.int64), 0, n - 1); j = np.clip(((x - x0) / R).astype(np.int64), 0, n - 1)
            hag = z - dem[i, j]; k = (hag > 0.2) & (hag < 4.0)
            if not k.any():
                continue
            red = np.asarray(ch.red)[m][k].astype(float); nir = np.asarray(ch.nir)[m][k].astype(float)
            parts["x"].append((x[k] - x0).astype(np.float32)); parts["y"].append((y[k] - y0).astype(np.float32))
            parts["hag"].append(np.round(hag[k] * 100).astype(np.int16)); parts["cls"].append(cl[m][k].astype(np.uint8))
            parts["ret"].append(np.asarray(ch.return_number)[m][k].astype(np.uint8) * 16 + np.asarray(ch.number_of_returns)[m][k].astype(np.uint8))
            parts["ndvi"].append(np.round(100 * (nir - red) / np.maximum(nir + red, 1)).astype(np.int8))
            parts["inten"].append(np.asarray(ch.intensity)[m][k].astype(np.uint16))
    out = {k: np.concatenate(v) for k, v in parts.items()}
    np.savez_compressed(sort / f"{Path(laz).stem}.npz", x0=x0, y0=y0, dem=dem.astype(np.float32),
                        nterra25=nt.reshape(n2, n2).astype(np.uint16), ntot25=na.reshape(n2, n2).astype(np.uint16), **out)
    print(Path(laz).stem, len(out["x"]), "punts a 0,2-4 m", flush=True)


# ----------------------------------------------------------------------------------------------- lectura de fonts
def rtl_linies(gpkg, bbox=None):
    import pyogrio
    g = pyogrio.read_dataframe(gpkg, layer='_300_construccions_l', bbox=bbox)
    g['cat'] = g.tipus + '_' + g.subtipus
    return g


def rtl_illes(gpkg, bbox=None, buf=3):
    import pyogrio
    p = pyogrio.read_dataframe(gpkg, layer='_560_construccions_p', bbox=bbox)
    return p[p.tipus == 'ill'].buffer(buf).union_all()


def cadastre(fitxer, bbox=None):
    import geopandas as gpd
    from shapely.geometry import LineString
    d = json.load(gzip.open(fitxer))
    rows = [(d['tipus'][t], LineString(c)) for t, c in d['trams'] if len(c) > 1]
    g = gpd.GeoDataFrame({'cat': [r[0] for r in rows]}, geometry=[r[1] for r in rows], crs=25831)
    portes = np.array([p[:2] for p in d['portes']]).reshape(-1, 2); orig = np.array([p[2] for p in d['portes']], int)
    if bbox is not None:
        g = g.cx[bbox[0]:bbox[2], bbox[1]:bbox[3]]
        k = (portes[:, 0] >= bbox[0]) & (portes[:, 0] <= bbox[2]) & (portes[:, 1] >= bbox[1]) & (portes[:, 1] <= bbox[3])
        portes, orig = portes[k], orig[k]
    return g, portes, orig


def densifica(geoms, pas=0.5):
    """Punts cada `pas` m al llarg de les línies. Torna (xy, índex de la geometria)."""
    pts, idx = [], []
    for i, g in enumerate(geoms):
        for p in getattr(g, 'geoms', [g]):
            if p.is_empty or p.length <= 0:
                continue
            s = np.arange(pas / 2, p.length, pas)
            if len(s):
                pts.append(np.array([p.interpolate(v).coords[0][:2] for v in s])); idx.append(np.full(len(s), i))
    return (np.concatenate(pts) if pts else np.empty((0, 2))), (np.concatenate(idx) if idx else np.empty(0, int))


def dins(xy, zona):
    import shapely
    return shapely.contains_xy(zona, xy[:, 0], xy[:, 1])


def distancia(a, b):
    from scipy.spatial import cKDTree
    return cKDTree(b).query(a)[0] if len(b) else np.full(len(a), np.inf)


class Lidar:
    """Punts reduïts (`redueix`) de diversos fulls."""
    def __init__(self, fitxers):
        from scipy.spatial import cKDTree
        P = {k: [] for k in ('X', 'Y', 'H', 'C', 'N')}
        self.rasters = []
        for f in fitxers:
            d = np.load(f); x0, y0 = float(d['x0']), float(d['y0'])
            P['X'].append(d['x'] + x0); P['Y'].append(d['y'] + y0); P['H'].append(d['hag'] / 100)
            P['C'].append(d['cls']); P['N'].append(d['ndvi'].astype(np.int16))
            self.rasters.append((x0, y0, d['nterra25'], d['ntot25']))
        for k, v in P.items():
            setattr(self, k, np.concatenate(v))
        self.tree = cKDTree(np.c_[self.X, self.Y])

    def terra_frac(self, xy):
        nt = np.zeros(len(xy)); na = np.zeros(len(xy))
        for x0, y0, t25, a25 in self.rasters:
            k = (xy[:, 0] >= x0) & (xy[:, 0] < x0 + 1000) & (xy[:, 1] >= y0) & (xy[:, 1] < y0 + 1000)
            i = np.clip(((y0 + 1000 - xy[k, 1]) / 0.25).astype(int), 0, 3999); j = np.clip(((xy[k, 0] - x0) / 0.25).astype(int), 0, 3999)
            nt[k] = t25[i, j]; na[k] = a25[i, j]
        return np.where(na > 0, nt / np.maximum(na, 1), np.nan)

    def perfil(self, xy, r=0.3, ndvi_dur=15):
        """Per cada punt de mostreig: punts elevats (0,4-3 m, no façana), punts durs (NDVI < 0,15), alçada p90 dels
        durs, NDVI mitjà dels elevats i fracció de punts que toquen terra."""
        res = self.tree.query_ball_point(xy, r)
        ne = np.zeros(len(xy)); nd = np.zeros(len(xy)); h = np.full(len(xy), np.nan); hv = np.full(len(xy), np.nan)
        nv = np.full(len(xy), np.nan)
        for q, ids in enumerate(res):
            if not ids:
                continue
            ids = np.asarray(ids); hh = self.H[ids]
            e = (hh >= 0.4) & (hh <= 3.0) & (self.C[ids] != 76)
            if not e.any():
                continue
            dur = e & (self.N[ids] < ndvi_dur)
            ne[q] = e.sum(); nd[q] = dur.sum(); hv[q] = np.percentile(hh[e], 90); nv[q] = np.median(self.N[ids][e])
            if dur.any():
                h[q] = np.percentile(hh[dur], 90)
        return dict(ne=ne, nd=nd, h=h, hv=hv, ndvi=nv, tf=self.terra_frac(xy))


def trossos(gdf, L=5.0):
    import geopandas as gpd
    from shapely.ops import substring
    rows = []
    for c, geom in zip(gdf['cat'].values, gdf.geometry.values):
        for p in getattr(geom, 'geoms', [geom]):
            n = max(1, int(round(p.length / L)))
            for k in range(n):
                s = substring(p, k * p.length / n, (k + 1) * p.length / n)
                if s.length > 0.5:
                    rows.append((c, s))
    return gpd.GeoDataFrame({'cat': [r[0] for r in rows]}, geometry=[r[1] for r in rows], crs=25831)


def indicadors(seg, Ld):
    """Indicadors LiDAR de cada tros (mostreig cada 0,5 m, radi 0,3 m)."""
    import pandas as pd
    xy, ii = densifica(seg.geometry.values, 0.5)
    p = Ld.perfil(xy)
    df = pd.DataFrame({'i': ii, 'elev': p['ne'] > 0, 'dur': p['nd'] > 0, 'dens': p['ne'], 'h': p['h'], 'hv': p['hv'],
                       'tf': p['tf'], 'ndvi': p['ndvi']})
    a = df.groupby('i').agg(n=('elev', 'size'), f_elev=('elev', 'mean'), f_dur=('dur', 'mean'), dens=('dens', 'mean'),
                            h=('h', 'median'), hv=('hv', 'median'), tf=('tf', 'mean'), ndvi=('ndvi', 'median'))
    return seg.join(a, how='left')


def classe_lidar(s):
    """Regla simple per a un tros: què hi ha dret segons el LiDAR."""
    if not (s.n >= 2) or np.isnan(s.f_elev):
        return 'sense dades'
    if s.f_elev < 0.15:
        return 'res'
    nd = 0 if np.isnan(s.ndvi) else s.ndvi
    tf = 0.5 if np.isnan(s.tf) else s.tf
    if nd <= 15 and tf <= 0.6:
        return 'opac'
    if nd > 15 and tf < 0.3:
        return 'vegetació'
    return 'permeable'


def detecta(npz, R=0.25, ndvi_dur=15, min_len=4.0, max_amp=1.0, veg=False):
    """Detecció només amb el LiDAR: cel·les de 0,25 m amb punts elevats (durs o de vegetació), closing de 0,5 m, i es
    guarden els components allargats i prims (esquelet >= 4 m, amplada <= 1 m). Torna (x, y, alçada) de l'esquelet."""
    from scipy import ndimage
    from skimage.morphology import skeletonize, disk, closing
    d = np.load(npz); x0, y0 = float(d['x0']), float(d['y0'])
    H = d['hag'] / 100; C = d['cls']; N = d['ndvi'].astype(int)
    e = (H >= 0.4) & (H <= 3.0) & (C != 76)
    m = e & ((N >= ndvi_dur) if veg else (N < ndvi_dur))
    n = int(1000 / R)
    i = np.clip(((1000 - d['y'][m]) / R).astype(int), 0, n - 1); j = np.clip((d['x'][m] / R).astype(int), 0, n - 1)
    cnt = np.bincount(i * n + j, minlength=n * n).reshape(n, n)
    hmax = np.zeros(n * n); np.maximum.at(hmax, i * n + j, H[m]); hmax = hmax.reshape(n, n)
    b = closing(cnt >= (2 if veg else 1), disk(2))
    lab, nl = ndimage.label(b, structure=np.ones((3, 3)))
    sk = skeletonize(b)
    idx = np.arange(1, nl + 1)
    area = ndimage.sum(b, lab, index=idx); slen = ndimage.sum(sk, lab, index=idx) * R
    bo = np.zeros(nl + 1, bool); bo[1:] = (slen >= min_len) & (area * R * R / np.maximum(slen, R) <= max_amp)
    ii, jj = np.nonzero(sk & bo[lab])
    hm = ndimage.maximum_filter(hmax, size=3)
    return np.c_[x0 + (jj + 0.5) * R, y0 + 1000 - (ii + 0.5) * R, hm[ii, jj]]


# ----------------------------------------------------------------------------------------------- comparació
def compara(a):
    import pandas as pd, shapely
    fs = sorted(sum((glob.glob(p) for p in a.lidar), []))
    caixes = []
    for f in fs:
        d = np.load(f); caixes.append(shapely.geometry.box(float(d['x0']), float(d['y0']), float(d['x0']) + 1000, float(d['y0']) + 1000))
    zona_f = shapely.union_all(caixes).buffer(-5)
    zona = rtl_illes(a.rtl, zona_f.bounds).intersection(zona_f)
    print(f"Zona: illes urbanes de la RTL (+3 m) dins dels {len(fs)} fulls LiDAR: {zona.area / 1e4:.0f} ha")
    r = rtl_linies(a.rtl, zona_f.bounds).clip(zona)
    cad, portes, orig = cadastre(a.cadastre, zona_f.bounds); cad = cad.clip(zona)
    xr, ir = densifica(r.geometry.values); cr = r.cat.values[ir]
    xc, ic = densifica(cad.geometry.values)
    print('RTL a la zona (km):', {k: round((cr == k).sum() * 0.5 / 1000, 1) for k in TANCA + ['mco_obr']})
    print(f'Cadastre a la zona: {len(xc) * 0.5 / 1000:.1f} km')
    # 1. Cadastre vs RTL
    d = distancia(xr, xc)
    barr = np.isin(cr, TANCA + ['mco_obr', 'bar_nap']); opac = np.isin(cr, OPAC)
    for tol in (1, 2):
        rec = {k: round(float(np.mean(d[cr == k] <= tol)), 2) for k in TANCA + ['mco_obr'] if (cr == k).any()}
        print(f'Cadastre, ±{tol} m: troba {np.mean(d[opac] <= tol):.0%} dels murs i tàpies RTL; per tipus {rec}; '
              f'el {np.mean(distancia(xc, xr[barr]) <= tol):.0%} de les seves línies són un tancament RTL '
              f'({np.mean(distancia(xc, xr[opac]) <= tol):.0%} opac)')
    # 2. LiDAR sol
    P = np.concatenate([detecta(f) for f in fs]); P = P[dins(P[:, :2], zona)]
    Q = np.concatenate([detecta(f, veg=True) for f in fs]); Q = Q[dins(Q[:, :2], zona)]
    dP = distancia(xr, P[:, :2]); dQ = distancia(xr, Q[:, :2])
    for tol in (1, 2):
        print(f'LiDAR sol, ±{tol} m: troba {np.mean(np.minimum(dP, dQ)[opac] <= tol):.0%} dels murs i tàpies RTL; '
              f'el {np.mean(distancia(P[:, :2], xr[barr]) <= tol):.0%} dels murs que detecta són un tancament RTL '
              f'({len(P) * 0.25 / 1000:.0f} km de murs i {len(Q) * 0.25 / 1000:.0f} km de bardisses detectats)')
    # 3. LiDAR sobre les línies: tipus i alçada
    Ld = Lidar(fs)
    rt = r[r.cat.isin(list(REF))]
    sr = indicadors(trossos(rt), Ld); sr['ref'] = sr.cat.map(REF); sr['L'] = sr.length
    for k in ['tan_mur', 'tan_tap', 'mco_obr', 'tan_veg', 'tan_fil']:
        v = sr[(sr.cat == k) & sr.h.notna()]
        if len(v):
            q = np.percentile(v.h, [25, 50, 75])
            print(f'Alçada LiDAR {k}: mediana {q[1]:.2f} m (p25 {q[0]:.2f}, p75 {q[2]:.2f}); {np.mean(v.h < 1):.0%} < 1 m; '
                  f'amb dades el {v.L.sum() / sr[sr.cat == k].L.sum():.0%}')
    sc = indicadors(trossos(cad), Ld); sc['L'] = sc.length
    xr2, ir2 = densifica(rt.geometry.values); cr2 = rt.cat.values[ir2]
    from scipy.spatial import cKDTree
    t = cKDTree(xr2); lab = []
    for g in sc.geometry.values:
        xy, _ = densifica([g]); dd, ii = t.query(xy); ok = dd <= 1.5
        lab.append('res' if ok.mean() < 0.5 else REF[pd.Series(cr2[ii[ok]]).mode()[0]])
    sc['ref'] = lab; sc['lidar'] = sc.apply(classe_lidar, axis=1)
    print('Cadastre per tipus RTL (fracció de la longitud):', (sc.groupby('ref').L.sum() / sc.L.sum()).round(3).to_dict())
    print('Cadastre: tipus RTL (files) i el que hi veu el LiDAR (columnes), km')
    print(pd.crosstab(sc.ref, sc.lidar, values=sc.L, aggfunc='sum').div(1000).round(1).fillna(0).to_string())
    if a.sortida:
        Path(a.sortida).mkdir(parents=True, exist_ok=True)
        sc.to_file(Path(a.sortida) / 'cadastre_lidar.gpkg'); sr.to_file(Path(a.sortida) / 'rtl_lidar.gpkg')


# ----------------------------------------------------------------------------------------------- mapa
COL = {'tan_mur': '#d62728', 'tan_tap': '#ff7f0e', 'tan_fil': '#1f77b4', 'tan_veg': '#2ca02c', 'tan_tan': '#9467bd', 'mco_obr': '#8c564b'}
CL = {'opac': '#e31a1c', 'vegetació': '#33a02c', 'permeable': '#1f78b4', 'res': '#ffffff', 'sense dades': '#999999'}


def mapa(a):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from PIL import Image
    x, y, s = a.caixa; w = (x, y, x + s, y + s)

    def orto(ax):
        for bx in range(int(w[0] // 500 * 500), int(w[2]), 500):
            for by in range(int(w[1] // 500 * 500), int(w[3]), 500):
                f = Path(a.orto) / f'o_{bx}_{by}.jpg'
                if f.exists():
                    ax.imshow(np.asarray(Image.open(f)), extent=(bx, bx + 500, by, by + 500), zorder=0)
        ax.set_xlim(w[0], w[2]); ax.set_ylim(w[1], w[3]); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])

    def linies(ax, gdf, colors, lw=2):
        for c, g in gdf.groupby('cat'):
            for geom in g.geometry:
                for p in getattr(geom, 'geoms', [geom]):
                    ax.plot(*p.xy, color=colors.get(c, 'magenta'), lw=lw, solid_capstyle='butt')
    fs = sorted(sum((glob.glob(p) for p in a.lidar), []))
    Ld = Lidar(fs)
    r = rtl_linies(a.rtl, w); r = r[r.cat.isin(list(COL))]
    cad, portes, orig = cadastre(a.cadastre, w)
    sc = indicadors(trossos(cad), Ld); sc['lidar'] = sc.apply(classe_lidar, axis=1)
    fig, axs = plt.subplots(1, 3, figsize=(21, 7.6))
    for ax in axs:
        orto(ax)
    linies(axs[0], r, COL); axs[0].set_title('1. Referència Topogràfica Local ICGC', fontsize=11)
    axs[0].legend(handles=[Line2D([], [], color=COL[k], lw=3, label=l) for k, l in [('tan_mur', 'mur'), ('tan_tap', 'tàpia'),
                  ('tan_fil', 'filat'), ('tan_veg', 'tanca de vegetació'), ('mco_obr', 'mur de contenció')]], loc='lower left', fontsize=8)
    linies(axs[1], cad, {'façana': '#ffff33', 'mitgera': '#ff7f00'}); axs[1].set_title('2. Cadastre: límits de parcel·la i portes', fontsize=11)
    if len(portes):
        axs[1].scatter(portes[:, 0], portes[:, 1], c='white', s=30, zorder=5, edgecolor='k', marker='s')
    k = (Ld.X > w[0]) & (Ld.X < w[2]) & (Ld.Y > w[1]) & (Ld.Y < w[3]) & (Ld.H > 0.4) & (Ld.H < 3) & (Ld.C != 76) & (Ld.N < 15)
    axs[2].scatter(Ld.X[k], Ld.Y[k], s=0.5, c='#ffcccc', lw=0)
    for c, g in sc.groupby('lidar'):
        for geom, h in zip(g.geometry, g.h):
            axs[2].plot(*geom.xy, color=CL.get(c, 'magenta'), lw=1.5 if np.isnan(h) else 1 + 2.2 * min(h, 2.5),
                        ls=':' if c == 'res' else '-', solid_capstyle='butt')
    axs[2].set_title('3. Cadastre classificat amb el LiDAR (gruix = alçada)', fontsize=11)
    fig.suptitle(a.titol or '', fontsize=13); plt.tight_layout(); plt.savefig(a.png, dpi=100)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='ordre', required=True)
    r = sub.add_parser('redueix'); r.add_argument('laz'); r.add_argument('sortida')
    for nom in ('compara', 'mapa'):
        p = sub.add_parser(nom)
        p.add_argument('--rtl', required=True); p.add_argument('--cadastre', required=True)
        p.add_argument('--lidar', nargs='+', required=True)
        if nom == 'compara':
            p.add_argument('--sortida')
        else:
            p.add_argument('--orto', required=True); p.add_argument('--caixa', nargs=3, type=float, required=True)
            p.add_argument('--png', required=True); p.add_argument('--titol')
    a = ap.parse_args()
    if a.ordre == 'redueix':
        redueix(a.laz, a.sortida)
    elif a.ordre == 'compara':
        compara(a)
    else:
        mapa(a)


if __name__ == '__main__':
    main()
