"""Accés mínim a Supabase (PostgREST) per als scripts: esquema inundacions, clau secreta de l'entorn.

Variables d'entorn: SUPABASE_URL i SUPABASE_SECRET_KEY (secrets de GitHub Actions).
Taules principals (esquema inundacions): observacions (aforador ACA), pluja_conca (radar per subconca),
previsions_cabal (sortida de previsio.py) i avisos (canvis de nivell).
Si una petició falla, l'script s'atura amb sys.exit (els bucles de vigila.yml ho registren i continuen)."""
import os, sys
import requests


def _cap(extra=None):
    clau = os.environ["SUPABASE_SECRET_KEY"]
    h = {"apikey": clau, "Authorization": f"Bearer {clau}", "Content-Profile": "inundacions", "Accept-Profile": "inundacions"}
    h.update(extra or {})
    return h


def _url(taula):
    return os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + taula


def insereix(taula, files, actualitza=False):
    """Upsert per blocs. actualitza=False: els duplicats (mateixa clau primària) s'ignoren."""
    pref = "resolution=merge-duplicates" if actualitza else "resolution=ignore-duplicates"
    for i in range(0, len(files), 500):
        r = requests.post(_url(taula), json=files[i:i + 500], timeout=60, headers=_cap({"Prefer": pref + ",return=minimal"}))
        if not r.ok:
            sys.exit(f"Supabase {taula}: HTTP {r.status_code} {r.text[:300]}")
    return len(files)


def llegeix(taula, params):
    """Una sola petició GET (PostgREST en torna com a màxim 1.000 files; per a més, llegeix_tot)."""
    r = requests.get(_url(taula), params=params, timeout=60, headers=_cap())
    if not r.ok:
        sys.exit(f"Supabase {taula}: HTTP {r.status_code} {r.text[:300]}")
    return r.json()


def esborra(taula, params):
    r = requests.delete(_url(taula), params=params, timeout=60, headers=_cap({"Prefer": "return=minimal"}))
    if not r.ok:
        sys.exit(f"Supabase {taula}: HTTP {r.status_code} {r.text[:300]}")


def llegeix_tot(taula, params, pagina=1000):
    """Totes les files que compleixen params, ordenades per temps, demanant-les en pàgines de `pagina` files."""
    out, off = [], 0
    while True:
        r = llegeix(taula, {**params, "order": params.get("order", "temps"), "offset": off, "limit": pagina})
        out += r; off += pagina
        if len(r) < pagina:
            return out
