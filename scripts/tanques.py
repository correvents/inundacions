#!/usr/bin/env python3
"""Tanques i murs de parcel·la de tot Catalunya, municipi per municipi, per fer-los servir de barreres a la simulació 2D.

A la sim 2D l'aigua passa per dins de les parcel·les (jardins, patis) com si fossin carrer. En realitat, a les zones
urbanes gairebé totes les parcel·les estan tancades amb un mur o una tanca que desvia l'aigua cap al carrer, excepte on
hi ha la porta. No hi ha cap inventari de tanques; aquí se'n fa una estimació amb dades obertes del Cadastre:
  - Parcel·les urbanes (INSPIRE CadastralParcels): el límit de cada parcel·la és una tanca probable.
      · mitgera: límit entre dues parcel·les (tanca entre veïns, sense porta);
      · façana: límit amb l'espai públic (carrer, plaça), on hi ha les portes.
    Es treuen els trams on hi ha un edifici (la paret ja fa d'obstacle a la sim) i els de parcel·les sense edificar
    (solars: sovint sense tancar o amb tanca de malla). Les parcel·les rústiques no compten.
  - Portes (INSPIRE Addresses): cada portal del Cadastre és a la façana de la parcel·la. S'hi deixa una obertura de
    --porta m al tram de façana més proper (a menys de --porta-dist m). Les parcel·les edificades amb façana i sense cap
    portal a prop reben una porta al mig del seu tram de façana més llarg.
  - Edificis: Release cadastre-cat (cadastre_cat.py).
  - Rieres: on un curs d'aigua travessa una tanca, s'hi deixa un pas de 6 m (hi ha d'haver un pont o una obra de pas);
    si no, una tanca de parcel·la podria fer de presa a la sim. Per defecte (--lleres oficials), els trams de riu de l'ACA
    i els rius, rieres, canals i recs d'OpenStreetMap; si no n'hi ha cap, les rieres traçades amb l'MDT de 5 m amb conca
    ≥ --riera-km2 (rieretes de mdt_cat.py).
Hipòtesi: l'alçada útil de la tanca (el sòcol d'obra que fa de barrera) no es coneix; la posa la sim (--tanques-alcada).

Sortida: /tmp/tanques_cat/tanques_MMMMM.json.gz {"crs":"EPSG:25831","camps":["tipus","coords"],"tipus":["façana","mitgera"],
         "trams":[[t,[[x,y],...]],...],"portes":[[x,y,origen],...],"resum":{...}}  → Release `tanques-cat`.

Ús:  python3 scripts/tanques.py baixa --lot 0 --lots 16 [--municipis 17053,17192] [--salta ja.txt]
     python3 scripts/tanques.py osm --caixa 3.03 41.80 3.08 41.83 --sortida data/ridaura/tanques/osm.json   (validació)
     python3 scripts/tanques.py valida --tanques tanques_17053.json.gz --osm data/ridaura/tanques/osm.json
     python3 scripts/tanques.py index /tmp/lots/*.json"""
import argparse, gzip, io, json, re, sys, zipfile
from pathlib import Path
import numpy as np
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cadastre as C

ATOM = {"CP": ["https://www.catastro.hacienda.gob.es/INSPIRE/CadastralParcels/ES.SDGC.CP.atom.xml",
               "http://www.catastro.minhap.es/INSPIRE/CadastralParcels/ES.SDGC.CP.atom.xml"],
        "AD": ["https://www.catastro.hacienda.gob.es/INSPIRE/Addresses/ES.SDGC.AD.atom.xml",
               "http://www.catastro.minhap.es/INSPIRE/Addresses/ES.SDGC.AD.atom.xml"]}
PROVS = [8, 17, 25, 43]
TMP = Path("/tmp/tanques_cat")
SORT = Path("data/catalunya/tanques")
EDIF_URL = "https://github.com/correvents/inundacions/releases/download/cadastre-cat/edificis_{}.json.gz"
TIPUS = ["façana", "mitgera"]


