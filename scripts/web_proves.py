#!/usr/bin/env python3
"""Web de proves: publica la web de la branca 'proves' a la carpeta proves/ de la web principal (GitHub Pages de main).

Així es veuen les novetats a https://correvents.github.io/inundacions/proves/ abans que arribin a la web principal.
  - Copia les pàgines (*.html, *.js) de la branca proves i hi afegeix una franja "WEB DE PROVES".
  - Les dades (data/, config/) són les de la web principal (rutes reescrites a ../data/, ../config/), excepte els fitxers
    que a la branca proves són nous o diferents: es copien a proves/data/ i proves.js els serveix en lloc dels de main.
    Limitació: les imatges canviades que la pàgina carrega sense fetch (img.src) es veuen amb la versió de main.
  - No toca res fora de proves/: el directe (previsió, Supabase) i la web principal no canvien.
Ho crida .github/workflows/web_proves.yml a cada push a la branca proves.

Ús:  python3 scripts/web_proves.py --proves <checkout de proves> --main <checkout de main>   (escriu <main>/proves/)"""
import argparse, json, re, shutil, sys
from pathlib import Path

DADES = ("data", "config")
FRANJA = ('<div style="position:sticky;top:0;z-index:9999;background:#b45309;color:#fff;font:600 13px system-ui;'
          'padding:4px 10px;text-align:center">WEB DE PROVES (branca proves) · '
          '<a href="../index.html" style="color:#fff">web principal</a></div>')


def reescriu(text):
    """Les rutes literals 'data/...' i 'config/...' (entre cometes o backticks) passen a '../data/...', '../config/...'."""
    return re.sub(r"""(["'`])(%s)/""" % "|".join(DADES), r"\1../\2/", text)


def canviats(proves, main):
    """Fitxers de data/ i config/ que a proves són nous o diferents dels de main (rutes relatives)."""
    out = []
    for d in DADES:
        for f in sorted((proves / d).rglob("*")):
            if f.is_file():
                rel = f.relative_to(proves)
                g = main / rel
                if not g.exists() or g.stat().st_size != f.stat().st_size or g.read_bytes() != f.read_bytes():
                    out.append(rel.as_posix())
    return out


def shim(locals_):
    """proves.js: fetch('../data/x') → 'data/x' si x és un fitxer canviat a la branca proves."""
    return ("// Generat per scripts/web_proves.py: fitxers de dades que la branca proves canvia respecte de main.\n"
            f"const PROVES_LOCALS = new Set({json.dumps(locals_)});\n"
            "const _fetch = window.fetch.bind(window);\n"
            "window.fetch = (u, o) => {\n"
            "  if (typeof u === 'string' && u.startsWith('../')) {\n"
            "    const p = u.slice(3).split(/[?#]/)[0];\n"
            "    if (PROVES_LOCALS.has(p)) u = u.slice(3);\n"
            "  }\n"
            "  return _fetch(u, o);\n"
            "};\n")


def construeix(proves, main):
    sortida = main / "proves"
    if sortida.exists():
        shutil.rmtree(sortida)
    sortida.mkdir()
    loc = canviats(proves, main)
    for rel in loc:
        (sortida / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(proves / rel, sortida / rel)
    (sortida / "proves.js").write_text(shim(loc))
    pagines = 0
    for f in sorted(list(proves.glob("*.html")) + list(proves.glob("*.js"))):
        t = reescriu(f.read_text())
        if f.suffix == ".html":
            t = re.sub(r"<head>", '<head>\n<script src="proves.js"></script>', t, count=1)
            t = re.sub(r"(<body[^>]*>)", r"\1\n" + FRANJA, t, count=1)
            pagines += 1
        (sortida / f.name).write_text(t)
    (sortida / ".nojekyll").write_text("")
    print(f"Web de proves: {pagines} pàgines, {len(loc)} fitxers de dades propis de la branca proves")
    return pagines, loc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--proves", required=True)
    ap.add_argument("--main", required=True)
    a = ap.parse_args()
    construeix(Path(a.proves), Path(a.main))
    return 0


if __name__ == "__main__":
    sys.exit(main())
