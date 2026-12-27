"""Nucli numèric de la simulació 2D (scripts/simula_2d.py): esquema inercial local (Bates et al. 2010)."""
import numpy as np
import pytest

simula_2d = pytest.importorskip("simula_2d")         # cal numba i rasterio


def _crida(z, h, n=0.03, dx=5.0, dt=0.5, passos=200, actiu=None):
    nf, nc = z.shape
    qx, qy = np.zeros((nf, nc)), np.zeros((nf, nc))
    nn = np.full((nf, nc), n)
    actiu = np.ones((nf, nc), bool) if actiu is None else actiu
    u = np.ones((nf, nc))
    for _ in range(passos):
        simula_2d.pas_temps(z, h, qx, qy, nn, dx, dt, actiu, u, u, u)
    return h, qx, qy


def test_llac_en_repos():
    """Superfície de l'aigua plana sobre un fons irregular: no s'ha de moure."""
    rng = np.random.default_rng(0)
    z = rng.uniform(0, 0.5, (20, 20))
    h = 1.0 - z
    h0 = h.copy()
    h, qx, qy = _crida(z, h)
    assert np.abs(h - h0).max() < 1e-12 and np.abs(qx).max() < 1e-12


def test_conserva_el_volum_amb_pluja():
    """Pluja sobre una cubeta tancada (sense mar ni vores): tota l'aigua hi ha de ser al final.
    Nota: en un trencament de presa amb un esglaó brusc d'1 m l'esquema guanya massa (+8 % a 5 m), perquè una cel·la
    pot perdre més aigua de la que té i el calat es retalla a 0; amb pluja (el cas real) l'error és nul."""
    rng = np.random.default_rng(0)
    nc, dx = 30, 5.0
    y, x = np.mgrid[0:nc, 0:nc] * dx
    z = 0.05 * np.hypot(x - x.mean(), y - y.mean()) + rng.normal(0, 0.05, (nc, nc))
    h, qx, qy = np.zeros_like(z), np.zeros_like(z), np.zeros_like(z)
    nn, act, u = np.full_like(z, 0.05), np.ones(z.shape, bool), np.ones_like(z)
    t, pluja = 0.0, 0.0
    while t < 1800:
        dt = min(1.0, 0.7 * dx / np.sqrt(9.81 * max(h.max(), 0.01)))
        r = 60 / 1000 / 3600 * dt if t < 1200 else 0.0
        h += r; pluja += r * nc * nc
        simula_2d.pas_temps(z, h, qx, qy, nn, dx, dt, act, u, u, u); t += dt
    assert h.sum() == pytest.approx(pluja, rel=1e-9)


def test_l_aigua_baixa_pel_pendent_i_surt_pel_mar():
    z = np.tile(np.linspace(5, 0, 40), (10, 1))             # pendent cap a l'est
    h = np.zeros_like(z); h[:, :5] = 0.2
    actiu = np.ones_like(z, bool); actiu[:, -1] = False      # última columna = mar
    v0 = h.sum()
    h, qx, _ = _crida(z, h, actiu=actiu, passos=2000)
    assert h.sum() < 0.5 * v0                               # bona part ha sortit
    assert qx.min() >= -1e-12                               # sempre cap a l'est


def test_resultat_de_referencia():
    """Resultat fix d'un cas petit: si canvia, ha canviat el comportament per defecte de la simulació 2D."""
    x = np.linspace(0, 1, 25)
    z = np.add.outer(np.sin(3 * x), 0.5 * x) * 2
    h = np.zeros_like(z); h[5:10, 5:10] = 0.8
    h, qx, qy = _crida(z, h, passos=300)
    assert h.sum() == pytest.approx(REF_SUMA, rel=1e-12)
    assert float(h[3, 3]) == pytest.approx(REF_H, rel=1e-9)
    assert float(h.max()) == pytest.approx(REF_MAX, rel=1e-9)
    assert float(np.abs(qx).sum()) == pytest.approx(REF_QX, rel=1e-9)


def test_classes_de_perill():
    h = np.array([[0.2, 1.0, 3.0]]); qx = np.array([[0.1, 0.5, 30.0]]); qy = np.zeros_like(h)
    act = np.ones_like(h, bool)
    vmax, hv, per = np.zeros_like(h), np.zeros_like(h), np.zeros(h.shape, np.int64)
    simula_2d.velocitat(h, qx, qy, act, vmax, hv, per, 0.01)
    assert per[0, 0] == 1 and per[0, 2] == 6


# valors obtinguts amb el codi de main del 3/12/2026
REF_SUMA, REF_H, REF_MAX, REF_QX = 20.113675150858082, 0.06025250103485703, 0.8973538424749279, 1.6808764748895582
