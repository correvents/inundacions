"""Configuració comuna dels tests.

- Els scripts es criden amb rutes relatives a l'arrel del repo (config/, data/): els tests hi treballen sempre.
- scripts/ va al sys.path, com fan els scripts entre ells (from sb import ...).
- Supabase es substitueix per una base de dades falsa en memòria (fixture `supabase_fals`): cap test toca la xarxa."""
import os, re, sys
from datetime import datetime
from pathlib import Path
import pytest

ARREL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ARREL / "scripts"))
os.environ.setdefault("SUPABASE_URL", "http://supabase-fals.invalid")
os.environ.setdefault("SUPABASE_SECRET_KEY", "clau-falsa")


@pytest.fixture(autouse=True)
def _arrel(monkeypatch):
    monkeypatch.chdir(ARREL)


def _filtra(files, params):
    """Aplica a una llista de dicts els filtres PostgREST que fan servir els scripts (eq, in, gt/gte/lt/lte, and)."""
    def compara(v, op, x):
        if op == "eq": return str(v) == x
        if op == "in": return str(v) in x.strip("()").split(",")
        if v is None: return False
        if isinstance(v, str) and "T" in v:
            v, x = datetime.fromisoformat(v), datetime.fromisoformat(x)
        else:
            x = type(v)(x)
        return {"gt": v > x, "gte": v >= x, "lt": v < x, "lte": v <= x}[op]
    conds = []
    for k, v in params.items():
        if k in ("select", "order", "offset", "limit"):
            continue
        if k == "and":
            conds += re.findall(r"(\w+)\.(\w+)\.([^,)]+)", v)
        else:
            op, x = v.split(".", 1)
            conds.append((k, op, x))
    return [f for f in files if all(compara(f.get(c), op, x) for c, op, x in conds)]


class SupabaseFals:
    """Taules en memòria amb la mateixa interfície que scripts/sb.py (llegeix, insereix, esborra)."""
    def __init__(self):
        self.taules = {}

    def llegeix(self, taula, params):
        files = _filtra(self.taules.get(taula, []), params)
        ordre = params.get("order", "")
        if ordre:
            camp, *dir_ = ordre.split(".")
            files = sorted(files, key=lambda f: f[camp], reverse=dir_ == ["desc"])
        off = int(params.get("offset", 0))
        lim = int(params.get("limit", 1000))
        return files[off: off + lim]

    def insereix(self, taula, files, actualitza=False):
        self.taules.setdefault(taula, []).extend(files)
        return len(files)

    def esborra(self, taula, params):
        fora = {id(f) for f in _filtra(self.taules.get(taula, []), params)}
        self.taules[taula] = [f for f in self.taules.get(taula, []) if id(f) not in fora]


@pytest.fixture
def supabase_fals(monkeypatch):
    import sb
    # els mòduls que fan "from sb import ..." s'importen abans de substituir, perquè agafin les funcions reals
    # i aquí es puguin canviar (si s'importessin després, es quedarien amb el Supabase fals d'un altre test)
    import aca_aforador, model_cabal, previsio, radar_conca, radar_corregit  # noqa: F401
    fals = SupabaseFals()
    originals = {getattr(sb, nom): getattr(fals, nom) for nom in ("llegeix", "insereix", "esborra")}
    # també als mòduls que ja han fet "from sb import llegeix, ..." (previsio.py, radar_conca.py...)
    for mod in list(sys.modules.values()):
        if mod is sb or str(getattr(mod, "__file__", "") or "").startswith(str(ARREL / "scripts")):
            for nom, f in vars(mod).copy().items():
                if callable(f) and f in originals:
                    monkeypatch.setattr(mod, nom, originals[f])
    return fals
