"""Partido de eliminacion directa: 90 minutos, alargue y penales (RF-020, ADR-009)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from horizonte_de_gol.domain.entities import PrediccionWDL
from horizonte_de_gol.domain.layers.capa3_montecarlo.eliminacion import (
    ProbabilidadesEliminacion,
    probabilidades_eliminacion,
)


def test_reparte_el_empate_entre_alargue_y_penales() -> None:
    p = probabilidades_eliminacion(PrediccionWDL(0.5, 0.3, 0.2), (0.3, 0.5, 0.2))
    assert p.local_90 == pytest.approx(0.5)
    assert p.visitante_90 == pytest.approx(0.2)
    assert p.local_alargue == pytest.approx(0.09)
    assert p.visitante_alargue == pytest.approx(0.06)
    assert p.penales == pytest.approx(0.15)
    assert p.alargue == pytest.approx(0.3)
    assert p.pasa_local == pytest.approx(0.5 + 0.09 + 0.075)
    assert p.pasa_visitante == pytest.approx(1 - p.pasa_local)


def test_penales_no_parejos() -> None:
    p = probabilidades_eliminacion(PrediccionWDL(0.0, 1.0, 0.0), (0.0, 1.0, 0.0), 0.6)
    assert p.pasa_local == pytest.approx(0.6)


@pytest.mark.parametrize("alargue", [(0.5, 0.5, 0.5), (-0.1, 0.6, 0.5), (1.2, -0.1, -0.1)])
def test_rechaza_un_alargue_que_no_es_distribucion(alargue: tuple[float, float, float]) -> None:
    with pytest.raises(ValueError, match="alargue"):
        probabilidades_eliminacion(PrediccionWDL(0.4, 0.3, 0.3), alargue)


def test_rechaza_penales_fuera_de_rango() -> None:
    with pytest.raises(ValueError, match="p_penales_local"):
        probabilidades_eliminacion(PrediccionWDL(0.4, 0.3, 0.3), (0.3, 0.4, 0.3), 1.5)


def test_rechaza_desenlaces_que_no_suman_uno() -> None:
    with pytest.raises(ValueError, match="sumar"):
        ProbabilidadesEliminacion(0.5, 0.5, 0.1, 0.0, 0.0, 0.5)


_proba = st.floats(min_value=0.0, max_value=1.0)


@given(_proba, _proba, _proba, _proba, _proba)
def test_los_desenlaces_siempre_suman_uno(
    w: float, d: float, aw: float, ad: float, pp: float
) -> None:
    """Para cualquier 90 minutos y alargue validos, los cinco desenlaces suman 1."""
    total = w + d + 1.0
    noventa = PrediccionWDL(w / total, d / total, 1.0 / total)
    total_a = aw + ad + 1.0
    p = probabilidades_eliminacion(noventa, (aw / total_a, ad / total_a, 1.0 / total_a), pp)
    suma = p.local_90 + p.visitante_90 + p.local_alargue + p.visitante_alargue + p.penales
    assert suma == pytest.approx(1.0, abs=1e-9)
    assert 0.0 <= p.pasa_local <= 1.0 + 1e-12
