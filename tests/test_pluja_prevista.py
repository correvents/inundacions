"""Pluja prevista: moviment per correlació de fase i combinació nowcast + AROME (scripts/pluja_prevista.py)."""
from datetime import datetime, timezone
import numpy as np
import pytest
import pluja_prevista as pp


def test_desplacament():
    y, x = np.mgrid[0:64, 0:64]
    a = np.exp(-((y - 30) ** 2 + (x - 30) ** 2) / 20)
    b = np.exp(-((y - 33) ** 2 + (x - 28) ** 2) / 20)
    di, dj, q = pp._desplacament(a, b)
    assert (di, dj) == (3.0, -2.0) and q > 0.1


ARA = datetime(2026, 10, 4, 6, tzinfo=timezone.utc)


def test_combinacio(monkeypatch):
    monkeypatch.setattr(pp, "nowcast", lambda cfg, ara, minuts, zr, cache: (np.ones(minuts // pp.DT), {}))
    monkeypatch.setattr(pp, "nwp", lambda cfg, ara, minuts, directe: (np.full(minuts // pp.DT, 3.0), {}))
    out, info = pp.prevista({}, ARA, 360)
    assert len(out) == 72
    assert np.allclose(out[:12], 1.0)                 # fins a 60 min, nowcast
    assert np.allclose(out[24:], 3.0)                 # des de 120 min, AROME
    assert np.all(np.diff(out[11:25]) >= 0)           # entremig, transició
    assert info["mm_6h"] == pytest.approx(out.sum(), abs=0.05)


def test_si_falla_arome_nomes_nowcast(monkeypatch):
    monkeypatch.setattr(pp, "nowcast", lambda cfg, ara, minuts, zr, cache: (np.ones(minuts // pp.DT), {}))

    def peta(*a):
        raise RuntimeError("Open-Meteo no respon")
    monkeypatch.setattr(pp, "nwp", peta)
    out, info = pp.prevista({}, ARA, 360)
    assert out[:24].sum() == 24 and out[24:].sum() == 0
    assert "error" in info["arome"]


def test_si_fallen_les_dues_zero(monkeypatch):
    def peta(*a):
        raise RuntimeError("x")
    monkeypatch.setattr(pp, "nowcast", peta)
    monkeypatch.setattr(pp, "nwp", peta)
    out, info = pp.prevista({}, ARA, 180)
    assert out.sum() == 0 and info["mm_3h"] == 0
