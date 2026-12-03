"""Dipòsit d'humitat del sòl → absorció inicial Ia (scripts/humitat.py)."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
import humitat


def test_sense_pluja_s_asseca_cap_a_smax():
    d = humitat.corre(np.zeros(24 * 365), np.full(24 * 365, 0.2), smax=150, d0=0)
    assert 0 < d[0] < d[-1] < 150
    assert d[-1] == pytest.approx(150, rel=0.01)


def test_pluja_omple_el_deficit():
    d = humitat.corre(np.array([0, 80.0, 0]), np.zeros(3), smax=150, d0=50)
    assert d.tolist() == [50, 0, 0]


def test_ia_amb_parametres_sintetics():
    par = {"smax_mm": 200, "et0_clima_mm_dia": [0.0] * 366, "deficit_clima_mm": [60.0] * 366}
    t0 = pd.Timestamp("2026-10-03T12:00")
    sec = pd.Series(dtype=float)
    assert humitat.ia(t0, sec, par) == 60.0
    plou = pd.Series([25.0], index=[t0 - pd.Timedelta(hours=5)])
    assert humitat.ia(t0, plou, par) == 35.0
    despres = pd.Series([25.0], index=[t0])                 # l'hora en curs no compta
    assert humitat.ia(t0, despres, par) == 60.0


def test_ia_ridaura_calibrada():
    """Amb config/ridaura_humitat.json i les observacions desades, Ia del 4/10 ≈ la calibrada."""
    par = humitat.parametres("ridaura")
    o = pd.read_csv("data/ridaura/humitat/observacions.csv", parse_dates=["temps"]).set_index("temps").pluja_mmh.dropna() / 12
    ph = o.resample("1h").sum()
    t0 = par["calibratge"]["t0"]
    assert humitat.ia(t0, ph, par) == pytest.approx(par["calibratge"]["ia_4_10_mm"], abs=3)
