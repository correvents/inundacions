"""Període de retorn, mètode racional (Fenals) i retard cap a la desembocadura (scripts/episodi.py)."""
import numpy as np
import pytest
from episodi import periode_retorn, cabal_racional, retarda, FENALS

QT = {"QMCO": 20.0, "Q10": 52.0, "Q50": 152.0, "Q100": 199.0, "Q500": 342.0}


@pytest.mark.parametrize("q,t", [(20.0, 2.33), (52.0, 10), (152.0, 50), (199.0, 100), (342.0, 500)])
def test_periode_retorn_als_cabals_de_referencia(q, t):
    assert periode_retorn(q, QT) == pytest.approx(t)


def test_periode_retorn_extrems():
    assert periode_retorn(5.0, QT) == 0.0
    assert periode_retorn(float("nan"), QT) == 0.0
    assert periode_retorn(1000.0, QT) == 501.0


def test_periode_retorn_creix_amb_el_cabal():
    t = [periode_retorn(q, QT) for q in np.linspace(20, 342, 200)]
    assert all(b >= a for a, b in zip(t, t[1:]))


def test_cabal_racional_unitats():
    """36 mm/h constants sobre 1 km² sense llindar → 10 m³/s quan s'arriba al temps de concentració."""
    pluja = np.full(60, 3.0)                                  # 3 mm cada 5 min = 36 mm/h
    q = cabal_racional(pluja, 1.0, 0.0, 30)
    assert q[-1] == pytest.approx(10.0)


def test_cabal_racional_llindar():
    assert cabal_racional(np.full(5, 2.0), FENALS["area_km2"], 26, 45).max() == 0.0


def test_retarda():
    s = np.array([1.0, 2, 3, 4])
    assert retarda(s, 0).tolist() == [1, 2, 3, 4]
    assert retarda(s, 2).tolist() == [0, 0, 1, 2]
    assert retarda(s, 9).tolist() == [0, 0, 0, 0]