def feed_provincial(tema, prov):
    for top in ATOM[tema]:
        try:
            xml = C.xml_de(top)
        except Exception:
            continue
        hrefs = [x.get("href") for x in xml.iter() if C.ln(x) == "link" and x.get("href")]
        bo = [h for h in hrefs if re.search(rf"atom_{prov:02d}\.xml$", h, re.I)]
        if bo:
            return bo[0]
        print(f"{top}: cap enllaç a la gerència {prov:02d}. Enllaços: {hrefs[:20]}")
    raise RuntimeError(f"No trobo el feed ATOM {tema} del Cadastre")


def tots(tema):
    """{codi: (nom, url)} dels municipis de Catalunya d'un tema INSPIRE del Cadastre."""
    out = {}
    for p in PROVS:
        xml = C.xml_de(feed_provincial(tema, p))
        for e in xml.iter():
            if C.ln(e) != "entry":
                continue
            titol = next((x.text for x in e if C.ln(x) == "title"), "") or ""
            enl = [x.get("href") for x in e if C.ln(x) == "link" and (x.get("href") or "").lower().endswith((".zip", ".xml"))]
            if not enl:
                continue
            m = re.search(r"(\d{5})", enl[0].rsplit("/", 1)[-1]) or re.search(r"(\d{5})", titol)
            if m:
                out[m.group(1)] = (titol.strip(), enl[0])
    print(f"{tema}: {len(out)} municipis", file=sys.stderr)
    return out


def gml_del_zip(zbytes, final):
    z = zipfile.ZipFile(io.BytesIO(zbytes))
    nom = next(n for n in z.namelist() if n.lower().endswith(final))
    srs = re.search(rb'srsName="([^"]+)"', z.read(nom)[:20000])
    return z, nom, C.transformador(srs.group(1).decode() if srs else "")


def parceles(zbytes):
    """[(ref, [anells en UTM 31N])] de les parcel·les del zip INSPIRE CP."""
    z, nom, a_utm = gml_del_zip(zbytes, "cadastralparcel.gml")
    out = []
    for _, el in etree.iterparse(z.open(nom), tag="{*}CadastralParcel"):
        ref = next((x.text for x in el.iter() if C.ln(x) == "nationalCadastralReference" and x.text), None)
        if not ref:
            ref = (el.get("{http://www.opengis.net/gml/3.2}id") or "").replace("ES.SDGC.CP.", "")
        an = C.anells(el, a_utm)
        el.clear()
        if an:
            out.append((ref.strip(), an))
    return out


def portals(zbytes):
    """Punts (UTM 31N) dels portals del zip INSPIRE AD."""
    z = zipfile.ZipFile(io.BytesIO(zbytes))
    nom = next((n for n in z.namelist() if n.lower().endswith(".gml") and "ad" in n.lower().rsplit("/", 1)[-1].split(".")),
               next(n for n in z.namelist() if n.lower().endswith(".gml")))
    srs = re.search(rb'srsName="([^"]+)"', z.read(nom)[:20000])
    a_utm = C.transformador(srs.group(1).decode() if srs else "")
    pts = []
    for _, el in etree.iterparse(z.open(nom), tag="{*}Address"):
        p = next((x.text for x in el.iter() if C.ln(x) == "pos" and x.text), None)
        el.clear()
        if p:
            v = np.array(p.split()[:2], dtype=float)
            pts.append(v)
    if not pts:
        return np.zeros((0, 2))
    return a_utm(np.array(pts))


def urbana(ref):
    """Referència cadastral urbana: 7 xifres (illa + parcel·la) i 7 de full; la rústica és PPMMM + A + polígon + parcel·la."""
    return len(ref) >= 14 and ref[:7].isdigit()


