"""Model pluja → cabal (scripts/model_cabal.py): el que fa servir la previsió en directe."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pytest
from model_cabal import simula, nse, llegeix_csv, DT

AREA = 35.593


def test_sense_pluja_dona_el_cabal_de_base():
    q = simula(np.zeros(100), AREA, 1.5, ia=20, c=1, k=500, m=1.2, n=2)
    assert np.allclose(q, 1.5)


def test_pluja_per_sota_del_llindar_no_escorre():
    pluja = np.r_[np.full(12, 5.0), np.zeros(200)]          # 60 mm < Ia = 100 mm
    assert simula(pluja, AREA, 0.0, ia=100, c=1, k=500, m=1.2).max() == 0.0


def test_balanc_de_volum():
    """Tota la pluja neta acaba sortint per l'aforador (amb prou cua)."""
    pluja = np.r_[np.full(24, 4.0), np.zeros(3000)]          # 96 mm en 2 h
    ia, c = 30.0, 0.8
    q = simula(pluja, AREA, 0.0, ia=ia, c=c, k=500, m=1.2, n=2)
    v_sortit = q.sum() * DT * 60                              # m³
    v_net = c * (pluja.sum() - ia) / 1000 * AREA * 1e6        # m³
    assert v_sortit == pytest.approx(v_net, rel=0.02)


def test_phi_zero_es_el_model_original():
    rng = np.random.default_rng(1)
    pluja = rng.gamma(0.5, 2.0, 300)
    a = simula(pluja, AREA, 0.3, 50, 0.9, 600, 1.2, 2)
    b = simula(pluja, AREA, 0.3, 50, 0.9, 600, 1.2, 2, phi=0.0)
    assert np.array_equal(a, b)


def test_phi_redueix_el_cabal():
    pluja = np.r_[np.full(36, 5.0), np.zeros(300)]
    a = simula(pluja, AREA, 0, 20, 1, 600, 1.2, 2, phi=0)
    b = simula(pluja, AREA, 0, 20, 1, 600, 1.2, 2, phi=7)
    assert b.max() < a.max()


def test_nse():
    obs = np.array([1.0, 2, 3, np.nan, 5])
    assert nse(obs, obs) == 1.0
    assert nse(obs, np.full(5, np.nanmean(obs))) == pytest.approx(0.0)


def test_regressio_calibratge_4_octubre():
    """Els paràmetres desats (config/ridaura_model_pluviometre.json) reprodueixen el seu NSE i pic sobre l'episodi desat."""
    par = json.loads(Path("config/ridaura_model_pluviometre.json").read_text())
    pl, qo = llegeix_csv("data/ridaura/episodi_2026-10-02.csv", "pluviometre")
    ini, fi = (datetime.fromisoformat(x).replace(tzinfo=timezone.utc) for x in par["episodi"])
    temps = [ini + timedelta(minutes=DT * i) for i in range(int((fi - ini).total_seconds() // (DT * 60)) + 1)]
    pluja = np.array([pl.get(t, 0.0) for t in temps])
    obs = np.array([qo.get(t, np.nan) for t in temps])
    sim = simula(pluja, par["area_km2"], par["q_base_m3s"], par["Ia_mm"], par["C"], par["K"], par["m"], par["n"])
    assert nse(obs, sim) == pytest.approx(par["NSE"], abs=0.002)
    assert sim.max() == pytest.approx(par["pic_sim_m3s"], abs=0.2)
