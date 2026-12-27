"""Previsió en directe (scripts/previsio.py) de cap a cap, amb un Supabase fals carregat amb les observacions reals del
3-4/10/2026 (data/ridaura/humitat/observacions.csv). Comprova que la cadena funciona i que els resultats no canvien."""
import csv, json
from datetime import datetime, timezone
from pathlib import Path
import pytest

CFG = json.loads(Path(__file__).resolve().parent.parent.joinpath("config/ridaura.json").read_text())


@pytest.fixture
def bd(supabase_fals, tmp_path, monkeypatch):
    import previsio
    cau = Path("/tmp/ia_ridaura.json")
    cau.unlink(missing_ok=True)
    files = []
    for r in csv.DictReader(open("data/ridaura/humitat/observacions.csv")):
        t = r["temps"] + ":00+00:00"
        for var in ("pluja_mmh", "cabal_m3s"):
            if r[var] != "":
                files.append({"conca": "ridaura", "var": var, "temps": t, "valor": float(r[var])})
    supabase_fals.taules["observacions"] = files
    yield supabase_fals
    cau.unlink(missing_ok=True)


def ara(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def test_dia_sec_nivell_zero(bd):
    import previsio
    r = previsio.preveu(CFG, ara("2026-09-20T12:00"), desar=False, verb=False)
    assert r["nivell"] == 0


def test_pic_del_4_octubre(bd):
    import previsio
    r = previsio.preveu(CFG, ara("2026-10-04T09:30"), desar=False, verb=False)
    assert r["q_ara"] == pytest.approx(290.0, abs=0.5)
    assert r["nivell"] == 4                              # T100
    assert r["ia_mm"] == pytest.approx(154, abs=2)


def test_si_continua_plovent_avisa_abans(bd):
    import previsio
    r = previsio.preveu(CFG, ara("2026-10-04T08:00"), desar=False, verb=False)
    assert r["q_max"]["aforador_continua"] > r["q_max"]["aforador"]
    assert r["nivell"] >= 2                              # com a mínim T10


def test_desa_previsions_i_avis(bd):
    import previsio
    r = previsio.preveu(CFG, ara("2026-10-04T09:30"), desar=True, verb=False)
    punts = {f["punt"] for f in bd.taules["previsions_cabal"]}
    assert punts == {"aforador", "aforador_continua", "desembocadura", "fenals"}
    assert all(f["run"] == r["run"].isoformat() for f in bd.taules["previsions_cabal"])
    assert [a["nivell"] for a in bd.taules["avisos"]] == [4]
    previsio.preveu(CFG, ara("2026-10-04T09:30"), desar=True, verb=False)
    assert len(bd.taules["avisos"]) == 1                 # mateix nivell: no es repeteix l'avís