def rieres(bbox, km2=0.5):
    """Rieres i rius (data/catalunya/relleu/cNNN/rieretes.json, mdt_cat.py) amb conca ≥ km2, en UTM 31N, dins la caixa UTM."""
    from pyproj import Transformer
    from shapely.geometry import shape, box, LineString
    a_ll = Transformer.from_crs(25831, 4326, always_xy=True); a_utm = Transformer.from_crs(4326, 25831, always_xy=True)
    w, s_ = a_ll.transform(bbox[0], bbox[1]); e, n = a_ll.transform(bbox[2], bbox[3])
    cx = box(w - 0.01, s_ - 0.01, e + 0.01, n + 0.01)
    out = []
    for f in json.loads(Path("data/catalunya/conques/conques_100km2.geojson").read_text())["features"]:
        if not shape(f["geometry"]).intersects(cx):
            continue
        fr = Path(f"data/catalunya/relleu/c{f['properties']['id']:03d}/rieretes.json")
        if not fr.exists():
            continue
        j = json.loads(fr.read_text())
        for t in j["trams"]:
            if t[1] < km2 * 100 or len(t) < 6:
                continue
            v = np.cumsum(np.array(t[2:], dtype=float).reshape(-1, 2), axis=0) / j["escala"]
            x, y = a_utm.transform(v[:, 0], v[:, 1])
            out.append(LineString(np.column_stack([x, y])))
    return out


def lleres_oficials(bbox, carpeta=None):
    """Cursos d'aigua oficials i mapats dins la caixa UTM 31N: trams de riu de l'ACA (vishid:Tramificacio_cabals, WFS)
    i rius, rieres, canals i recs d'OpenStreetMap (waterway). Torna (línies UTM 31N, {font: nombre})."""
    import time, requests
    from pyproj import Transformer
    from shapely.geometry import shape, LineString
    from shapely.ops import transform as stransf
    import prepara_zones as PZ
    a_ll = Transformer.from_crs(25831, 4326, always_xy=True); a_utm = Transformer.from_crs(4326, 25831, always_xy=True)
    w, s_ = a_ll.transform(bbox[0], bbox[1]); e, n = a_ll.transform(bbox[2], bbox[3])
    out, n_font = [], {"aca": 0, "osm": 0}
    try:
        j = PZ.wfs(PZ.ACA, "vishid:Tramificacio_cabals", [w, s_, e, n])
        for f in (j or {}).get("features", []):
            g = stransf(a_utm.transform, shape(f["geometry"]))
            for l in (g.geoms if hasattr(g, "geoms") else [g]):
                if l.geom_type == "LineString":
                    out.append(l); n_font["aca"] += 1
    except Exception as ex:
        print(f"  ACA: {type(ex).__name__} {ex}")
    q = f"""[out:json][timeout:120];way["waterway"~"^(river|stream|canal|drain|ditch|brook|wadi)$"]({s_},{w},{n},{e});out geom;"""
    for intent in range(6):
        url = PZ.OVERPASS[intent % len(PZ.OVERPASS)]
        try:
            r = requests.post(url, data={"data": q}, headers=PZ.UA, timeout=180); r.raise_for_status()
            for x in r.json()["elements"]:
                c = [a_utm.transform(p["lon"], p["lat"]) for p in x.get("geometry", [])]
                if len(c) >= 2:
                    out.append(LineString(c)); n_font["osm"] += 1
            break
        except Exception as ex:
            print(f"  OSM {url}: {type(ex).__name__} {str(ex)[:120]}"); time.sleep(10 * (intent + 1))
    else:
        n_font["osm"] = None
    return out, n_font


