"""Radar OPERA: reflectivitat → pluja, lectura ODIM i correcció amb pluviòmetres (radar_conca.py, radar_corregit.py)."""
from datetime import datetime, timedelta, timezone
import h5py
import numpy as np
import pytest
from radar_conca import mmh, durades, mostreja
from radar_corregit import factors_horaris


def test_marshall_palmer():
    r = mmh(np.array([10 * np.log10(200.0), -np.inf, np.nan, 80.0]))
    assert r[0] == pytest.approx(1.0)              # Z = 200 → 1 mm/h
    assert r[1] == 0.0                              # cobertura sense eco
    assert np.isnan(r[2])                           # sense cobertura
    assert r[3] == 125.0                            # màxim


def test_relacio_zr_dues_branques():
    zr = {"llindar_dbz": 40, "estratiforme": {"a": 200, "b": 1.6}, "convectiva": {"a": 300, "b": 1.4}}
    z = np.array([30.0, 45.0])
    r = mmh(z, zr)
    assert r[0] == pytest.approx((10 ** 3 / 200) ** (1 / 1.6))
    assert r[1] == pytest.approx((10 ** 4.5 / 300) ** (1 / 1.4))


def test_durades():
    t0 = datetime(2026, 10, 4, tzinfo=timezone.utc)
    ts = [t0 + timedelta(minutes=m) for m in (0, 5, 10, 40)]
    d = durades(ts)
    assert [d[t] for t in ts] == [5, 5, 15, 15]     # forat de 30 min: màxim 15
    assert durades([t0]) == {t0: 5}


def test_mostreja_odim(tmp_path):
    """Compost ODIM sintètic en lon/lat: cada píxel val fila*10 + columna; UL és la cantonada del primer píxel."""
    f = tmp_path / "c.h5"
    dades = np.add.outer(np.arange(20) * 10, np.arange(10)).astype(np.uint8)
    dades[0, 0] = 255                                  # nodata
    dades[0, 1] = 0                                    # undetect
    with h5py.File(f, "w") as h:
        h.create_dataset("dataset1/data1/data", data=dades)
        w = h.create_group("dataset1/data1/what").attrs
        w["quantity"] = b"DBZH"; w["gain"] = 0.5; w["offset"] = -10.0; w["nodata"] = 255.0; w["undetect"] = 0.0
        wh = h.create_group("where").attrs
        wh["projdef"] = b"+proj=longlat +datum=WGS84 +no_defs"
        wh["UL_lon"] = 2.0; wh["UL_lat"] = 42.0; wh["xscale"] = 0.1; wh["yscale"] = 0.1
    lon = np.array([2.05, 2.15, 2.35, 2.95])
    lat = np.array([41.95, 41.95, 41.75, 40.15])
    z = mostreja(f, lon, lat)
    assert np.isnan(z[0])                              # (0,0) nodata
    assert z[1] == -np.inf                             # (0,1) undetect
    assert z[2] == pytest.approx(23 * 0.5 - 10)        # fila 2, columna 3
    assert z[3] == pytest.approx(189 * 0.5 - 10)       # fila 18, columna 9


def _g(*v):
    return np.array(v, float)


def test_factors_correccio():
    H = 4
    G = {"a": _g(2, 0, np.nan, np.nan), "b": _g(2, 0, np.nan, np.nan), "c": _g(2, 0, np.nan, np.nan)}
    R = {"a": _g(1, 0, 0, 0), "b": _g(1, 0, 0, 0), "c": _g(1, 0, 0, 0)}
    F, valid = factors_horaris(G, R, H)
    assert F[0] == pytest.approx(2.0) and valid[0]
    assert F[1] == 1.0 and not valid[1]                # sec: no es corregeix
    assert F[2] == 1.0                                 # sense pluviòmetres i l'anterior no vàlida
    assert F[3] == 1.0                                 # hora en curs: hereta l'anterior


def test_factors_limits_i_herencia():
    H = 3
    G = {k: _g(100, np.nan, np.nan) for k in "abc"}
    R = {k: _g(1, 0, 0) for k in "abc"}
    F, valid = factors_horaris(G, R, H)
    assert F[0] == 4.0                                 # limitat a 4
    assert F[1] == 4.0 and not valid[1]                # sense dades: hereta
    assert F[2] == 4.0                                 # en curs: hereta


def test_factors_calen_tres_pluviometres():
    G = {k: _g(5, 0) for k in "ab"}
    R = {k: _g(1, 0) for k in "ab"}
    F, valid = factors_horaris(G, R, 2)
    assert not valid.any() and (F == 1).all()
