"""Metricas de RF-014: valores conocidos y errores explicitos."""

import math

import pytest

from horizonte_de_gol.domain.backtesting.metricas import (
    P_MINIMA,
    accuracy,
    brier_score,
    log_loss,
)
from horizonte_de_gol.domain.entities import PrediccionWDL

_P = [
    PrediccionWDL(p_w=0.6, p_d=0.3, p_l=0.1),
    PrediccionWDL(p_w=0.2, p_d=0.3, p_l=0.5),
]


def test_accuracy() -> None:
    assert accuracy(_P, ["W", "L"]) == 1.0
    assert accuracy(_P, ["D", "L"]) == 0.5


def test_accuracy_empate_de_probabilidades_elige_local() -> None:
    uniforme = [PrediccionWDL(p_w=1 / 3, p_d=1 / 3, p_l=1 / 3)]
    assert accuracy(uniforme, ["W"]) == 1.0
    assert accuracy(uniforme, ["D"]) == 0.0


def test_brier() -> None:
    # (0.4^2 + 0.3^2 + 0.1^2) = 0.26 ; (0.2^2 + 0.3^2 + 0.5^2) = 0.38
    assert brier_score(_P, ["W", "L"]) == pytest.approx((0.26 + 0.38) / 2)
    perfecta = [PrediccionWDL(p_w=1.0, p_d=0.0, p_l=0.0)]
    assert brier_score(perfecta, ["W"]) == 0.0
    assert brier_score(perfecta, ["L"]) == pytest.approx(2.0)


def test_log_loss() -> None:
    assert log_loss(_P, ["W", "L"]) == pytest.approx(-(math.log(0.6) + math.log(0.5)) / 2)


def test_log_loss_con_probabilidad_cero_es_finito() -> None:
    cero = [PrediccionWDL(p_w=1.0, p_d=0.0, p_l=0.0)]
    assert log_loss(cero, ["D"]) == pytest.approx(-math.log(P_MINIMA))


@pytest.mark.parametrize("metrica", [accuracy, brier_score, log_loss])
def test_errores(metrica) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValueError, match="No hay partidos"):
        metrica([], [])
    with pytest.raises(ValueError, match="predicciones para"):
        metrica(_P, ["W"])
    with pytest.raises(ValueError, match="invalidos"):
        metrica(_P, ["W", "X"])
