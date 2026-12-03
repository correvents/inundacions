"""Accés a Supabase (scripts/sb.py): paginació."""
import sb


def test_llegeix_tot_pagina(monkeypatch):
    files = [{"temps": i} for i in range(2500)]
    crides = []

    def llegeix(taula, params):
        crides.append(params)
        return files[params["offset"]: params["offset"] + params["limit"]]
    monkeypatch.setattr(sb, "llegeix", llegeix)
    assert sb.llegeix_tot("x", {"conca": "eq.a"}) == files
    assert [c["offset"] for c in crides] == [0, 1000, 2000]
    assert all(c["order"] == "temps" and c["conca"] == "eq.a" for c in crides)


def test_capcaleres_esquema(monkeypatch):
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "k")
    h = sb._cap({"Prefer": "x"})
    assert h["Content-Profile"] == h["Accept-Profile"] == "inundacions"
    assert h["Authorization"] == "Bearer k" and h["Prefer"] == "x"