def calcula(parc, pts, parts, porta=4.0, porta_dist=6.0, tros_min=1.0, lleres=None, llera_amp=6.0):
    """Trams de tanca (façana/mitgera) amb les portes tallades."""
    import shapely
    from shapely.geometry import Polygon, LineString, MultiLineString, Point
    from shapely.ops import unary_union, substring, linemerge
    from shapely.strtree import STRtree

    pols, refs = [], []
    for ref, an in parc:
        if not urbana(ref):
            continue
        try:
            p = Polygon(np.round(an[0], 2), [np.round(a, 2) for a in an[1:]]).buffer(0)
        except Exception:
            continue
        if p.is_empty or p.area < 5:
            continue
        pols.append(p); refs.append(ref)
    res = {"parceles_urbanes": len(pols), "portals": int(len(pts))}
    if not pols:
        return [], [], res
    edif = []
    for ref, sobre, sota, an in parts:
        if len(an[0]) >= 4:
            try:
                e = Polygon(an[0], an[1:]).buffer(0)
            except Exception:
                continue
            if not e.is_empty:
                edif.append(e)
    t_ed = STRtree(edif) if edif else None
    # parcel·les edificades: més de 10 m² o el 5 % de la parcel·la coberts per edificis
    edificada = np.zeros(len(pols), dtype=bool)
    if t_ed is not None:
        pi, ei = t_ed.query(pols, predicate="intersects")
        area = np.zeros(len(pols))
        for a_, b_ in zip(pi, ei):
            area[a_] += pols[a_].intersection(edif[b_]).area
        edificada = (area > 10) | (area > 0.05 * np.array([p.area for p in pols]))
    res["parceles_edificades"] = int(edificada.sum())
    # xarxa de límits de parcel·la, partida als nusos
    xarxa = unary_union([p.boundary for p in pols])
    trossos = list(xarxa.geoms) if hasattr(xarxa, "geoms") else [xarxa]
    t_p = STRtree(pols)
    mids = [t.interpolate(0.5, normalized=True) for t in trossos]
    qi, pj = t_p.query([m.buffer(0.25) for m in mids], predicate="intersects")
    veins = [[] for _ in trossos]
    for a_, b_ in zip(qi, pj):
        veins[a_].append(int(b_))
    # trams sense edifici a sobre (la paret de l'edifici ja és un obstacle a la sim)
    ed_buf = None
    trams = []                                       # [tipus, LineString, parcel·la de la façana o -1]
    for t, v in zip(trossos, veins):
        if not v or not edificada[v].any():
            continue                                 # solars i espais sense edificar
        tipus = 1 if len(v) >= 2 else 0
        g = t
        if t_ed is not None:
            prop = t_ed.query(t.buffer(0.5), predicate="intersects")
            if len(prop):
                g = t.difference(unary_union([edif[k] for k in prop]).buffer(0.5))
        for s in (g.geoms if hasattr(g, "geoms") else [g]):
            if s.geom_type == "LineString" and s.length >= tros_min:
                trams.append([tipus, s, v[0] if tipus == 0 else -1])
    # on una riera o riu (conca ≥ --riera-km2) travessa la tanca, s'hi deixa pas (l'obra de pas o el pont que hi ha d'haver)
    if lleres:
        t_ll = STRtree(lleres)
        nous, tallats = [], 0
        for tipus, g, pp in trams:
            prop = t_ll.query(g.buffer(llera_amp / 2), predicate="intersects")
            if len(prop):
                g = g.difference(unary_union([lleres[k] for k in prop]).buffer(llera_amp / 2)); tallats += 1
            for s in (g.geoms if hasattr(g, "geoms") else [g]):
                if s.geom_type == "LineString" and s.length >= tros_min:
                    nous.append([tipus, s, pp])
        trams = nous
        res["trams_tallats_per_rieres"] = tallats
    # portes: portal → tram de façana més proper
    fac = [k for k, t in enumerate(trams) if t[0] == 0]
    talls = {k: [] for k in fac}
    portes = []
    if fac and len(pts):
        t_f = STRtree([trams[k][1] for k in fac])
        for x, y in pts:
            p = Point(x, y)
            i = t_f.nearest(p)
            if i is None:
                continue
            k = fac[int(i)]
            if trams[k][1].distance(p) <= porta_dist:
                d = trams[k][1].project(p)
                talls[k].append(d)
                q = trams[k][1].interpolate(d); portes.append([round(q.x, 1), round(q.y, 1), 0])
    # parcel·les edificades amb façana i cap porta: una porta al mig del tram de façana més llarg
    per_parc = {}
    for k in fac:
        per_parc.setdefault(trams[k][2], []).append(k)
    afegides = 0
    for pp, ks in per_parc.items():
        if not edificada[pp] or any(talls[k] for k in ks):
            continue
        k = max(ks, key=lambda k: trams[k][1].length)
        d = trams[k][1].length / 2
        talls[k].append(d); afegides += 1
        q = trams[k][1].interpolate(d); portes.append([round(q.x, 1), round(q.y, 1), 1])
    out = []
    for k, (tipus, g, _) in enumerate(trams):
        trossos_k = [g]
        if tipus == 0 and talls.get(k):
            L, ini, trossos_k = g.length, 0.0, []
            for d in sorted(talls[k]):
                a_, b_ = max(d - porta / 2, 0), min(d + porta / 2, L)
                if a_ > ini:
                    trossos_k.append(substring(g, ini, a_))
                ini = max(ini, b_)
            if ini < L:
                trossos_k.append(substring(g, ini, L))
        for s in trossos_k:
            if s.geom_type == "LineString" and s.length >= tros_min:
                out.append([tipus, np.round(np.asarray(s.coords), 1).tolist()])
    llarg = [0.0, 0.0]
    for tipus, cs in out:
        llarg[tipus] += float(np.hypot(*np.diff(np.asarray(cs), axis=0).T).sum())
    res.update({"trams": len(out), "km_facana": round(llarg[0] / 1000, 2), "km_mitgera": round(llarg[1] / 1000, 2),
                "portes_de_portal": sum(1 for p in portes if p[2] == 0), "portes_estimades": afegides})
    return out, portes, res


