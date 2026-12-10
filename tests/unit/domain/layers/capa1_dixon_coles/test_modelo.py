"""Formulas Dixon-Coles (RF-003/004): tau, verosimilitud, gradiente y matriz."""

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy.stats import poisson

from horizonte_de_gol.domain.layers.capa1_dixon_coles._modelo import (
    MAX_GOLES,
    agregar_wdl,
    log_verosimilitud_y_gradiente,
    matriz_marcadores,
    tau,
)

_GL = np.array([0, 0, 1, 1, 2, 3, 0], dtype=np.int64)
_GV = np.array([0, 1, 0, 1, 2, 1, 4], dtype=np.int64)


def test_tau_solo_corrige_los_cuatro_marcadores_bajos() -> None:
    lam = np.full(7, 1.5)
    mu = np.full(7, 0.8)
    t = tau(_GL, _GV, lam, mu, -0.1)
    assert t[0] == pytest.approx(1 - 1.5 * 0.8 * -0.1)
    assert t[1] == pytest.approx(1 + 1.5 * -0.1)
    assert t[2] == pytest.approx(1 + 0.8 * -0.1)
    assert t[3] == pytest.approx(1 + 0.1)
    assert t[4:].tolist() == [1.0, 1.0, 1.0]


def test_rho_cero_es_poisson_independiente() -> None:
    log_lam = np.log(np.full(7, 1.3))
    log_mu = np.log(np.full(7, 0.9))
    ll, *_ = log_verosimilitud_y_gradiente(_GL, _GV, log_lam, log_mu, 0.0, np.ones(7))
    esperado = poisson.logpmf(_GL, 1.3).sum() + poisson.logpmf(_GV, 0.9).sum()
    assert ll == pytest.approx(esperado, rel=1e-12)


@pytest.mark.parametrize("rho", [-0.15, 0.0, 0.12])
def test_gradiente_analitico_coincide_con_diferencias_finitas(rho: float) -> None:
    rng = np.random.default_rng(3)
    log_lam = rng.normal(0.2, 0.4, size=7)
    log_mu = rng.normal(0.0, 0.4, size=7)
    pesos = rng.uniform(0.1, 1.0, size=7)

    def ll(ll_lam: np.ndarray, ll_mu: np.ndarray, r: float) -> float:
        return log_verosimilitud_y_gradiente(_GL, _GV, ll_lam, ll_mu, r, pesos)[0]

    _, d_lam, d_mu, d_rho = log_verosimilitud_y_gradiente(_GL, _GV, log_lam, log_mu, rho, pesos)
    h = 1e-6
    for i in range(7):
        e = np.zeros(7)
        e[i] = h
        num_lam = (ll(log_lam + e, log_mu, rho) - ll(log_lam - e, log_mu, rho)) / (2 * h)
        num_mu = (ll(log_lam, log_mu + e, rho) - ll(log_lam, log_mu - e, rho)) / (2 * h)
        assert d_lam[i] == pytest.approx(num_lam, abs=1e-6)
        assert d_mu[i] == pytest.approx(num_mu, abs=1e-6)
    num_rho = (ll(log_lam, log_mu, rho + h) - ll(log_lam, log_mu, rho - h)) / (2 * h)
    assert d_rho == pytest.approx(num_rho, abs=1e-6)


def test_tau_negativo_se_recorta_sin_romper() -> None:
    """lambda alto y rho negativo: 1 + lambda*rho < 0 en el 0-1. No hay log de negativo."""
    gl = np.array([0], dtype=np.int64)
    gv = np.array([1], dtype=np.int64)
    ll, d_lam, _, d_rho = log_verosimilitud_y_gradiente(
        gl, gv, np.log(np.array([8.0])), np.log(np.array([0.3])), -0.3, np.ones(1)
    )
    assert np.isfinite(ll)
    assert d_rho == 0.0
    assert np.isfinite(d_lam).all()


class TestMatriz:
    def test_forma_y_suma(self) -> None:
        m = matriz_marcadores(1.4, 0.9, -0.08)
        assert m.shape == (MAX_GOLES + 1, MAX_GOLES + 1)
        assert m.sum() == pytest.approx(1.0, abs=1e-12)
        assert (m >= 0).all()

    def test_rho_cero_es_producto_de_poisson_renormalizado(self) -> None:
        m = matriz_marcadores(1.2, 0.7, 0.0)
        g = np.arange(MAX_GOLES + 1)
        esperado = np.outer(poisson.pmf(g, 1.2), poisson.pmf(g, 0.7))
        np.testing.assert_allclose(m, esperado / esperado.sum(), rtol=1e-12)

    def test_rho_negativo_sube_empates_bajos(self) -> None:
        """Dixon-Coles con rho < 0 sube 0-0 y 1-1 respecto de Poisson independiente."""
        base = matriz_marcadores(1.2, 1.2, 0.0)
        dc = matriz_marcadores(1.2, 1.2, -0.1)
        assert dc[0, 0] > base[0, 0]
        assert dc[1, 1] > base[1, 1]
        assert dc[1, 0] < base[1, 0]

    def test_tau_negativo_en_la_matriz_queda_en_cero(self) -> None:
        m = matriz_marcadores(8.0, 0.3, -0.3)
        assert m[0, 1] == 0.0
        assert m.sum() == pytest.approx(1.0)

    @settings(max_examples=60, deadline=None)
    @given(
        lam=st.floats(0.05, 7.0),
        mu=st.floats(0.05, 7.0),
        rho=st.floats(-0.3, 0.3),
    )
    def test_property_wdl_suma_uno(self, lam: float, mu: float, rho: float) -> None:
        p_w, p_d, p_l = agregar_wdl(matriz_marcadores(lam, mu, rho))
        assert p_w + p_d + p_l == pytest.approx(1.0, abs=1e-9)
        assert min(p_w, p_d, p_l) >= 0.0

    def test_wdl_simetrico_con_lambdas_iguales(self) -> None:
        p_w, _, p_l = agregar_wdl(matriz_marcadores(1.1, 1.1, -0.05))
        assert p_w == pytest.approx(p_l, abs=1e-12)