def edificis_de(codi, dir_local=None):
    f = Path(dir_local or "/nonexistent") / f"edificis_{codi}.json.gz"
    if f.exists():
        return json.loads(gzip.open(f, "rt").read())["parts"]
    r = C.get(EDIF_URL.format(codi))
    return json.loads(gzip.decompress(r.content))["parts"]


def ordre_baixa(a):
    TMP.mkdir(parents=True, exist_ok=True)
    ja = set(Path(a.salta).read_text().split()) if a.salta and Path(a.salta).exists() else set()
    cp, ad = tots("CP"), tots("AD")
    codis = sorted(cp)
    if a.municipis:
        codis = [c for c in codis if c in a.municipis.split(",")]
    codis = codis[a.lot::a.lots]
    idx, fallats = {}, []
    for codi in codis:
        f = TMP / f"tanques_{codi}.json.gz"
        if f.name in ja:
            continue
        nom = cp[codi][0]
        try:
            parc = parceles(C.get(C.zip_de(cp[codi][1])).content)
            pts = portals(C.get(C.zip_de(ad[codi][1])).content) if codi in ad else np.zeros((0, 2))
            parts = edificis_de(codi, a.edificis)
            xy = np.concatenate([an[0] for _, an in parc])
            bb = [*xy.min(axis=0), *xy.max(axis=0)]
            lleres, font_ll = None, {}
            if a.lleres in ("oficials", "totes"):
                lleres, font_ll = lleres_oficials(bb)
            if a.lleres in ("mdt", "totes") or (a.lleres == "oficials" and not lleres):   # sense dades oficials: les de l'MDT
                l2 = rieres(bb, a.riera_km2) if a.riera_km2 > 0 else []
                font_ll["mdt"] = len(l2); lleres = (lleres or []) + l2
            trams, portes, res = calcula(parc, pts, parts, porta=a.porta, porta_dist=a.porta_dist, lleres=lleres)
            res["lleres"] = font_ll
            from shapely.geometry import box as _box
            cx_ = _box(*bb)
            ll_out = [np.round(np.asarray(l.simplify(1.0).coords), 0).astype(int).tolist() for l in (lleres or []) if l.intersects(cx_)]
        except Exception as ex:
            import traceback; traceback.print_exc()
            print(f"{codi} {nom}: {type(ex).__name__} {ex}"); fallats.append(codi); continue
        if not trams:
            print(f"{codi} {nom}: cap tram ({res})"); continue
        xy = np.concatenate([np.asarray(t[1]) for t in trams])
        b = [round(float(v), 1) for v in (*xy.min(axis=0), *xy.max(axis=0))]
        with gzip.open(f, "wt", compresslevel=9) as g:
            json.dump({"crs": "EPSG:25831", "municipi": nom, "camps": ["tipus", "coords"], "tipus": TIPUS,
                       "porta_m": a.porta, "porta_dist_m": a.porta_dist, "riera_km2": a.riera_km2, "lleres": a.lleres, "resum": res, "trams": trams,
                       "portes": portes, "lleres_usades": ll_out, "camps_portes": ["x", "y", "origen (0 portal del Cadastre, 1 estimada)"]},
                      g, separators=(",", ":"))
        idx[codi] = {"nom": nom, "bbox": b, **res}
        print(f"{codi} {nom}: {res}, {f.stat().st_size / 1e6:.1f} MB", flush=True)
    (TMP / f"index_{a.lot}.json").write_text(json.dumps(idx, ensure_ascii=False))
    (TMP / f"fallats_{a.lot}.txt").write_text(" ".join(fallats))
    print(f"Lot {a.lot}: {len(idx)} municipis, fallats: {' '.join(fallats) or 'cap'}")


def ordre_osm(a):
    """Murs, tanques i portes d'OpenStreetMap a la caixa (lon/lat), per validar l'estimació."""
    import requests
    w, s, e, n = a.caixa
    q = f"""[out:json][timeout:180];(way["barrier"~"^(wall|fence|retaining_wall|city_wall|hedge|guard_rail|kerb)$"]({s},{w},{n},{e});
            node["barrier"~"^(gate|entrance|lift_gate|sliding_gate|swing_gate)$"]({s},{w},{n},{e});
            node["entrance"]({s},{w},{n},{e}););out geom;"""
    import prepara_zones as PZ
    for url in PZ.OVERPASS:
        try:
            r = requests.post(url, data={"data": q}, headers=PZ.UA, timeout=300); r.raise_for_status(); r.json(); break
        except Exception as ex:
            print(url, ex)
    else:
        sys.exit("Cap servidor Overpass ha respost")
    els = r.json()["elements"]
    vies = [{"barrier": x["tags"].get("barrier"), "coords": [[p["lon"], p["lat"]] for p in x["geometry"]]} for x in els if x["type"] == "way"]
    nodes = [{"tipus": x["tags"].get("barrier") or "entrance", "coord": [x["lon"], x["lat"]]} for x in els if x["type"] == "node"]
    Path(a.sortida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.sortida).write_text(json.dumps({"font": "© OpenStreetMap contributors (ODbL)", "caixa": a.caixa, "vies": vies, "portes": nodes},
                                          ensure_ascii=False, separators=(",", ":")))
    per = {}
    for v in vies:
        per[v["barrier"]] = per.get(v["barrier"], 0) + 1
    print(f"OSM: {len(vies)} vies {per}, {len(nodes)} portes/entrades")


def ordre_valida(a):
    """Quina part dels murs i tanques d'OSM queda a menys de --tol m d'un tram estimat (encert), per tipus de barrera."""
    from pyproj import Transformer
    from shapely.geometry import LineString, box
    from shapely.strtree import STRtree
    t = Transformer.from_crs(4326, 25831, always_xy=True)
    trams = []
    for f in a.tanques:
        trams += [LineString(c) for _, c in json.loads(gzip.open(f, "rt").read())["trams"]]
    osm = json.loads(Path(a.osm).read_text())
    caixa = box(*[*t.transform(*osm["caixa"][:2]), *t.transform(*osm["caixa"][2:])])
    tr = STRtree(trams)
    per = {}
    for v in osm["vies"]:
        xy = np.column_stack(t.transform(*np.array(v["coords"]).T))
        if len(xy) < 2:
            continue
        l = LineString(xy).intersection(caixa)
        if l.is_empty or l.length == 0:
            continue
        prop = tr.query(l.buffer(a.tol), predicate="intersects")
        dins = l.intersection(__import__("shapely").ops.unary_union([trams[k] for k in prop]).buffer(a.tol)).length if len(prop) else 0.0
        d = per.setdefault(v["barrier"], [0.0, 0.0]); d[0] += l.length; d[1] += dins
    tot_est = sum(g.intersection(caixa).length for g in trams)
    out = {b: {"km_osm": round(v[0] / 1000, 2), "pct_coincident": round(100 * v[1] / v[0], 1) if v[0] else None} for b, v in per.items()}
    out["_estimat_km"] = round(tot_est / 1000, 2)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.sortida:
        Path(a.sortida).write_text(json.dumps(out, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="ordre", required=True)
    b = sub.add_parser("baixa")
    b.add_argument("--lot", type=int, default=0); b.add_argument("--lots", type=int, default=1)
    b.add_argument("--municipis", help="codis del Cadastre separats per comes (per defecte, tots)")
    b.add_argument("--salta", help="fitxer amb els noms d'assets que ja hi ha a la Release")
    b.add_argument("--edificis", help="carpeta amb edificis_MMMMM.json.gz (si no, es baixen de la Release cadastre-cat)")
    b.add_argument("--porta", type=float, default=4.0, help="amplada de l'obertura de cada porta (m)")
    b.add_argument("--porta-dist", type=float, default=6.0, help="distància màxima del portal a la façana (m)")
    b.add_argument("--lleres", choices=["oficials", "mdt", "totes"], default="oficials",
                   help="on obrir pas a les tanques: cursos d'aigua de l'ACA i OSM (si no n'hi ha, els de l'MDT), els traçats amb l'MDT o tots")
    b.add_argument("--riera-km2", type=float, default=0.5, help="les rieres amb conca ≥ aquesta (km²) travessen les tanques (0 = no)")
    o = sub.add_parser("osm"); o.add_argument("--caixa", type=float, nargs=4, required=True); o.add_argument("--sortida", required=True)
    v = sub.add_parser("valida"); v.add_argument("--tanques", nargs="+", required=True); v.add_argument("--osm", required=True)
    v.add_argument("--tol", type=float, default=2.0); v.add_argument("--sortida")
    i = sub.add_parser("index"); i.add_argument("fitxers", nargs="+")
    a = ap.parse_args()
    if a.ordre == "baixa":
        ordre_baixa(a)
    elif a.ordre == "osm":
        ordre_osm(a)
    elif a.ordre == "valida":
        ordre_valida(a)
    else:
        idx = json.loads((SORT / "municipis.json").read_text()) if (SORT / "municipis.json").exists() else {}
        for f in a.fitxers:
            idx.update(json.loads(Path(f).read_text()))
        SORT.mkdir(parents=True, exist_ok=True)
        (SORT / "municipis.json").write_text(json.dumps(dict(sorted(idx.items())), ensure_ascii=False, separators=(",", ":")))
        print(f"índex: {len(idx)} municipis, {sum(v['km_facana'] + v['km_mitgera'] for v in idx.values()):.0f} km de tanca")
    return 0


if __name__ == "__main__":
    sys.exit(main())
